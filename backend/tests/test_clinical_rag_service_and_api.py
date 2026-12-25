"""Tests for CitationVerifier, ClinicalRAGService, and POST /api/v1/clinical-rag/query."""

from pathlib import Path
import sys
import tempfile
from typing import Optional
import unittest

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import Settings, get_settings  # noqa: E402
from backend.app.main import create_app  # noqa: E402
from backend.app.services.citation_verifier import (  # noqa: E402
    CitationValidationError,
    CitationVerifier,
    VerifiedCitation,
)
from backend.app.services.clinical_rag_service import ClinicalRAGService  # noqa: E402
from backend.app.services.rag_ingestion import (  # noqa: E402
    ClinicalChunk,
    ClinicalDocumentMetadata,
)
from backend.tests.test_clinical_rag_retrieval import _DeterministicConceptEmbedder  # noqa: E402


class _MockLLMProvider:
    def __init__(self, response_text: Optional[str]) -> None:
        self._response_text = response_text
        self.provider_name = "mock-llm"

    def generate(self, prompt: str, timeout_seconds: float = 10.0) -> Optional[str]:
        return self._response_text


def _build_conflict_corpus():
    doc1 = ClinicalDocumentMetadata(
        document_id="who-test",
        document_title="WHO Screening Guide",
        organization="WHO Europe",
        publication_year=2020,
        source_url="https://iris.who.int/handle/10665/336660",
        document_type="guideline_pdf",
        retrieval_date="2026-12-13",
        license_or_access="CC BY-NC-SA 3.0 IGO",
        file_name="who.pdf",
        sha256="h1",
    )
    doc2 = ClinicalDocumentMetadata(
        document_id="ico-test",
        document_title="ICO Diabetic Eye Care Guide",
        organization="ICO / VISION 2020",
        publication_year=2015,
        source_url="https://example.org/ico.pdf",
        document_type="guideline_pdf",
        retrieval_date="2026-12-13",
        license_or_access="Non-commercial",
        file_name="ico.pdf",
        sha256="h2",
    )
    c1 = ClinicalChunk(
        chunk_id="who-test__p10_0001",
        document_id="who-test",
        document_title=doc1.document_title,
        organization=doc1.organization,
        publication_year=2020,
        page_number=10,
        section="Screening Intervals",
        source_url=doc1.source_url,
        document_type=doc1.document_type,
        retrieval_date=doc1.retrieval_date,
        license_or_access=doc1.license_or_access,
        content="For low-risk patients with no retinopathy, biennial screening every 24 months may be adopted under systematic programmes.",
        content_hash="c1hash",
    )
    c2 = ClinicalChunk(
        chunk_id="ico-test__p8_0001",
        document_id="ico-test",
        document_title=doc2.document_title,
        organization=doc2.organization,
        publication_year=2015,
        page_number=8,
        section="Screening Intervals",
        source_url=doc2.source_url,
        document_type=doc2.document_type,
        retrieval_date=doc2.retrieval_date,
        license_or_access=doc2.license_or_access,
        content="Patients with diabetes and no apparent diabetic retinopathy are advised annual screening every 12 months via fundus photography.",
        content_hash="c2hash",
    )
    c3 = ClinicalChunk(
        chunk_id="ico-test__txt_0002",
        document_id="ico-test",
        document_title=doc2.document_title,
        organization=doc2.organization,
        publication_year=2015,
        page_number=None,
        section="Severe NPDR",
        source_url=doc2.source_url,
        document_type="clinical_text",
        retrieval_date=doc2.retrieval_date,
        license_or_access=doc2.license_or_access,
        content="Severe NPDR meets the 4-2-1 rule and mandates urgent ophthalmology referral.",
        content_hash="c3hash",
    )
    return [doc1, doc2], [c1, c2, c3]


