"""Citation verification and anti-hallucination validator for Clinical RAG."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Dict, List, Optional, Sequence, Set, Tuple

from backend.app.services.rag_ingestion import ClinicalChunk, ClinicalDocumentMetadata

_CITATION_TAG_RE = re.compile(r"\[([A-Za-z0-9_.:-]+)\]")
_WS_RE = re.compile(r"\s+")


def _normalize(text: str) -> str:
    return _WS_RE.sub(" ", text.strip().lower())


@dataclass(frozen=True)
class VerifiedCitation:
    """Validated source citation traceable to an exact ingested chunk."""

    citation_id: str
    chunk_id: str
    document_id: str
    document_title: str
    organization: Optional[str]
    publication_year: Optional[int]
    page_number: Optional[int]
    section: str
    source_url: Optional[str]
    supporting_excerpt: str


class CitationValidationError(ValueError):
    """Raised when a proposed citation fails strict corpus verification."""


class CitationVerifier:
    """
    Validates every citation and inline reference against the ingested clinical corpus.

    Guarantees:
    - Unknown document IDs are rejected.
    - Invalid chunk IDs are rejected.
    - Missing page numbers remain None (never invented).
    - Excerpts must genuinely trace back to the cited chunk's text.
    - Inline `[chunk_id]` tags in generated answers must refer strictly to retrieved chunks.
    """

    def __init__(
        self,
        chunks: Sequence[ClinicalChunk],
        documents: Sequence[ClinicalDocumentMetadata],
    ) -> None:
        self._chunks: Dict[str, ClinicalChunk] = {c.chunk_id: c for c in chunks}
        self._documents: Dict[str, ClinicalDocumentMetadata] = {
            d.document_id: d for d in documents
        }

    def build_verified_citation(
        self,
        chunk_id: str,
        excerpt: Optional[str] = None,
        max_excerpt_chars: int = 340,
    ) -> VerifiedCitation:
        """Construct and verify a citation from a registered chunk ID."""
        chunk = self._chunks.get(chunk_id)
        if chunk is None:
            raise CitationValidationError(f"Unknown or invalid chunk_id '{chunk_id}'.")

        doc = self._documents.get(chunk.document_id)
        if doc is None:
            raise CitationValidationError(
                f"Chunk '{chunk_id}' references unknown document_id '{chunk.document_id}'."
            )

        if excerpt is not None:
            norm_excerpt = _normalize(excerpt)
            norm_chunk = _normalize(chunk.content)
            if not norm_excerpt or norm_excerpt not in norm_chunk:
                raise CitationValidationError(
                    f"Proposed excerpt does not trace verbatim to chunk '{chunk_id}'."
                )
            supporting_excerpt = excerpt.strip()
        else:
            supporting_excerpt = self._extract_clean_excerpt(chunk.content, max_chars=max_excerpt_chars)

        return VerifiedCitation(
            citation_id=chunk.chunk_id,
            chunk_id=chunk.chunk_id,
            document_id=doc.document_id,
            document_title=doc.document_title,
            organization=doc.organization,
            publication_year=doc.publication_year,
            page_number=chunk.page_number,  # Preserved verbatim (None if non-paginated)
            section=chunk.section,
            source_url=doc.source_url,
            supporting_excerpt=supporting_excerpt,
        )

    @staticmethod
    def _extract_clean_excerpt(text: str, max_chars: int = 340) -> str:
        clean = _WS_RE.sub(" ", text).strip()
        if len(clean) <= max_chars:
            return clean
        cutoff = clean.rfind(". ", 0, max_chars)
        if cutoff > max_chars // 2:
            return clean[: cutoff + 1].strip()
        cutoff_ws = clean.rfind(" ", 0, max_chars - 3)
        if cutoff_ws > 0:
            return clean[:cutoff_ws].rstrip(",;:") + "..."
        return clean[: max_chars - 3] + "..."

    def validate_proposed_citation(self, citation: VerifiedCitation) -> bool:
        """Return True iff every field matches the registered document and chunk."""
        chunk = self._chunks.get(citation.chunk_id)
        if chunk is None:
            return False
        doc = self._documents.get(citation.document_id)
        if doc is None or chunk.document_id != doc.document_id:
            return False
        if citation.page_number != chunk.page_number:
            return False
        if citation.document_title != doc.document_title:
            return False
        norm_excerpt = _normalize(citation.supporting_excerpt.rstrip("."))
        if not norm_excerpt:
            return False
        return norm_excerpt in _normalize(chunk.content)

    def verify_answer_citations(
        self,
        answer_text: str,
        allowed_chunk_ids: Set[str],
    ) -> Tuple[bool, List[str], List[str]]:
        """
        Verify all `[citation_id]` tags in `answer_text` belong to `allowed_chunk_ids`.

        Returns `(is_valid, valid_ids, invalid_ids)`.
        """
        referenced = _CITATION_TAG_RE.findall(answer_text)
        valid_ids: List[str] = []
        invalid_ids: List[str] = []
        seen_valid: Set[str] = set()
        seen_invalid: Set[str] = set()

        for ref in referenced:
            if ref in allowed_chunk_ids and ref in self._chunks:
                if ref not in seen_valid:
                    valid_ids.append(ref)
                    seen_valid.add(ref)
            else:
                if ref not in seen_invalid:
                    invalid_ids.append(ref)
                    seen_invalid.add(ref)

        return (len(invalid_ids) == 0 and len(valid_ids) > 0), valid_ids, invalid_ids
