"""Persistent FAISS vector index and metadata management for Visual RAG."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
import threading
import time
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import faiss  # type: ignore
import numpy as np
from PIL import Image

from backend.app.services.image_validation_service import ImageValidationService
from backend.app.services.visual_embedding_service import (
    VisualEmbeddingFingerprint,
    VisualEmbeddingService,
)

logger = logging.getLogger(__name__)

SUPPORTED_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}


class VisualIndexError(RuntimeError):
    """Base error for Visual RAG index operations."""


class VisualIndexNotReadyError(VisualIndexError):
    """Raised when no valid Visual RAG index is loaded or available on disk."""


class IncompatibleVisualIndexError(VisualIndexError):
    """Raised when an on-disk FAISS index does not match the active embedding fingerprint."""


@dataclass(frozen=True)
class ReferenceCaseRecord:
    """Verified metadata entry for one indexed reference retinal image."""

    vector_id: int
    case_id: str
    dataset_id: str
    dataset_name: str
    image_id: str
    split: str
    icdr_grade: Optional[int]
    dataset_label: Optional[str]
    image_width: int
    image_height: int
    sha256: str
    embedding_model: str
    embedding_version: str
    checkpoint_fingerprint: str
    created_at: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "ReferenceCaseRecord":
        return cls(**payload)


@dataclass
class IndexBuildReport:
    """Summary metrics produced after building or incrementally updating the visual index."""

    index_version: str
    total_indexed: int
    newly_added: int
    duplicates_skipped: int
    invalid_skipped: int
    dimension: int
    build_duration_seconds: float
    model_fingerprint: str
    dataset_id: str


@dataclass
class LoadedVisualIndex:
    """In-memory loaded FAISS index + metadata records + manifest."""

    faiss_index: faiss.IndexFlatIP
    records: List[ReferenceCaseRecord]
    index_manifest: Dict[str, Any]
    dataset_manifest: Dict[str, Any]
    records_by_vector_id: Dict[int, ReferenceCaseRecord] = field(default_factory=dict)


class VisualIndexService:
    """
    Manages ingestion, validation, deduplication, FAISS persistence, and
    strict compatibility verification for reference retinal fundus images.

    Persisted layout under `index_dir`:
    - `visual.index`: FAISS `IndexFlatIP` binary vector index
    - `records.json`: Ordered metadata records (never contains vectors or disk paths)
    - `index_manifest.json`: Version, fingerprint, dimension, metric, build telemetry
    - `dataset_manifest.json`: Source attribution, license, split policy, class counts
    """

    INDEX_FORMAT_VERSION = "1.0.0"

    def __init__(
        self,
        index_dir: Path,
        embedding_service: VisualEmbeddingService,
        validation_service: Optional[ImageValidationService] = None,
    ) -> None:
        self.index_dir = Path(index_dir)
        self.embedding_service = embedding_service
        self.validation_service = validation_service or ImageValidationService()
        self._lock = threading.RLock()
        self._loaded: Optional[LoadedVisualIndex] = None
        self._last_error: Optional[str] = None

    @property
    def is_ready(self) -> bool:
        return self._loaded is not None and len(self._loaded.records) > 0

    @property
    def last_error(self) -> Optional[str]:
        return self._last_error

    @property
    def loaded_index(self) -> Optional[LoadedVisualIndex]:
        return self._loaded

    @property
    def _faiss_path(self) -> Path:
        return self.index_dir / "visual.index"

    @property
    def _records_path(self) -> Path:
        return self.index_dir / "records.json"

    @property
    def _manifest_path(self) -> Path:
        return self.index_dir / "index_manifest.json"

    @property
    def _dataset_manifest_path(self) -> Path:
        return self.index_dir / "dataset_manifest.json"

    def _verify_fingerprint_compatibility(
        self,
        manifest: Dict[str, Any],
        active_fp: VisualEmbeddingFingerprint,
    ) -> None:
        stored_hash = manifest.get("model_fingerprint_hash")
        stored_dim = manifest.get("embedding_dim")
        if stored_hash != active_fp.fingerprint_hash or stored_dim != active_fp.embedding_dim:
            raise IncompatibleVisualIndexError(
                "Persisted visual FAISS index is incompatible with active embedding configuration "
                f"(index fingerprint={stored_hash}, dim={stored_dim}; "
                f"active fingerprint={active_fp.fingerprint_hash}, dim={active_fp.embedding_dim})."
            )

    def load_index(
        self,
        check_model_compatibility: bool = True,
        raise_on_error: bool = False,
    ) -> bool:
        """Load persisted FAISS index and metadata from disk, validating integrity."""
        with self._lock:
            required = (
                self._faiss_path,
                self._records_path,
                self._manifest_path,
                self._dataset_manifest_path,
            )
            if not all(p.exists() for p in required):
                self._loaded = None
                self._last_error = "Visual reference index files are not present on disk."
                if raise_on_error:
                    raise VisualIndexNotReadyError(self._last_error)
                return False

            try:
                manifest = json.loads(self._manifest_path.read_text(encoding="utf-8"))
                dataset_manifest = json.loads(
                    self._dataset_manifest_path.read_text(encoding="utf-8")
                )
                raw_records = json.loads(self._records_path.read_text(encoding="utf-8"))
                records = [ReferenceCaseRecord.from_dict(item) for item in raw_records]
                if not records:
                    raise VisualIndexNotReadyError("Visual reference index contains zero records.")

                if check_model_compatibility:
                    active_fp = self.embedding_service.get_fingerprint()
                    self._verify_fingerprint_compatibility(manifest, active_fp)

                faiss_idx = faiss.read_index(str(self._faiss_path))
                if int(faiss_idx.ntotal) != len(records):
                    raise VisualIndexError(
                        f"FAISS vector count ({faiss_idx.ntotal}) does not match metadata count ({len(records)})."
                    )
                expected_dim = int(manifest.get("embedding_dim", self.embedding_service.expected_dimension))
                if int(faiss_idx.d) != expected_dim:
                    raise IncompatibleVisualIndexError(
                        f"FAISS dimension ({faiss_idx.d}) does not match expected ({expected_dim})."
                    )

                by_vid = {rec.vector_id: rec for rec in records}
                if len(by_vid) != len(records):
                    raise VisualIndexError("Duplicate vector_id entries found in visual metadata.")

                self._loaded = LoadedVisualIndex(
                    faiss_index=faiss_idx,
                    records=records,
                    index_manifest=manifest,
                    dataset_manifest=dataset_manifest,
                    records_by_vector_id=by_vid,
                )
                self._last_error = None
                return True
            except VisualIndexError as exc:
                self._loaded = None
                self._last_error = str(exc)
                if raise_on_error:
                    raise
                return False
            except Exception as exc:
                self._loaded = None
                self._last_error = f"Failed to load visual index: {exc}"
                if raise_on_error:
                    raise VisualIndexError(self._last_error) from exc
                return False

    def _discover_source_entries(
        self,
        source_dir: Path,
        split_filter: Optional[str],
        dataset_id: str,
    ) -> List[Dict[str, Any]]:
        """Read `metadata.json` when present or discover eligible image files safely."""
        meta_file = source_dir / "metadata.json"
        if meta_file.exists():
            raw = json.loads(meta_file.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                raise VisualIndexError("metadata.json must be a JSON array.")
            entries = []
            for item in raw:
                if split_filter and item.get("split") != split_filter:
                    continue
                entries.append(item)
            return entries

        discovered: List[Dict[str, Any]] = []
        for idx, p in enumerate(sorted(source_dir.rglob("*"))):
            if not p.is_file() or p.suffix.lower() not in SUPPORTED_IMAGE_SUFFIXES:
                continue
            discovered.append(
                {
                    "case_id": f"{dataset_id.upper()}-{idx:04d}",
                    "dataset_id": dataset_id,
                    "image_id": p.stem,
                    "split": split_filter or "reference",
                    "icdr_grade": None,
                    "dataset_label": None,
                    "relative_path": str(p.relative_to(source_dir)),
                }
            )
        return discovered

    def build_index(
        self,
        source_dir: Path,
        split_filter: Optional[str] = "train",
        dataset_id: str = "idrid_disease_grading",
        dataset_name: str = "IDRiD Disease Grading (CC BY 4.0)",
        dataset_source_url: Optional[str] = "https://huggingface.co/datasets/amin-nejad/idrid-disease-grading",
        dataset_license: Optional[str] = "CC BY 4.0 (Porwal et al., IEEE Dataport / IDRiD)",
        incremental: bool = False,
        validate_images: bool = True,
        batch_size: int = 16,
    ) -> IndexBuildReport:
        """
        Ingest validated retinal reference images, compute real embeddings,
        deduplicate by SHA-256 and case_id, and persist FAISS + metadata artifacts.
        """
        started = time.perf_counter()
        source_path = Path(source_dir)
        if not source_path.exists() or not source_path.is_dir():
            raise VisualIndexNotReadyError(f"Reference dataset directory not found: {source_path}")

        fp = self.embedding_service.get_fingerprint()
        if fp.checkpoint_fingerprint == "missing_checkpoint":
            raise VisualIndexError("Cannot build visual index without trained checkpoint.")

        entries = self._discover_source_entries(source_path, split_filter=split_filter, dataset_id=dataset_id)
        if not entries:
            raise VisualIndexNotReadyError("No eligible retinal reference images found for indexing.")

        with self._lock:
            existing_records: List[ReferenceCaseRecord] = []
            existing_faiss: Optional[faiss.IndexFlatIP] = None
            if incremental and self._faiss_path.exists() and self._records_path.exists():
                if self.load_index(check_model_compatibility=True, raise_on_error=True):
                    assert self._loaded is not None
                    existing_records = list(self._loaded.records)
                    existing_faiss = self._loaded.faiss_index

            seen_shas: Set[str] = {r.sha256 for r in existing_records}
            seen_case_ids: Set[str] = {r.case_id for r in existing_records}

            batch_images: List[Image.Image] = []
            accepted_meta: List[Tuple[Dict[str, Any], str, int, int]] = []
            vector_chunks: List[np.ndarray] = []
            duplicates_skipped = 0
            invalid_skipped = 0
            effective_batch = max(1, batch_size)

            def _flush_batch() -> None:
                if not batch_images:
                    return
                vecs = self.embedding_service.embed_images_batch(
                    batch_images, batch_size=effective_batch, auto_load=True
                )
                vector_chunks.append(vecs)
                for im in batch_images:
                    im.close()
                batch_images.clear()

            for entry in entries:
                rel = entry.get("relative_path")
                if not rel:
                    invalid_skipped += 1
                    continue
                img_path = source_path / str(rel)
                if not img_path.exists() or not img_path.is_file():
                    invalid_skipped += 1
                    continue

                raw_bytes = img_path.read_bytes()
                sha = hashlib.sha256(raw_bytes).hexdigest()
                del raw_bytes
                case_id = str(entry.get("case_id") or img_path.stem)

                if sha in seen_shas or case_id in seen_case_ids:
                    duplicates_skipped += 1
                    continue

                try:
                    with Image.open(img_path) as im:
                        rgb_img = im.convert("RGB")
                        w, h = rgb_img.size
                except Exception:
                    invalid_skipped += 1
                    continue

                if validate_images:
                    val_res = self.validation_service.validate(rgb_img)
                    if not val_res.is_valid:
                        rgb_img.close()
                        invalid_skipped += 1
                        logger.warning(
                            "Skipping reference image '%s' failing validation (%s: %s).",
                            case_id,
                            val_res.category,
                            val_res.reason,
                        )
                        continue

                seen_shas.add(sha)
                seen_case_ids.add(case_id)
                batch_images.append(rgb_img)
                accepted_meta.append((entry, sha, w, h))

                if len(batch_images) >= effective_batch:
                    _flush_batch()

            _flush_batch()

            if not accepted_meta and not existing_records:
                raise VisualIndexNotReadyError(
                    "All discovered reference images were duplicates or failed validation."
                )

            new_vectors = (
                np.vstack(vector_chunks).astype(np.float32)
                if vector_chunks
                else np.zeros((0, fp.embedding_dim), dtype=np.float32)
            )

            now_iso = datetime.now(timezone.utc).isoformat()
            start_vid = len(existing_records)
            new_records: List[ReferenceCaseRecord] = []
            for offset, (entry, sha, w, h) in enumerate(accepted_meta):
                raw_grade = entry.get("icdr_grade")
                grade_val = int(raw_grade) if raw_grade is not None else None
                new_records.append(
                    ReferenceCaseRecord(
                        vector_id=start_vid + offset,
                        case_id=str(entry.get("case_id") or entry.get("image_id")),
                        dataset_id=str(entry.get("dataset_id") or dataset_id),
                        dataset_name=dataset_name,
                        image_id=str(entry.get("image_id") or entry.get("case_id")),
                        split=str(entry.get("split") or (split_filter or "reference")),
                        icdr_grade=grade_val,
                        dataset_label=str(entry["dataset_label"]) if entry.get("dataset_label") else None,
                        image_width=w,
                        image_height=h,
                        sha256=sha,
                        embedding_model=fp.model_variant,
                        embedding_version=f"{fp.embedding_layer}:{fp.embedding_version}",
                        checkpoint_fingerprint=fp.checkpoint_fingerprint,
                        created_at=now_iso,
                    )
                )

            all_records = existing_records + new_records
            if existing_faiss is not None:
                faiss_idx = existing_faiss
            else:
                faiss_idx = faiss.IndexFlatIP(fp.embedding_dim)
            if len(new_vectors) > 0:
                faiss_idx.add(new_vectors)

            duration = round(time.perf_counter() - started, 3)
            index_version = f"v{self.INDEX_FORMAT_VERSION}-{fp.fingerprint_hash[:8]}-{len(all_records)}"

            grade_counts: Dict[str, int] = {}
            for rec in all_records:
                key = str(rec.icdr_grade) if rec.icdr_grade is not None else "unlabeled"
                grade_counts[key] = grade_counts.get(key, 0) + 1

            index_manifest = {
                "index_format_version": self.INDEX_FORMAT_VERSION,
                "index_version": index_version,
                "distance_metric": "cosine_similarity (FAISS IndexFlatIP on L2-normalized vectors)",
                "model_variant": fp.model_variant,
                "embedding_layer": fp.embedding_layer,
                "embedding_version": fp.embedding_version,
                "embedding_dim": fp.embedding_dim,
                "input_resolution": fp.input_resolution,
                "preprocessing": fp.preprocessing,
                "checkpoint_fingerprint": fp.checkpoint_fingerprint,
                "model_fingerprint_hash": fp.fingerprint_hash,
                "total_records": len(all_records),
                "duplicates_skipped_last_build": duplicates_skipped,
                "invalid_skipped_last_build": invalid_skipped,
                "built_at": now_iso,
                "build_duration_seconds": duration,
            }
            dataset_manifest = {
                "dataset_id": dataset_id,
                "dataset_name": dataset_name,
                "source_url": dataset_source_url,
                "license": dataset_license,
                "split_policy": split_filter or "all",
                "total_indexed_records": len(all_records),
                "grade_distribution": grade_counts,
                "redistribution_note": (
                    "Metadata records omit filesystem paths and patient identifiers; "
                    "results represent visual reference matches only."
                ),
            }

            self.index_dir.mkdir(parents=True, exist_ok=True)
            faiss.write_index(faiss_idx, str(self._faiss_path))
            self._records_path.write_text(
                json.dumps([r.to_dict() for r in all_records], indent=2),
                encoding="utf-8",
            )
            self._manifest_path.write_text(json.dumps(index_manifest, indent=2), encoding="utf-8")
            self._dataset_manifest_path.write_text(json.dumps(dataset_manifest, indent=2), encoding="utf-8")

            self._loaded = LoadedVisualIndex(
                faiss_index=faiss_idx,
                records=all_records,
                index_manifest=index_manifest,
                dataset_manifest=dataset_manifest,
                records_by_vector_id={r.vector_id: r for r in all_records},
            )
            self._last_error = None

            return IndexBuildReport(
                index_version=index_version,
                total_indexed=len(all_records),
                newly_added=len(new_records),
                duplicates_skipped=duplicates_skipped,
                invalid_skipped=invalid_skipped,
                dimension=fp.embedding_dim,
                build_duration_seconds=duration,
                model_fingerprint=fp.fingerprint_hash,
                dataset_id=dataset_id,
            )
