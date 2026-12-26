"""Clinical guideline & peer-reviewed document ingestion and structure-aware chunking."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import pymupdf

SUPPORTED_DOCUMENT_EXTENSIONS = {".pdf", ".txt", ".md"}

_BOILERPLATE_LINE_PATTERNS = (
    re.compile(r"^\s*For non-commercial use\s*$", re.IGNORECASE),
    re.compile(
        r"^\s*VISION 2020:\s*The Right to Sight\s*[-–]?\s*INDIA.*$",
        re.IGNORECASE,
    ),
    re.compile(r"^\s*Adapted from ICO guideline.*$", re.IGNORECASE),
    re.compile(
        r"^\s*IDF Clinical Practice Recommendations for managing\s*$",
        re.IGNORECASE,
    ),
    re.compile(r"^\s*Type 2 Diabetes in Primary Care\s*[-–]?\s*\d*\s*$", re.IGNORECASE),
    re.compile(r"^\s*\d{1,3}\s*$"),
)

_NUMBERED_HEADING_RE = re.compile(
    r"^(?:[IVXLCDM]+\.|[0-9]+(?:\.[0-9]+)*\.?|[a-z]\.)\s+[A-Z][^\n]{2,90}$"
)
_MARKDOWN_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\[\"'])")

_PUA_BULLET_CHARS = ("\uf0b7", "\uf0a7", "\uf0d8", "\uf076", "\uf0fc")
_DISALLOWED_GLYPH_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufffd\ue000-\uf8ff]")
_BOILERPLATE_CHUNK_RE = re.compile(
    r"(?:world intellectual property organization|wipo\.int/amc/en/mediation|"
    r"cataloguing-in-publication|all reasonable precautions have been taken|"
    r"isbn\s*978[-0-9\s]+)",
    re.IGNORECASE,
)
_ALPHA_WORD_RE = re.compile(r"\b[a-zA-Z]{3,}\b")


@dataclass(frozen=True)
class ClinicalDocumentMetadata:
    """Traceable source metadata for an ingested clinical document."""

    document_id: str
    document_title: str
    organization: Optional[str]
    publication_year: Optional[int]
    source_url: Optional[str]
    document_type: str
    retrieval_date: Optional[str]
    license_or_access: Optional[str]
    file_name: str
    sha256: str


@dataclass(frozen=True)
class ClinicalChunk:
    """Single verifiable clinical knowledge chunk with complete citation metadata."""

    chunk_id: str
    document_id: str
    document_title: str
    organization: Optional[str]
    publication_year: Optional[int]
    page_number: Optional[int]
    section: str
    source_url: Optional[str]
    document_type: str
    retrieval_date: Optional[str]
    license_or_access: Optional[str]
    content: str
    content_hash: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "ClinicalChunk":
        return cls(**payload)


@dataclass
class IngestionResult:
    """Structured output of ingesting a clinical document directory."""

    documents: List[ClinicalDocumentMetadata] = field(default_factory=list)
    chunks: List[ClinicalChunk] = field(default_factory=list)
    corpus_fingerprint: str = ""
    duplicate_documents_skipped: List[str] = field(default_factory=list)
    duplicate_chunks_skipped: int = 0
    errors: List[str] = field(default_factory=list)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _normalize_for_hash(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _normalize_pua_bullets(line: str) -> str:
    """Convert common PDF Private-Use Area Wingdings/Symbol bullets into standard bullets."""
    for ch in _PUA_BULLET_CHARS:
        if ch in line:
            line = line.replace(ch, "•")
    return line


def _is_garbled_glyph_line(line: str) -> bool:
    """Detect lines corrupted by non-standard PDF diagram/chart font encodings."""
    if not line:
        return False
    bad_count = sum(
        1
        for ch in line
        if (ord(ch) < 32 and ch not in "\n\r\t")
        or 0xE000 <= ord(ch) <= 0xF8FF
        or ord(ch) == 0xFFFD
    )
    return bad_count >= 4 or (bad_count / len(line)) > 0.15


def _is_valid_clinical_chunk(content: str) -> bool:
    """Filter remaining non-prose chart strips and front-matter legal boilerplate."""
    if _BOILERPLATE_CHUNK_RE.search(content):
        return False
    alpha_chars = sum(1 for ch in content if ch.isalpha())
    if (alpha_chars / max(len(content), 1)) < 0.45:
        return False
    return len(_ALPHA_WORD_RE.findall(content)) >= 8


def _clean_extracted_text(raw_text: str) -> str:
    """Strip recurring PDF boilerplate headers/footers, corrupted diagram lines, and clean breaks."""
    cleaned_lines: List[str] = []
    for raw_line in raw_text.splitlines():
        line = _normalize_pua_bullets(raw_line.strip())
        if not line:
            cleaned_lines.append("")
            continue
        if any(pat.match(line) for pat in _BOILERPLATE_LINE_PATTERNS):
            continue
        if _is_garbled_glyph_line(line):
            continue
        line = _DISALLOWED_GLYPH_RE.sub("", line).strip()
        if not line:
            continue
        cleaned_lines.append(line)

    joined = "\n".join(cleaned_lines)
    # Rejoin hyphenated words split across PDF lines (keep 4-2-1 or hyphenated terms intact)
    joined = re.sub(r"([a-zA-Z]{2,})-\n([a-z]{2,})", r"\1\2", joined)
    joined = re.sub(r"\n{3,}", "\n\n", joined)
    return joined.strip()


def _is_likely_pdf_heading(line: str) -> bool:
    stripped = line.strip()
    if len(stripped) < 4 or len(stripped) > 95:
        return False
    if stripped.endswith((".", ",", ";", ":")):
        return False
    if _NUMBERED_HEADING_RE.match(stripped):
        return True
    words = stripped.split()
    if 2 <= len(words) <= 9 and stripped[0].isupper() and sum(w[0].isupper() for w in words) >= max(2, len(words) - 2):
        # Avoid false positives on short table fragments with lots of numbers
        digit_ratio = sum(ch.isdigit() for ch in stripped) / max(1, len(stripped))
        if digit_ratio < 0.2:
            return True
    return False


def _split_sentences_preserve_statements(text: str) -> List[str]:
    """Split text into sentences without breaking mid-sentence clinical criteria."""
    collapsed = re.sub(r"\s+", " ", text).strip()
    if not collapsed:
        return []
    parts = [p.strip() for p in _SENTENCE_SPLIT_RE.split(collapsed) if p.strip()]
    return parts or [collapsed]


class ClinicalDocumentProcessor:
    """Extracts, cleans, chunks, and deduplicates clinical PDF and text documents."""

    def __init__(
        self,
        target_chars: int = 850,
        max_chars: int = 1200,
        min_chunk_chars: int = 90,
        overlap_sentences: int = 1,
    ) -> None:
        if target_chars < 200 or max_chars < target_chars:
            raise ValueError("Invalid chunk sizing configuration.")
        self.target_chars = target_chars
        self.max_chars = max_chars
        self.min_chunk_chars = min_chunk_chars
        self.overlap_sentences = overlap_sentences

    def load_manifest(self, directory: Path) -> Dict[str, Dict[str, Any]]:
        """Read sources_manifest.json indexed by file_name when present."""
        manifest_path = directory / "sources_manifest.json"
        if not manifest_path.exists():
            return {}
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise ValueError(f"Failed to parse sources_manifest.json: {exc}") from exc
        if not isinstance(raw, list):
            raise ValueError("sources_manifest.json must contain a JSON array.")
        by_file: Dict[str, Dict[str, Any]] = {}
        for entry in raw:
            if isinstance(entry, dict) and entry.get("file_name"):
                by_file[str(entry["file_name"])] = entry
        return by_file

    def _build_metadata(
        self,
        file_path: Path,
        file_hash: str,
        manifest_entry: Optional[Dict[str, Any]],
        pdf_meta: Optional[Dict[str, Any]] = None,
    ) -> ClinicalDocumentMetadata:
        if manifest_entry:
            return ClinicalDocumentMetadata(
                document_id=str(manifest_entry.get("document_id") or file_path.stem),
                document_title=str(manifest_entry.get("document_title") or file_path.stem),
                organization=(
                    str(manifest_entry["organization"])
                    if manifest_entry.get("organization")
                    else None
                ),
                publication_year=(
                    int(manifest_entry["publication_year"])
                    if manifest_entry.get("publication_year") is not None
                    else None
                ),
                source_url=(
                    str(manifest_entry["source_url"])
                    if manifest_entry.get("source_url")
                    else None
                ),
                document_type=str(
                    manifest_entry.get("document_type")
                    or ("guideline_pdf" if file_path.suffix.lower() == ".pdf" else "clinical_text")
                ),
                retrieval_date=(
                    str(manifest_entry["retrieval_date"])
                    if manifest_entry.get("retrieval_date")
                    else None
                ),
                license_or_access=(
                    str(manifest_entry["license_or_access"])
                    if manifest_entry.get("license_or_access")
                    else None
                ),
                file_name=file_path.name,
                sha256=file_hash,
            )

        # Fallback for unmanifested files: extract real embedded PDF metadata if available,
        # leaving unknown fields explicitly None instead of inventing values.
        title = (pdf_meta or {}).get("title") or file_path.stem.replace("_", " ").strip()
        author = (pdf_meta or {}).get("author") or None
        return ClinicalDocumentMetadata(
            document_id=re.sub(r"[^a-zA-Z0-9_-]+", "-", file_path.stem).strip("-").lower()
            or f"doc-{file_hash[:8]}",
            document_title=str(title),
            organization=str(author) if author else None,
            publication_year=None,
            source_url=None,
            document_type="guideline_pdf" if file_path.suffix.lower() == ".pdf" else "clinical_text",
            retrieval_date=None,
            license_or_access=None,
            file_name=file_path.name,
            sha256=file_hash,
        )

    def _chunk_sections(
        self,
        sections: Sequence[Tuple[Optional[int], str, str]],
        meta: ClinicalDocumentMetadata,
        seen_hashes: Set[str],
    ) -> Tuple[List[ClinicalChunk], int]:
        """Convert (page_number, section_heading, body_text) spans into chunks."""
        chunks: List[ClinicalChunk] = []
        dup_skipped = 0
        seq_idx = 0

        for page_num, section_heading, block_text in sections:
            sentences = _split_sentences_preserve_statements(block_text)
            if not sentences:
                continue

            current_sents: List[str] = []
            current_len = 0

            def _flush(sents: List[str]) -> None:
                nonlocal seq_idx, dup_skipped
                content = " ".join(sents).strip()
                if len(content) < self.min_chunk_chars or not _is_valid_clinical_chunk(content):
                    return
                norm_hash = _sha256_bytes(_normalize_for_hash(content).encode("utf-8"))
                if norm_hash in seen_hashes:
                    dup_skipped += 1
                    return
                seen_hashes.add(norm_hash)
                seq_idx += 1
                page_part = f"p{page_num}" if page_num is not None else "txt"
                chunk_id = f"{meta.document_id}__{page_part}_{seq_idx:04d}"
                chunks.append(
                    ClinicalChunk(
                        chunk_id=chunk_id,
                        document_id=meta.document_id,
                        document_title=meta.document_title,
                        organization=meta.organization,
                        publication_year=meta.publication_year,
                        page_number=page_num,
                        section=section_heading or "General",
                        source_url=meta.source_url,
                        document_type=meta.document_type,
                        retrieval_date=meta.retrieval_date,
                        license_or_access=meta.license_or_access,
                        content=content,
                        content_hash=norm_hash,
                    )
                )

            for sent in sentences:
                # Guard against single extraordinarily long sentences (e.g., dense reference lists)
                if len(sent) > self.max_chars:
                    if current_sents:
                        _flush(current_sents)
                        current_sents = []
                        current_len = 0
                    words = sent.split()
                    sub: List[str] = []
                    sub_len = 0
                    for w in words:
                        if sub and sub_len + len(w) + 1 > self.target_chars:
                            _flush(sub)
                            sub = sub[-12:] if len(sub) > 12 else []
                            sub_len = sum(len(x) + 1 for x in sub)
                        sub.append(w)
                        sub_len += len(w) + 1
                    if sub:
                        _flush(sub)
                    continue

                if current_sents and (current_len + len(sent) + 1 > self.target_chars):
                    _flush(current_sents)
                    if self.overlap_sentences > 0 and len(current_sents) >= self.overlap_sentences:
                        overlap = current_sents[-self.overlap_sentences :]
                        # Ensure overlap + next sentence still fits inside max_chars
                        overlap_len = sum(len(s) + 1 for s in overlap)
                        if overlap_len + len(sent) + 1 <= self.max_chars:
                            current_sents = list(overlap)
                            current_len = overlap_len
                        else:
                            current_sents = []
                            current_len = 0
                    else:
                        current_sents = []
                        current_len = 0

                current_sents.append(sent)
                current_len += len(sent) + 1

            if current_sents:
                _flush(current_sents)

        return chunks, dup_skipped

    def _extract_pdf_sections(self, file_path: Path) -> Tuple[List[Tuple[Optional[int], str, str]], Dict[str, Any]]:
        doc = pymupdf.open(file_path)
        pdf_meta = dict(doc.metadata or {})
        spans: List[Tuple[Optional[int], str, str]] = []
        current_section = "Document Overview"

        try:
            for page_idx in range(len(doc)):
                page_num = page_idx + 1
                raw_text = doc[page_idx].get_text()
                cleaned = _clean_extracted_text(raw_text)
                if not cleaned:
                    continue

                buffer_lines: List[str] = []
                for line in cleaned.splitlines():
                    stripped = line.strip()
                    if not stripped:
                        if buffer_lines:
                            buffer_lines.append("")
                        continue
                    if _is_likely_pdf_heading(stripped):
                        if buffer_lines:
                            spans.append((page_num, current_section, "\n".join(buffer_lines)))
                            buffer_lines = []
                        current_section = stripped
                    else:
                        buffer_lines.append(stripped)

                if buffer_lines:
                    spans.append((page_num, current_section, "\n".join(buffer_lines)))
        finally:
            doc.close()

        return spans, pdf_meta

    def _extract_text_sections(self, file_path: Path) -> List[Tuple[Optional[int], str, str]]:
        raw = file_path.read_text(encoding="utf-8", errors="replace")
        spans: List[Tuple[Optional[int], str, str]] = []
        current_section = "Document Overview"
        buffer_lines: List[str] = []

        for line in raw.splitlines():
            stripped = line.strip()
            heading_match = _MARKDOWN_HEADING_RE.match(stripped)
            if heading_match:
                if buffer_lines:
                    spans.append((None, current_section, "\n".join(buffer_lines)))
                    buffer_lines = []
                current_section = heading_match.group(2).strip()
            else:
                if stripped:
                    buffer_lines.append(stripped)

        if buffer_lines:
            spans.append((None, current_section, "\n".join(buffer_lines)))
        return spans

    def process_file(
        self,
        file_path: Path,
        manifest_entry: Optional[Dict[str, Any]] = None,
        seen_chunk_hashes: Optional[Set[str]] = None,
    ) -> Tuple[ClinicalDocumentMetadata, List[ClinicalChunk], int]:
        """Extract metadata and clinical chunks from one PDF or text file."""
        raw_bytes = file_path.read_bytes()
        file_hash = _sha256_bytes(raw_bytes)
        hashes = seen_chunk_hashes if seen_chunk_hashes is not None else set()

        suffix = file_path.suffix.lower()
        if suffix == ".pdf":
            spans, pdf_meta = self._extract_pdf_sections(file_path)
            meta = self._build_metadata(file_path, file_hash, manifest_entry, pdf_meta=pdf_meta)
        elif suffix in (".txt", ".md"):
            spans = self._extract_text_sections(file_path)
            meta = self._build_metadata(file_path, file_hash, manifest_entry)
        else:
            raise ValueError(f"Unsupported clinical document format '{suffix}'.")

        chunks, dup_count = self._chunk_sections(spans, meta, hashes)
        return meta, chunks, dup_count

    def ingest_directory(self, directory: Path) -> IngestionResult:
        """Ingest all supported clinical documents in `directory` with deduplication."""
        result = IngestionResult()
        if not directory.exists() or not directory.is_dir():
            result.errors.append(f"Clinical guidelines directory unavailable: {directory}")
            return result

        manifest_by_file = self.load_manifest(directory)
        seen_file_hashes: Set[str] = set()
        seen_doc_ids: Set[str] = set()
        seen_chunk_hashes: Set[str] = set()

        files = sorted(
            p
            for p in directory.iterdir()
            if p.is_file() and p.suffix.lower() in SUPPORTED_DOCUMENT_EXTENSIONS
        )

        fingerprint_parts: List[str] = [
            f"cfg:v2:{self.target_chars}:{self.max_chars}:{self.min_chunk_chars}:{self.overlap_sentences}"
        ]

        for fpath in files:
            try:
                file_bytes = fpath.read_bytes()
                fhash = _sha256_bytes(file_bytes)
                if fhash in seen_file_hashes:
                    result.duplicate_documents_skipped.append(fpath.name)
                    continue

                entry = manifest_by_file.get(fpath.name)
                meta, chunks, dup_chunks = self.process_file(
                    fpath,
                    manifest_entry=entry,
                    seen_chunk_hashes=seen_chunk_hashes,
                )
                if meta.document_id in seen_doc_ids:
                    result.duplicate_documents_skipped.append(fpath.name)
                    continue

                seen_file_hashes.add(fhash)
                seen_doc_ids.add(meta.document_id)
                result.documents.append(meta)
                result.chunks.extend(chunks)
                result.duplicate_chunks_skipped += dup_chunks
                fingerprint_parts.append(f"{meta.document_id}:{fhash}")
            except Exception as exc:
                result.errors.append(f"Failed to ingest {fpath.name}: {exc}")

        result.corpus_fingerprint = _sha256_bytes("|".join(fingerprint_parts).encode("utf-8"))
        return result
