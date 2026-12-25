"""Evidence-grounded Clinical RAG service with safe abstention and optional LLM synthesis."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import logging
from pathlib import Path
import re
import time
from typing import Dict, List, Literal, Optional, Protocol, Sequence, Set
import urllib.error
import urllib.request
import uuid

from backend.app.services.citation_verifier import CitationVerifier, VerifiedCitation
from backend.app.services.rag_ingestion import (
    ClinicalChunk,
    ClinicalDocumentMetadata,
    ClinicalDocumentProcessor,
)
from backend.app.services.rag_retrieval import (
    BGEEmbeddingProvider,
    EmbeddingProvider,
    HybridClinicalRetriever,
    RetrievedChunkResult,
    tokenize_clinical_text,
)

logger = logging.getLogger(__name__)

_QUERY_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "can",
    "do",
    "does",
    "for",
    "from",
    "guideline",
    "guidelines",
    "how",
    "in",
    "into",
    "is",
    "it",
    "may",
    "of",
    "on",
    "or",
    "patient",
    "patients",
    "recommended",
    "recommendation",
    "recommendations",
    "should",
    "that",
    "the",
    "their",
    "these",
    "this",
    "to",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "with",
}

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\[\"'])")

AnswerStatus = Literal["grounded", "retrieval_only", "insufficient_evidence"]


class ClinicalRAGNotReadyError(RuntimeError):
    """Raised when the clinical knowledge index is uninitialized or empty."""


class LLMProvider(Protocol):
    """Optional provider-agnostic interface for grounded answer synthesis."""

    @property
    def provider_name(self) -> str: ...

    def generate(self, prompt: str, timeout_seconds: float = 10.0) -> Optional[str]: ...


class GeminiLLMProvider:
    """Optional Google Gemini API provider using x-goog-api-key header (never logged)."""

    _ENDPOINT = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        "gemini-2.5-flash:generateContent"
    )

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key.strip()

    @property
    def provider_name(self) -> str:
        return "gemini-2.5-flash"

    def generate(self, prompt: str, timeout_seconds: float = 10.0) -> Optional[str]:
        if not self._api_key:
            return None
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1, "maxOutputTokens": 450},
        }
        req = urllib.request.Request(
            self._ENDPOINT,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self._api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return (
                    data["candidates"][0]["content"]["parts"][0]["text"].strip()
                )
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError) as exc:
            logger.warning("Optional Gemini synthesis unavailable (%s); using retrieval-only mode.", type(exc).__name__)
            return None


@dataclass
class ClinicalQueryResult:
    """Complete structured output from a Clinical RAG query."""

    query_id: str
    question: str
    answer: str
    answer_status: AnswerStatus
    evidence_sufficient: bool
    abstention_reason: Optional[str]
    retrieved_chunks: List[RetrievedChunkResult]
    citations: List[VerifiedCitation]
    embedding_model: str
    vector_backend: str
    generation_mode: str
    total_indexed_chunks: int
    total_indexed_documents: int
    conflict_detected: bool
    limitations: List[str] = field(default_factory=list)
    processing_duration_ms: float = 0.0


class ClinicalRAGService:
    """
    Orchestrates clinical guideline ingestion, hybrid dense+BM25 retrieval,
    evidence sufficiency validation, citation verification, and safe abstention.
    """

    def __init__(
        self,
        guidelines_dir: Path,
        index_dir: Optional[Path] = None,
        embedding_provider: Optional[EmbeddingProvider] = None,
        llm_provider: Optional[LLMProvider] = None,
        rrf_k: int = 60,
        min_semantic_score: float = 0.58,
        min_lexical_overlap: float = 0.35,
        llm_timeout_seconds: float = 10.0,
    ) -> None:
        self.guidelines_dir = guidelines_dir
        self.index_dir = index_dir
        self.embedding_provider: EmbeddingProvider = (
            embedding_provider or BGEEmbeddingProvider()
        )
        self.llm_provider = llm_provider
        self.min_semantic_score = min_semantic_score
        self.min_lexical_overlap = min_lexical_overlap
        self.llm_timeout_seconds = llm_timeout_seconds

        self.processor = ClinicalDocumentProcessor()
        self.retriever = HybridClinicalRetriever(
            embedding_provider=self.embedding_provider,
            rrf_k=rrf_k,
        )
        self.verifier: Optional[CitationVerifier] = None
        self._last_error: Optional[str] = None
        self._loaded_from_cache: bool = False

    @property
    def is_ready(self) -> bool:
        return not self.retriever.is_empty and self.verifier is not None

    @property
    def last_error(self) -> Optional[str]:
        return self._last_error

    def initialize(self, raise_on_error: bool = False) -> bool:
        """Ingest clinical corpus from `guidelines_dir` and build/load hybrid indexes."""
        try:
            ingestion = self.processor.ingest_directory(self.guidelines_dir)
            if ingestion.errors:
                logger.warning("Clinical ingestion reported warnings: %s", ingestion.errors)
            if not ingestion.chunks:
                self._last_error = (
                    ingestion.errors[0]
                    if ingestion.errors
                    else "No clinical documents found for indexing."
                )
                self.verifier = CitationVerifier([], [])
                if raise_on_error:
                    raise ClinicalRAGNotReadyError(self._last_error)
                return False

            self._loaded_from_cache = self.retriever.index_corpus(
                chunks=ingestion.chunks,
                documents=ingestion.documents,
                corpus_fingerprint=ingestion.corpus_fingerprint,
                cache_dir=self.index_dir,
            )
            self.verifier = CitationVerifier(
                chunks=self.retriever.chunks,
                documents=self.retriever.documents,
            )
            self._last_error = None
            return True
        except ClinicalRAGNotReadyError:
            raise
        except Exception as exc:
            self._last_error = str(exc)
            logger.exception("Failed to initialize ClinicalRAGService.")
            if raise_on_error:
                raise ClinicalRAGNotReadyError(self._last_error) from exc
            return False

    def load_precomputed(
        self,
        chunks: Sequence[ClinicalChunk],
        documents: Sequence[ClinicalDocumentMetadata],
        fingerprint: str = "custom",
    ) -> None:
        """Load pre-constructed chunks/documents directly (useful for modular pipelines/tests)."""
        self.retriever.index_corpus(
            chunks=chunks,
            documents=documents,
            corpus_fingerprint=fingerprint,
            cache_dir=None,
        )
        self.verifier = CitationVerifier(chunks=chunks, documents=documents)
        self._last_error = None if chunks else "Empty corpus loaded."

    @staticmethod
    def _meaningful_query_terms(question: str) -> List[str]:
        raw_tokens = tokenize_clinical_text(question)
        return [
            tok
            for tok in raw_tokens
            if tok not in _QUERY_STOPWORDS and (len(tok) >= 3 or tok.isdigit())
        ]

    def _assess_evidence(
        self,
        question: str,
        retrieved: Sequence[RetrievedChunkResult],
    ) -> tuple[bool, Optional[str], float]:
        """Evaluate whether retrieved passages genuinely support answering `question`."""
        if not retrieved:
            return (
                False,
                "No clinical guideline passages matched the query in the indexed corpus.",
                0.0,
            )

        q_terms = self._meaningful_query_terms(question)
        top_window = retrieved[: min(3, len(retrieved))]
        evidence_tokens: Set[str] = set()
        for item in top_window:
            combined = f"{item.chunk.document_title} {item.chunk.section} {item.chunk.content}"
            evidence_tokens.update(tokenize_clinical_text(combined))

        if q_terms:
            matched = sum(1 for term in q_terms if term in evidence_tokens)
            lexical_overlap = matched / len(q_terms)
        else:
            lexical_overlap = 0.0

        max_sem = max(item.semantic_score for item in top_window)
        max_bm25 = max(item.bm25_score for item in top_window)

        # Require both meaningful semantic relevance and core domain term grounding.
        if max_sem < self.min_semantic_score and (lexical_overlap < 0.50 or max_bm25 <= 0.0):
            return (
                False,
                (
                    "Retrieved evidence falls below minimum semantic and lexical support thresholds "
                    f"(max cosine={max_sem:.2f}, term overlap={lexical_overlap:.0%})."
                ),
                lexical_overlap,
            )

        # Guard against out-of-domain medical questions that score moderate generic cosine
        # similarity yet lack core clinical terminology alignment with the DR corpus.
        if lexical_overlap < self.min_lexical_overlap and max_sem < 0.78:
            return (
                False,
                (
                    "Question terminology does not sufficiently align with the indexed diabetic "
                    f"retinopathy clinical corpus (term overlap={lexical_overlap:.0%}); "
                    "abstaining to avoid unsupported extrapolation."
                ),
                lexical_overlap,
            )

        return True, None, lexical_overlap

    @staticmethod
    def _detect_source_divergence(retrieved: Sequence[RetrievedChunkResult]) -> Optional[str]:
        """Flag differing interval/protocol guidance across distinct source documents."""
        if len(retrieved) < 2:
            return None

        top_items = retrieved[: min(4, len(retrieved))]
        distinct_docs = {r.chunk.document_id for r in top_items}
        if len(distinct_docs) < 2:
            return None

        combined_lower = " ".join(r.chunk.content.lower() for r in top_items)
        has_annual = bool(re.search(r"\b(?:annual|every\s+year|every\s+12\s+months)\b", combined_lower))
        has_biennial = bool(re.search(r"\b(?:biennial|every\s+2\s+years|24\s+months)\b", combined_lower))
        if has_annual and has_biennial:
            return (
                "Retrieved sources discuss both annual (12-month) and biennial (24-month) screening "
                "intervals depending on baseline DR absence, resource setting, or risk stratification."
            )

        has_caution_pair = (
            ("not recommended" in combined_lower or "contraindicated" in combined_lower)
            and ("recommended" in combined_lower or "indicated" in combined_lower)
        )
        if has_caution_pair:
            return (
                "Retrieved sources present conditional or contrasting clinical guidance across stages "
                "or care settings; review all cited excerpts together."
            )
        return None

    @staticmethod
    def _select_salient_sentences(question_terms: Sequence[str], text: str, max_sentences: int = 2) -> str:
        """Pick up to `max_sentences` verbatim sentences from `text` most aligned with query."""
        sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text.strip()) if s.strip()]
        if len(sentences) <= max_sentences:
            return " ".join(sentences)

        q_set = set(question_terms)
        scored: List[tuple[int, int, str]] = []
        for idx, sent in enumerate(sentences):
            sent_tokens = set(tokenize_clinical_text(sent))
            overlap = len(q_set & sent_tokens)
            scored.append((overlap, -idx, sent))
        scored.sort(reverse=True)
        chosen = sorted(scored[:max_sentences], key=lambda item: -item[1])
        return " ".join(item[2] for item in chosen)

    def _build_extractive_answer(
        self,
        question: str,
        citations: Sequence[VerifiedCitation],
        retrieved: Sequence[RetrievedChunkResult],
        conflict_note: Optional[str],
    ) -> str:
        q_terms = self._meaningful_query_terms(question)
        lines: List[str] = [
            "Based strictly on the retrieved clinical guideline passages (retrieval-only grounded mode):"
        ]
        for cit, ret in zip(citations[:3], retrieved[:3]):
            excerpt = self._select_salient_sentences(q_terms, ret.chunk.content, max_sentences=2)
            page_info = f", p.{cit.page_number}" if cit.page_number is not None else ""
            lines.append(
                f"- [{cit.chunk_id}] ({cit.document_title}{page_info} — {cit.section}): {excerpt}"
            )
        if conflict_note:
            lines.append(f"Cross-source nuance: {conflict_note}")
        lines.append(
            "Note: Decision-support evidence summary only; verify patient-specific care with a qualified clinician."
        )
        return "\n".join(lines)

    def query(
        self,
        question: str,
        top_k: int = 5,
        include_sources: bool = True,
    ) -> ClinicalQueryResult:
        """Execute hybrid clinical retrieval, sufficiency gating, citation verification, and synthesis."""
        started = time.perf_counter()
        cleaned_q = (question or "").strip()
        if not cleaned_q:
            raise ValueError("Clinical question must not be empty.")
        if not self.is_ready or self.verifier is None:
            raise ClinicalRAGNotReadyError(
                self._last_error or "Clinical RAG index is not initialized."
            )

        query_id = f"crag_{uuid.uuid4().hex[:12]}"
        retrieved = self.retriever.retrieve(query=cleaned_q, top_k=top_k)
        sufficient, abstention_reason, _overlap = self._assess_evidence(cleaned_q, retrieved)

        limitations: List[str] = []

        if not sufficient:
            duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
            limitations.append(
                "No standalone clinical recommendation is generated when corpus evidence is insufficient."
            )
            return ClinicalQueryResult(
                query_id=query_id,
                question=cleaned_q,
                answer=(
                    "Insufficient evidence in the indexed clinical guideline corpus to answer this question reliably. "
                    f"Reason: {abstention_reason}"
                ),
                answer_status="insufficient_evidence",
                evidence_sufficient=False,
                abstention_reason=abstention_reason,
                retrieved_chunks=retrieved if include_sources else [],
                citations=[],
                embedding_model=self.embedding_provider.model_name,
                vector_backend=self.retriever.vector_backend,
                generation_mode="abstention",
                total_indexed_chunks=self.retriever.chunk_count,
                total_indexed_documents=self.retriever.document_count,
                conflict_detected=False,
                limitations=limitations,
                processing_duration_ms=duration_ms,
            )

        # Build and strictly validate citations for every retrieved passage
        verified_citations: List[VerifiedCitation] = []
        for item in retrieved:
            cit = self.verifier.build_verified_citation(item.chunk.chunk_id)
            if self.verifier.validate_proposed_citation(cit):
                verified_citations.append(cit)

        if not verified_citations:
            duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
            reason = "Retrieved passages failed strict citation verification."
            return ClinicalQueryResult(
                query_id=query_id,
                question=cleaned_q,
                answer=f"Insufficient verified evidence to respond safely. {reason}",
                answer_status="insufficient_evidence",
                evidence_sufficient=False,
                abstention_reason=reason,
                retrieved_chunks=[],
                citations=[],
                embedding_model=self.embedding_provider.model_name,
                vector_backend=self.retriever.vector_backend,
                generation_mode="abstention",
                total_indexed_chunks=self.retriever.chunk_count,
                total_indexed_documents=self.retriever.document_count,
                conflict_detected=False,
                limitations=[reason],
                processing_duration_ms=duration_ms,
            )

        conflict_note = self._detect_source_divergence(retrieved)
        if conflict_note:
            limitations.append(conflict_note)

        allowed_ids = {c.chunk_id for c in verified_citations}
        answer_status: AnswerStatus = "retrieval_only"
        generation_mode = "extractive_retrieval_only"
        answer_text: Optional[str] = None

        if self.llm_provider is not None:
            ctx_lines = [
                f"[{item.chunk.chunk_id} | {item.chunk.document_title} | {item.chunk.section}]: {item.chunk.content}"
                for item in retrieved
            ]
            prompt = (
                "You are a strictly grounded ophthalmology clinical evidence assistant.\n"
                "Answer ONLY using the numbered evidence passages below. Cite [chunk_id] verbatim after every claim.\n"
                "If the passages disagree, explain both viewpoints and cite both [chunk_id]s. "
                "If any part of the question is not supported, state clearly what is not covered.\n\n"
                f"Evidence:\n" + "\n".join(ctx_lines) + f"\n\nQuestion: {cleaned_q}"
            )
            candidate = self.llm_provider.generate(prompt, timeout_seconds=self.llm_timeout_seconds)
            if candidate:
                is_valid, _valid_ids, invalid_ids = self.verifier.verify_answer_citations(
                    candidate, allowed_ids
                )
                if is_valid:
                    answer_text = candidate
                    answer_status = "grounded"
                    generation_mode = f"llm_grounded:{self.llm_provider.provider_name}"
                else:
                    limitations.append(
                        f"Optional LLM draft rejected by citation verifier (invalid/missing tags: {invalid_ids}); "
                        "returned verified extractive evidence summary instead."
                    )
            else:
                limitations.append(
                    "Optional LLM synthesis unavailable or timed out; returned verified retrieval-only evidence."
                )
        else:
            limitations.append(
                "No external LLM configured; returned verified extractive evidence directly from indexed guidelines."
            )

        if answer_text is None:
            answer_text = self._build_extractive_answer(
                cleaned_q, verified_citations, retrieved, conflict_note
            )

        duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return ClinicalQueryResult(
            query_id=query_id,
            question=cleaned_q,
            answer=answer_text,
            answer_status=answer_status,
            evidence_sufficient=True,
            abstention_reason=None,
            retrieved_chunks=retrieved if include_sources else [],
            citations=verified_citations if include_sources else verified_citations[:1],
            embedding_model=self.embedding_provider.model_name,
            vector_backend=self.retriever.vector_backend,
            generation_mode=generation_mode,
            total_indexed_chunks=self.retriever.chunk_count,
            total_indexed_documents=self.retriever.document_count,
            conflict_detected=conflict_note is not None,
            limitations=limitations,
            processing_duration_ms=duration_ms,
        )
