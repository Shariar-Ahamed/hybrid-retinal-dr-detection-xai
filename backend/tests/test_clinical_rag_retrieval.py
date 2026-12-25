"""Tests for HybridClinicalRetriever (semantic + BM25 + Reciprocal Rank Fusion)."""

from pathlib import Path
import sys
import tempfile
from typing import Sequence
import unittest

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.services.rag_ingestion import (  # noqa: E402
    ClinicalChunk,
    ClinicalDocumentMetadata,
)
from backend.app.services.rag_retrieval import (  # noqa: E402
    HybridClinicalRetriever,
    tokenize_clinical_text,
)


class _DeterministicConceptEmbedder:
    """
    Deterministic concept-based embedder for fast unit tests without loading HF weights.
    Maps clinical concept synonyms into orthogonal vector axes.
    """

    model_name = "deterministic-concept-unit-test-v1"
    dimension = 6

    def _embed_one(self, text: str) -> np.ndarray:
        t = text.lower()
        vec = np.array(
            [
                1.0 if any(k in t for k in ("4-2-1", "severe npdr", "venous beading", "irma")) else 0.0,
                1.0 if any(k in t for k in ("macular edema", "dme", "anti-vegf", "ranibizumab", "aflibercept", "vascular permeability")) else 0.0,
                1.0 if any(k in t for k in ("proliferative", "neovascularization", "prp", "panretinal", "new vessels")) else 0.0,
                1.0 if any(k in t for k in ("microaneurysm", "mild npdr", "early lesion", "capillary outpouching")) else 0.0,
                1.0 if any(k in t for k in ("screening", "wilson", "jungner", "fundus photography", "interval")) else 0.0,
                0.05,
            ],
            dtype=np.float32,
        )
        return vec / (np.linalg.norm(vec) + 1e-12)

    def encode_documents(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        return np.vstack([self._embed_one(t) for t in texts]).astype(np.float32)

    def encode_query(self, query: str) -> np.ndarray:
        return self._embed_one(query)


def _sample_corpus():
    doc = ClinicalDocumentMetadata(
        document_id="test-doc",
        document_title="Clinical DR Reference",
        organization="Test Org",
        publication_year=2025,
        source_url="https://example.org/dr",
        document_type="guideline_pdf",
        retrieval_date="2026-12-13",
        license_or_access="CC-BY 4.0",
        file_name="dr.pdf",
        sha256="abc123",
    )
    entries = [
        (
            "test-doc__p1_0001",
            1,
            "Severe NPDR",
            "Severe NPDR follows the 4-2-1 rule: hemorrhages in 4 quadrants, venous beading in 2 quadrants, or IRMA in 1 quadrant.",
        ),
        (
            "test-doc__p2_0002",
            2,
            "Diabetic Macular Edema",
            "Center-involving diabetic macular edema (DME) is treated primarily with intravitreal anti-VEGF therapy such as aflibercept or ranibizumab.",
        ),
        (
            "test-doc__p3_0003",
            3,
            "Proliferative DR",
            "Proliferative diabetic retinopathy exhibits neovascularization on the optic disc and requires urgent panretinal photocoagulation.",
        ),
        (
            "test-doc__p4_0004",
            4,
            "Mild NPDR",
            "Mild NPDR shows isolated microaneurysms representing focal capillary outpouchings.",
        ),
        (
            "test-doc__p5_0005",
            5,
            "Duplicate Entry",
            "Mild NPDR shows isolated microaneurysms representing focal capillary outpouchings.",
        ),
    ]
    chunks = [
        ClinicalChunk(
            chunk_id=cid,
            document_id=doc.document_id,
            document_title=doc.document_title,
            organization=doc.organization,
            publication_year=doc.publication_year,
            page_number=pg,
            section=sec,
            source_url=doc.source_url,
            document_type=doc.document_type,
            retrieval_date=doc.retrieval_date,
            license_or_access=doc.license_or_access,
            content=txt,
            content_hash=f"hash_{abs(hash(txt))}",
        )
        for cid, pg, sec, txt in entries
    ]
    return [doc], chunks


class TestHybridClinicalRetriever(unittest.TestCase):
    """Verify dense, BM25, RRF fusion, deduplication, caching, and empty index handling."""

    def test_empty_index_returns_empty_without_crashing(self):
        retriever = HybridClinicalRetriever(embedding_provider=_DeterministicConceptEmbedder())
        self.assertTrue(retriever.is_empty)
        self.assertEqual(retriever.retrieve("What is PDR?"), [])

    def test_hybrid_bm25_and_semantic_ranking_and_deduplication(self):
        docs, chunks = _sample_corpus()
        retriever = HybridClinicalRetriever(embedding_provider=_DeterministicConceptEmbedder())
        retriever.index_corpus(chunks=chunks, documents=docs, corpus_fingerprint="fp1")

        # 1. Exact clinical term BM25 + semantic: 4-2-1 rule
        res_421 = retriever.retrieve("Explain the 4-2-1 rule for severe NPDR", top_k=3)
        self.assertEqual(res_421[0].chunk.chunk_id, "test-doc__p1_0001")
        self.assertIsNotNone(res_421[0].bm25_rank)
        self.assertIsNotNone(res_421[0].semantic_rank)

        # 2. Pure semantic paraphrase (uses "new vessels" rather than exact "neovascularization")
        res_sem = retriever.retrieve("new vessels growing on the retina", top_k=3)
        self.assertEqual(res_sem[0].chunk.chunk_id, "test-doc__p3_0003")

        # 3. Duplicate content_hash in chunk 4 & 5 must only appear once
        res_mild = retriever.retrieve("microaneurysms capillary outpouching", top_k=5)
        mild_hashes = [r.chunk.content_hash for r in res_mild]
        self.assertEqual(len(mild_hashes), len(set(mild_hashes)))

    def test_index_cache_save_load_and_fingerprint_invalidation(self):
        docs, chunks = _sample_corpus()
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_dir = Path(tmpdir)
            r1 = HybridClinicalRetriever(embedding_provider=_DeterministicConceptEmbedder())
            loaded_from_cache = r1.index_corpus(
                chunks=chunks,
                documents=docs,
                corpus_fingerprint="fp_v1",
                cache_dir=cache_dir,
            )
            self.assertFalse(loaded_from_cache)

            r2 = HybridClinicalRetriever(embedding_provider=_DeterministicConceptEmbedder())
            loaded_again = r2.index_corpus(
                chunks=chunks,
                documents=docs,
                corpus_fingerprint="fp_v1",
                cache_dir=cache_dir,
            )
            self.assertTrue(loaded_again)
            self.assertEqual(r2.chunk_count, len(chunks))

            # Fingerprint change triggers rebuild
            loaded_changed = r2.index_corpus(
                chunks=chunks,
                documents=docs,
                corpus_fingerprint="fp_v2",
                cache_dir=cache_dir,
            )
            self.assertFalse(loaded_changed)

    def test_clinical_tokenizer_preserves_compound_terms(self):
        toks = tokenize_clinical_text("ETDRS 4-2-1 rule and anti-VEGF for Grade-3 IRMA")
        self.assertIn("4-2-1", toks)
        self.assertIn("anti-vegf", toks)
        self.assertIn("irma", toks)


if __name__ == "__main__":
    unittest.main()
