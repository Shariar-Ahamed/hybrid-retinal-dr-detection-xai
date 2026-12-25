"""Hybrid dense (BGE + FAISS) and lexical (BM25) Clinical RAG retrieval."""

from __future__ import annotations

from dataclasses import dataclass
import json
import logging
from pathlib import Path
import re
import threading
from typing import Dict, List, Optional, Protocol, Sequence

import numpy as np
from rank_bm25 import BM25Okapi

from backend.app.services.rag_ingestion import ClinicalChunk, ClinicalDocumentMetadata

try:
    import faiss  # type: ignore

    FAISS_AVAILABLE = True
except ImportError:
    faiss = None
    FAISS_AVAILABLE = False

logger = logging.getLogger(__name__)

_CLINICAL_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-/][a-z0-9]+)*", re.IGNORECASE)


def tokenize_clinical_text(text: str) -> List[str]:
    """
    Tokenize clinical text preserving compound retinal identifiers such as
    `4-2-1`, `anti-vegf`, `grade-3`, `npdr`, `pdr`, `dme`, `hba1c`, `icdr`, `irma`,
    while also emitting sub-tokens for hyphenated/slash phrases so partial matches succeed.
    """
    tokens: List[str] = []
    for raw in _CLINICAL_TOKEN_RE.findall(text.lower()):
        tokens.append(raw)
        if "-" in raw or "/" in raw:
            parts = [p for p in re.split(r"[-/]", raw) if p]
            if len(parts) > 1:
                tokens.extend(parts)
    return tokens


class EmbeddingProvider(Protocol):
    """Protocol for dense text embedding models."""

    @property
    def model_name(self) -> str: ...

    @property
    def dimension(self) -> int: ...

    def encode_documents(self, texts: Sequence[str]) -> np.ndarray: ...

    def encode_query(self, query: str) -> np.ndarray: ...