class TestCitationVerifierAndService(unittest.TestCase):
    """Test citation validation, abstention, conflict detection, and LLM fallback."""

    def test_citation_verifier_accepts_valid_and_rejects_fabricated_citations(self):
        docs, chunks = _build_conflict_corpus()
        verifier = CitationVerifier(chunks=chunks, documents=docs)

        valid_cit = verifier.build_verified_citation("ico-test__txt_0002")
        self.assertTrue(verifier.validate_proposed_citation(valid_cit))
        # Page number must stay None when chunk had page_number=None
        self.assertIsNone(valid_cit.page_number)

        with self.assertRaises(CitationValidationError):
            verifier.build_verified_citation("unknown-chunk-99")

        with self.assertRaises(CitationValidationError):
            verifier.build_verified_citation("ico-test__txt_0002", excerpt="Invented clinical dosage claim.")

        fake_doc_cit = VerifiedCitation(
            citation_id="ico-test__txt_0002",
            chunk_id="ico-test__txt_0002",
            document_id="nonexistent-doc",
            document_title="Fake Doc",
            organization=None,
            publication_year=None,
            page_number=None,
            section="Severe NPDR",
            source_url=None,
            supporting_excerpt="Severe NPDR meets the 4-2-1 rule",
        )
        self.assertFalse(verifier.validate_proposed_citation(fake_doc_cit))

    def test_abstention_on_unrelated_query_and_conflict_surfacing(self):
        docs, chunks = _build_conflict_corpus()
        svc = ClinicalRAGService(
            guidelines_dir=Path("."),
            embedding_provider=_DeterministicConceptEmbedder(),
            min_semantic_score=0.58,
            min_lexical_overlap=0.35,
        )
        svc.load_precomputed(chunks=chunks, documents=docs)

        # Unrelated question -> must abstain safely
        off_topic = svc.query("How do I fix a broken refrigerator compressor?")
        self.assertEqual(off_topic.answer_status, "insufficient_evidence")
        self.assertFalse(off_topic.evidence_sufficient)
        self.assertEqual(off_topic.citations, [])
        self.assertIsNotNone(off_topic.abstention_reason)

        # Conflicting interval question -> must surface divergence across WHO & ICO
        interval_res = svc.query("What screening interval is recommended for fundus photography when no DR is present?")
        self.assertTrue(interval_res.evidence_sufficient)
        self.assertTrue(interval_res.conflict_detected)
        self.assertGreaterEqual(len(interval_res.citations), 2)
        self.assertIn("annual", interval_res.answer.lower())

    def test_llm_citation_verification_accepts_grounded_and_rejects_hallucinated(self):
        docs, chunks = _build_conflict_corpus()

        # 1. Valid LLM draft referencing actual retrieved chunk ID
        good_svc = ClinicalRAGService(
            guidelines_dir=Path("."),
            embedding_provider=_DeterministicConceptEmbedder(),
            llm_provider=_MockLLMProvider("Severe NPDR is defined by the 4-2-1 rule [ico-test__txt_0002]."),
        )
        good_svc.load_precomputed(chunks=chunks, documents=docs)
        res_good = good_svc.query("What is the 4-2-1 rule for severe NPDR?")
        self.assertEqual(res_good.answer_status, "grounded")
        self.assertIn("[ico-test__txt_0002]", res_good.answer)

        # 2. LLM draft fabricating an unverified citation tag -> must be rejected cleanly
        bad_svc = ClinicalRAGService(
            guidelines_dir=Path("."),
            embedding_provider=_DeterministicConceptEmbedder(),
            llm_provider=_MockLLMProvider("Severe NPDR needs surgery [FAKE-UNVERIFIED-99]."),
        )
        bad_svc.load_precomputed(chunks=chunks, documents=docs)
        res_bad = bad_svc.query("What is the 4-2-1 rule for severe NPDR?")
        self.assertEqual(res_bad.answer_status, "retrieval_only")
        self.assertNotIn("FAKE-UNVERIFIED-99", res_bad.answer)
        self.assertTrue(any("rejected by citation verifier" in lim.lower() for lim in res_bad.limitations))

        # 3. LLM unavailable (returns None) -> retrieval_only succeeds cleanly
        none_svc = ClinicalRAGService(
            guidelines_dir=Path("."),
            embedding_provider=_DeterministicConceptEmbedder(),
            llm_provider=_MockLLMProvider(None),
        )
        none_svc.load_precomputed(chunks=chunks, documents=docs)
        res_none = none_svc.query("What is the 4-2-1 rule for severe NPDR?")
        self.assertEqual(res_none.answer_status, "retrieval_only")
        self.assertGreaterEqual(len(res_none.citations), 1)


