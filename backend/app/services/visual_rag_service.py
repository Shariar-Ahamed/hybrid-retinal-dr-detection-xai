"""Visual RAG similarity retrieval service over indexed retinal fundus references."""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import io
import threading
import time
from typing import Any, Dict, List, Optional, Set
import uuid

import numpy as np
from PIL import Image
import torch

from backend.app.services.visual_embedding_service import VisualEmbeddingService
from backend.app.services.visual_index_service import (
    IncompatibleVisualIndexError,
    ReferenceCaseRecord,
    VisualIndexNotReadyError,
    VisualIndexService,
)
from src.preprocess import DR_CLASS_NAMES


@dataclass(frozen=True)
class SimilarReferenceMatch:
    """Single retrieved retinal reference case with similarity and verified metadata."""

    retrieval_rank: int
    case_id: str
    dataset_name: str
    similarity_score: float
    distance: float
    icdr_grade: Optional[int]
    icdr_label: Optional[str]
    image_reference: Optional[str]
    metadata: Dict[str, Any]


@dataclass
class VisualSearchResult:
    """Complete structured output from VisualRAGService.search."""

    query_id: str
    query_embedding_model: str
    query_embedding_version: str
    embedding_dimension: int
    model_fingerprint: str
    distance_metric: str
    index_version: str
    total_reference_cases_searched: int
    requested_top_k: int
    returned_count: int
    no_relevant_match: bool
    matches: List[SimilarReferenceMatch] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    clinical_restrictions: List[str] = field(default_factory=list)
    processing_duration_ms: float = 0.0