class BGEEmbeddingProvider:
    """
    Real semantic embedding provider powered by `sentence-transformers` (default:
    `BAAI/bge-small-en-v1.5`, 384-D normalized cosine embeddings).
    """

    _BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5", device: str = "cpu") -> None:
        self._model_name = model_name
        self._device = device
        self._lock = threading.Lock()
        self._model = None
        self._dimension: Optional[int] = None

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimension(self) -> int:
        self._ensure_loaded()
        assert self._dimension is not None
        return self._dimension

    def _ensure_loaded(self) -> None:
        if self._model is not None:
            return
        with self._lock:
            if self._model is not None:
                return
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(self._model_name, device=self._device)
            dim_fn = getattr(model, "get_embedding_dimension", None) or model.get_sentence_embedding_dimension
            dim = dim_fn()
            self._dimension = int(dim) if dim is not None else 384
            self._model = model

    def encode_documents(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        self._ensure_loaded()
        assert self._model is not None
        with self._lock:
            vecs = self._model.encode(
                list(texts),
                batch_size=32,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        return np.asarray(vecs, dtype=np.float32)

    def encode_query(self, query: str) -> np.ndarray:
        self._ensure_loaded()
        assert self._model is not None
        prefixed = (
            f"{self._BGE_QUERY_PREFIX}{query.strip()}"
            if "bge" in self._model_name.lower()
            else query.strip()
        )
        with self._lock:
            vec = self._model.encode(
                [prefixed],
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        return np.asarray(vec[0], dtype=np.float32)


@dataclass(frozen=True)
class RetrievedChunkResult:
    """Ranked clinical chunk with semantic, BM25, and fused RRF scores."""

    chunk: ClinicalChunk
    rank: int
    rrf_score: float
    semantic_score: float
    bm25_score: float
    semantic_rank: Optional[int]
    bm25_rank: Optional[int]


class HybridClinicalRetriever:
    """
    Hybrid dense + BM25 retriever fused via Reciprocal Rank Fusion (RRF).

    Supports disk caching keyed by corpus + embedding fingerprint so restarts
    load precomputed embeddings rapidly while automatically re-indexing when
    clinical source files change.
    """

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        rrf_k: int = 60,
        dense_weight: float = 1.0,
        bm25_weight: float = 1.0,
    ) -> None:
        self.embedding_provider = embedding_provider
        self.rrf_k = rrf_k
        self.dense_weight = dense_weight
        self.bm25_weight = bm25_weight

        self._chunks: List[ClinicalChunk] = []
        self._documents: List[ClinicalDocumentMetadata] = []
        self._chunk_by_id: Dict[str, ClinicalChunk] = {}
        self._doc_by_id: Dict[str, ClinicalDocumentMetadata] = {}
        self._embeddings: Optional[np.ndarray] = None
        self._faiss_index = None
        self._bm25: Optional[BM25Okapi] = None
        self._fingerprint: str = ""
        self._lock = threading.RLock()

    @property
    def is_empty(self) -> bool:
        return len(self._chunks) == 0

    @property
    def chunk_count(self) -> int:
        return len(self._chunks)

    @property
    def document_count(self) -> int:
        return len(self._documents)

    @property
    def documents(self) -> List[ClinicalDocumentMetadata]:
        return list(self._documents)

    @property
    def chunks(self) -> List[ClinicalChunk]:
        return list(self._chunks)

    @property
    def vector_backend(self) -> str:
        return "FAISS IndexFlatIP" if (FAISS_AVAILABLE and self._faiss_index is not None) else "NumPy Exact Cosine"

    def _build_indexes(
        self,
        chunks: Sequence[ClinicalChunk],
        documents: Sequence[ClinicalDocumentMetadata],
        embeddings: np.ndarray,
        fingerprint: str,
    ) -> None:
        with self._lock:
            self._chunks = list(chunks)
            self._documents = list(documents)
            self._chunk_by_id = {c.chunk_id: c for c in self._chunks}
            self._doc_by_id = {d.document_id: d for d in self._documents}
            self._fingerprint = fingerprint

            if not self._chunks:
                self._embeddings = None
                self._faiss_index = None
                self._bm25 = None
                return

            norms = np.linalg.norm(embeddings, axis=1, keepdims=True) + 1e-12
            norm_emb = (embeddings / norms).astype(np.float32)
            self._embeddings = norm_emb

            if FAISS_AVAILABLE:
                idx = faiss.IndexFlatIP(norm_emb.shape[1])
                idx.add(norm_emb)
                self._faiss_index = idx
            else:
                self._faiss_index = None

            tokenized_corpus = [
                tokenize_clinical_text(f"{c.document_title} {c.section} {c.content}")
                for c in self._chunks
            ]
            self._bm25 = BM25Okapi(tokenized_corpus)

    def index_corpus(
        self,
        chunks: Sequence[ClinicalChunk],
        documents: Sequence[ClinicalDocumentMetadata],
        corpus_fingerprint: str,
        cache_dir: Optional[Path] = None,
    ) -> bool:
        """
        Index chunks or load from `cache_dir` when fingerprint matches.

        Returns True if loaded from cache, False if freshly embedded/indexed.
        """
        full_fp = f"{corpus_fingerprint}::{self.embedding_provider.model_name}"
        if cache_dir is not None and self._try_load_cache(cache_dir, full_fp):
            return True

        if not chunks:
            self._build_indexes([], documents, np.zeros((0, 1), dtype=np.float32), full_fp)
            return False

        doc_texts = [f"{c.section}: {c.content}" for c in chunks]
        embeddings = self.embedding_provider.encode_documents(doc_texts)
        self._build_indexes(chunks, documents, embeddings, full_fp)

        if cache_dir is not None:
            self._save_cache(cache_dir, full_fp, embeddings)
        return False

    def _try_load_cache(self, cache_dir: Path, expected_fingerprint: str) -> bool:
        meta_path = cache_dir / "index_meta.json"
        chunks_path = cache_dir / "chunks.json"
        docs_path = cache_dir / "documents.json"
        emb_path = cache_dir / "embeddings.npy"
        if not (meta_path.exists() and chunks_path.exists() and docs_path.exists() and emb_path.exists()):
            return False
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta.get("fingerprint") != expected_fingerprint:
                return False
            raw_chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
            raw_docs = json.loads(docs_path.read_text(encoding="utf-8"))
            embeddings = np.load(emb_path)
            if len(raw_chunks) != int(embeddings.shape[0]):
                return False
            chunks = [ClinicalChunk.from_dict(item) for item in raw_chunks]
            documents = [ClinicalDocumentMetadata(**item) for item in raw_docs]
            self._build_indexes(chunks, documents, embeddings, expected_fingerprint)
            logger.info("Loaded cached clinical index (%d chunks).", len(chunks))
            return True
        except Exception as exc:
            logger.warning("Clinical index cache invalid, rebuilding: %s", exc)
            return False

    def _save_cache(self, cache_dir: Path, fingerprint: str, embeddings: np.ndarray) -> None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        (cache_dir / "chunks.json").write_text(
            json.dumps([c.to_dict() for c in self._chunks], indent=2),
            encoding="utf-8",
        )
        (cache_dir / "documents.json").write_text(
            json.dumps([d.__dict__ for d in self._documents], indent=2),
            encoding="utf-8",
        )
        np.save(cache_dir / "embeddings.npy", embeddings.astype(np.float32))
        (cache_dir / "index_meta.json").write_text(
            json.dumps(
                {
                    "fingerprint": fingerprint,
                    "embedding_model": self.embedding_provider.model_name,
                    "chunk_count": len(self._chunks),
                    "document_count": len(self._documents),
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def get_chunk(self, chunk_id: str) -> Optional[ClinicalChunk]:
        return self._chunk_by_id.get(chunk_id)

    def get_document(self, document_id: str) -> Optional[ClinicalDocumentMetadata]:
        return self._doc_by_id.get(document_id)

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        candidate_pool: Optional[int] = None,
    ) -> List[RetrievedChunkResult]:
        """Execute hybrid semantic + BM25 retrieval fused via Reciprocal Rank Fusion."""
        if not query or not query.strip():
            return []

        with self._lock:
            if not self._chunks or self._embeddings is None or self._bm25 is None:
                return []

            n_chunks = len(self._chunks)
            k_final = max(1, min(top_k, n_chunks))
            pool_size = min(n_chunks, max(k_final * 4, candidate_pool or 25))

            # 1. Dense semantic search
            q_vec = self.embedding_provider.encode_query(query).reshape(-1).astype(np.float32)
            q_vec = q_vec / (np.linalg.norm(q_vec) + 1e-12)

            if FAISS_AVAILABLE and self._faiss_index is not None:
                scores, indices = self._faiss_index.search(q_vec.reshape(1, -1), n_chunks)
                sem_scores = np.zeros(n_chunks, dtype=np.float32)
                sem_order = [int(i) for i in indices[0] if i >= 0]
                for idx_val, s_val in zip(indices[0], scores[0]):
                    if idx_val >= 0:
                        sem_scores[int(idx_val)] = float(s_val)
            else:
                sem_scores = np.dot(self._embeddings, q_vec).astype(np.float32)
                sem_order = np.argsort(-sem_scores).tolist()

            sem_ranks: Dict[int, int] = {}
            for rank_pos, idx_val in enumerate(sem_order[:pool_size], start=1):
                sem_ranks[int(idx_val)] = rank_pos

            # 2. Lexical BM25 search
            q_tokens = tokenize_clinical_text(query)
            if q_tokens:
                bm25_scores = np.asarray(self._bm25.get_scores(q_tokens), dtype=np.float32)
                bm25_order = [int(i) for i in np.argsort(-bm25_scores) if bm25_scores[i] > 0.0]
            else:
                bm25_scores = np.zeros(n_chunks, dtype=np.float32)
                bm25_order = []

            bm25_ranks: Dict[int, int] = {}
            for rank_pos, idx_val in enumerate(bm25_order[:pool_size], start=1):
                bm25_ranks[int(idx_val)] = rank_pos

            # 3. Reciprocal Rank Fusion (RRF) + deduplication by content_hash
            candidate_indices = set(sem_ranks.keys()) | set(bm25_ranks.keys())
            scored: List[tuple[float, float, int]] = []
            for idx_val in candidate_indices:
                rrf = 0.0
                if idx_val in sem_ranks:
                    rrf += self.dense_weight / (self.rrf_k + sem_ranks[idx_val])
                if idx_val in bm25_ranks:
                    rrf += self.bm25_weight / (self.rrf_k + bm25_ranks[idx_val])
                scored.append((rrf, float(sem_scores[idx_val]), idx_val))

            scored.sort(key=lambda item: (item[0], item[1]), reverse=True)

            results: List[RetrievedChunkResult] = []
            seen_hashes = set()
            for rrf_score, sem_score, idx_val in scored:
                chunk = self._chunks[idx_val]
                if chunk.content_hash in seen_hashes:
                    continue
                seen_hashes.add(chunk.content_hash)
                results.append(
                    RetrievedChunkResult(
                        chunk=chunk,
                        rank=len(results) + 1,
                        rrf_score=round(float(rrf_score), 6),
                        semantic_score=round(float(sem_score), 4),
                        bm25_score=round(float(bm25_scores[idx_val]), 4),
                        semantic_rank=sem_ranks.get(idx_val),
                        bm25_rank=bm25_ranks.get(idx_val),
                    )
                )
                if len(results) >= k_final:
                    break

            return results