class TestClinicalRAGAPI(unittest.TestCase):
    """Integration tests for POST /api/v1/clinical-rag/query."""

    def test_api_empty_invalid_and_unavailable_index_responses(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            empty_dir = Path(tmpdir) / "empty_guidelines"
            empty_dir.mkdir()
            app = create_app(
                custom_settings=Settings(
                    clinical_guidelines_dir=empty_dir,
                    clinical_index_dir=Path(tmpdir) / "empty_idx",
                    rag_auto_initialize_on_startup=False,
                )
            )
            client = TestClient(app)

            # Empty / whitespace question -> 422 Pydantic validation
            empty_resp = client.post("/api/v1/clinical-rag/query", json={"question": "   "})
            self.assertEqual(empty_resp.status_code, 422)

            bad_topk = client.post(
                "/api/v1/clinical-rag/query",
                json={"question": "What is DR?", "top_k": 50},
            )
            self.assertEqual(bad_topk.status_code, 422)

            # Unavailable/empty corpus -> 503 safely
            unavail_resp = client.post(
                "/api/v1/clinical-rag/query",
                json={"question": "What is severe NPDR?"},
            )
            self.assertEqual(unavail_resp.status_code, 503)
            self.assertEqual(unavail_resp.json()["detail"]["code"], "clinical_rag_unavailable")

    def test_api_injected_service_successful_and_insufficient_evidence(self):
        docs, chunks = _build_conflict_corpus()
        app = create_app(custom_settings=Settings(rag_auto_initialize_on_startup=False))
        svc = ClinicalRAGService(
            guidelines_dir=Path("."),
            embedding_provider=_DeterministicConceptEmbedder(),
            min_semantic_score=0.58,
            min_lexical_overlap=0.35,
        )
        svc.load_precomputed(chunks=chunks, documents=docs)
        app.state.clinical_rag_service = svc

        client = TestClient(app)

        ok_resp = client.post(
            "/api/v1/clinical-rag/query",
            json={"question": "What is the 4-2-1 rule for severe NPDR?", "top_k": 3, "include_sources": True},
        )
        self.assertEqual(ok_resp.status_code, 200)
        body = ok_resp.json()
        self.assertTrue(body["query_id"].startswith("crag_"))
        self.assertEqual(body["answer_status"], "retrieval_only")
        self.assertTrue(body["evidence_sufficient"])
        self.assertGreaterEqual(len(body["citations"]), 1)
        self.assertEqual(body["citations"][0]["chunk_id"], "ico-test__txt_0002")

        abs_resp = client.post(
            "/api/v1/clinical-rag/query",
            json={"question": "How do you repair a broken refrigerator compressor?", "top_k": 3},
        )
        self.assertEqual(abs_resp.status_code, 200)
        abs_body = abs_resp.json()
        self.assertEqual(abs_body["answer_status"], "insufficient_evidence")
        self.assertFalse(abs_body["evidence_sufficient"])
        self.assertEqual(abs_body["citations"], [])

    def test_real_clinical_corpus_api_end_to_end_if_indexed(self):
        settings = get_settings()
        if not (settings.clinical_guidelines_dir / "sources_manifest.json").exists():
            self.skipTest("Clinical guideline corpus not present.")

        app = create_app()
        client = TestClient(app)

        resp = client.post(
            "/api/v1/clinical-rag/query",
            json={
                "question": "How is diabetic macular edema diagnosed and treated with anti-VEGF therapy?",
                "top_k": 4,
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["evidence_sufficient"])
        self.assertGreaterEqual(len(data["citations"]), 1)
        self.assertEqual(data["retrieval_metadata"]["total_indexed_documents"], 4)

        off_resp = client.post(
            "/api/v1/clinical-rag/query",
            json={"question": "What chemotherapy regimen treats pancreatic adenocarcinoma?", "top_k": 4},
        )
        self.assertEqual(off_resp.status_code, 200)
        self.assertFalse(off_resp.json()["evidence_sufficient"])
        self.assertEqual(off_resp.json()["answer_status"], "insufficient_evidence")


if __name__ == "__main__":
    unittest.main()