class VisualRAGService:
    """
    Retrieves visually similar retinal fundus reference cases from a persisted,
    fingerprint-verified FAISS `IndexFlatIP` index.

    Clinical safeguard: visual similarity is provided strictly for reference case
    comparison and does NOT confirm diagnosis, override CNN grading, or replace
    ophthalmologist evaluation.
    """

    DEFAULT_CLINICAL_RESTRICTIONS = [
        "Retrieved items are visually similar reference cases only, not confirmed diagnoses.",
        "Cosine similarity does not represent diagnostic confidence or disease progression proof.",
        "Visual similarity results must not override model grading or specialist clinical review.",
    ]

    def __init__(
        self,
        embedding_service: VisualEmbeddingService,
        index_service: VisualIndexService,
        min_similarity_threshold: float = 0.35,
    ) -> None:
        self.embedding_service = embedding_service
        self.index_service = index_service
        self.min_similarity_threshold = min_similarity_threshold
        self._search_lock = threading.Lock()

    @property
    def is_ready(self) -> bool:
        return self.index_service.is_ready

    def search(
        self,
        image: Image.Image,
        top_k: int = 5,
        icdr_grade_filter: Optional[int] = None,
        exclude_sha256: Optional[str] = None,
        query_sha256: Optional[str] = None,
        precomputed_tensor: Optional[torch.Tensor] = None,
    ) -> VisualSearchResult:
        """Embed a validated fundus image and query the FAISS reference index."""
        started = time.perf_counter()
        if top_k < 1 or top_k > 20:
            raise ValueError("top_k must be between 1 and 20.")
        if icdr_grade_filter is not None and icdr_grade_filter not in DR_CLASS_NAMES:
            raise ValueError("icdr_grade filter must be an integer between 0 and 4.")

        if not self.index_service.is_ready:
            self.index_service.load_index(check_model_compatibility=True, raise_on_error=True)

        loaded = self.index_service.loaded_index
        if loaded is None or loaded.faiss_index.ntotal <= 0:
            raise VisualIndexNotReadyError("Visual reference index is empty or unavailable.")

        # Re-verify compatibility against current active embedding service before search
        active_fp = self.embedding_service.get_fingerprint()
        stored_fp = loaded.index_manifest.get("model_fingerprint_hash")
        stored_dim = loaded.index_manifest.get("embedding_dim")
        if stored_fp != active_fp.fingerprint_hash or stored_dim != active_fp.embedding_dim:
            raise IncompatibleVisualIndexError(
                "Loaded visual index fingerprint does not match active embedding configuration."
            )

        if precomputed_tensor is not None:
            emb_result = self.embedding_service.embed_preprocessed_tensor(
                precomputed_tensor, auto_load=True
            )
        else:
            emb_result = self.embedding_service.embed_image(image, auto_load=True)
        query_vec = emb_result.vector.reshape(1, -1).astype(np.float32)

        total_cases = int(loaded.faiss_index.ntotal)
        # Expand scan pool when filtering by ICDR grade so minority grades are still reached.
        search_k = total_cases if (icdr_grade_filter is not None or exclude_sha256 or query_sha256) else min(
            total_cases, max(top_k * 3, 25)
        )

        with self._search_lock:
            scores, indices = loaded.faiss_index.search(query_vec, search_k)

        matches: List[SimilarReferenceMatch] = []
        seen_cases: Set[str] = set()
        seen_shas: Set[str] = set()
        if exclude_sha256:
            seen_shas.add(exclude_sha256)
        if query_sha256:
            seen_shas.add(query_sha256)

        for raw_vid, raw_score in zip(indices[0].tolist(), scores[0].tolist()):
            if raw_vid < 0:
                continue
            rec: Optional[ReferenceCaseRecord] = loaded.records_by_vector_id.get(int(raw_vid))
            if rec is None:
                continue
            if rec.case_id in seen_cases or rec.sha256 in seen_shas:
                continue
            if icdr_grade_filter is not None and rec.icdr_grade != icdr_grade_filter:
                continue

            sim = float(np.clip(raw_score, -1.0, 1.0))
            if not np.isfinite(sim):
                continue
            dist = max(0.0, round(1.0 - sim, 6))

            seen_cases.add(rec.case_id)
            seen_shas.add(rec.sha256)

            grade_label = DR_CLASS_NAMES.get(rec.icdr_grade) if rec.icdr_grade is not None else None
            matches.append(
                SimilarReferenceMatch(
                    retrieval_rank=len(matches) + 1,
                    case_id=rec.case_id,
                    dataset_name=rec.dataset_name,
                    similarity_score=round(sim, 6),
                    distance=dist,
                    icdr_grade=rec.icdr_grade,
                    icdr_label=grade_label,
                    image_reference=f"visual-ref://{rec.dataset_id}/{rec.case_id}",
                    metadata={
                        "dataset_id": rec.dataset_id,
                        "image_id": rec.image_id,
                        "split": rec.split,
                        "dataset_label": rec.dataset_label,
                        "image_width": rec.image_width,
                        "image_height": rec.image_height,
                        "license": loaded.dataset_manifest.get("license"),
                        "reference_only": True,
                    },
                )
            )
            if len(matches) >= top_k:
                break

        warnings: List[str] = []
        no_relevant = False
        if not matches:
            no_relevant = True
            warnings.append(
                "No matching reference cases satisfied the requested retrieval criteria."
            )
        elif matches[0].similarity_score < self.min_similarity_threshold:
            no_relevant = True
            warnings.append(
                f"Top reference cosine similarity ({matches[0].similarity_score:.3f}) is below "
                f"threshold ({self.min_similarity_threshold:.2f}); visual match reliability is limited."
            )

        duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return VisualSearchResult(
            query_id=f"vrag_{uuid.uuid4().hex[:12]}",
            query_embedding_model=active_fp.model_variant,
            query_embedding_version=f"{active_fp.embedding_layer}:{active_fp.embedding_version}",
            embedding_dimension=active_fp.embedding_dim,
            model_fingerprint=active_fp.fingerprint_hash,
            distance_metric="cosine_similarity",
            index_version=str(loaded.index_manifest.get("index_version", "unknown")),
            total_reference_cases_searched=total_cases,
            requested_top_k=top_k,
            returned_count=len(matches),
            no_relevant_match=no_relevant,
            matches=matches,
            warnings=warnings,
            clinical_restrictions=list(self.DEFAULT_CLINICAL_RESTRICTIONS),
            processing_duration_ms=duration_ms,
        )


def compute_image_bytes_sha256(raw_bytes: bytes) -> str:
    return hashlib.sha256(raw_bytes).hexdigest()


def encode_pil_png_bytes(image: Image.Image) -> bytes:
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()
