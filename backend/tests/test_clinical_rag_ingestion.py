"""Tests for ClinicalDocumentProcessor (PDF/text extraction, metadata, chunking, dedup)."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

import pymupdf

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.services.rag_ingestion import (  # noqa: E402
    ClinicalDocumentProcessor,
    _clean_extracted_text,
)


def _create_sample_pdf(path: Path, pages: list[str]) -> None:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((50, 72), text, fontsize=11)
    doc.save(path)
    doc.close()


class TestClinicalDocumentProcessor(unittest.TestCase):
    """Verify structure-aware ingestion, metadata preservation, and deduplication."""

    def test_pdf_extraction_preserves_page_numbers_and_sections(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            pdf_path = root / "sample_guideline.pdf"
            _create_sample_pdf(
                pdf_path,
                [
                    (
                        "1. ICDR Severity Scale\n"
                        "Mild non-proliferative diabetic retinopathy presents with microaneurysms only. "
                        "Routine repeat retinal imaging is scheduled within 6 to 12 months."
                    ),
                    (
                        "2. Severe NPDR Criteria\n"
                        "Severe NPDR is defined by the 4-2-1 rule: more than 20 intraretinal hemorrhages "
                        "in all four quadrants, venous beading in two quadrants, or prominent IRMA in one quadrant."
                    ),
                ],
            )
            manifest = [
                {
                    "document_id": "sample-icdr-pdf",
                    "file_name": "sample_guideline.pdf",
                    "document_title": "Sample ICDR Clinical Guideline",
                    "organization": "Test Ophthalmology Council",
                    "publication_year": 2024,
                    "source_url": "https://example.org/icdr.pdf",
                    "document_type": "guideline_pdf",
                    "retrieval_date": "2026-12-13",
                    "license_or_access": "CC-BY 4.0",
                }
            ]
            (root / "sources_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

            processor = ClinicalDocumentProcessor(min_chunk_chars=40)
            result = processor.ingest_directory(root)

            self.assertEqual(result.errors, [])
            self.assertEqual(len(result.documents), 1)
            self.assertGreaterEqual(len(result.chunks), 2)

            p1_chunks = [c for c in result.chunks if c.page_number == 1]
            p2_chunks = [c for c in result.chunks if c.page_number == 2]
            self.assertTrue(p1_chunks)
            self.assertTrue(p2_chunks)
            self.assertIn("ICDR Severity Scale", p1_chunks[0].section)
            self.assertIn("Severe NPDR Criteria", p2_chunks[0].section)
            self.assertEqual(p2_chunks[0].organization, "Test Ophthalmology Council")
            self.assertEqual(p2_chunks[0].publication_year, 2024)

    def test_duplicate_documents_and_duplicate_chunks_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            shared_para = (
                "Annual dilated fundus examination is advised for patients with no apparent retinopathy "
                "and stable glycemic control. Prompt referral is needed when macular edema is suspected."
            )
            content_block = f"## Retinal Screening Protocol\n\n{shared_para}\n"
            second_doc = (
                f"## Follow-Up Section\n\n{shared_para}\n\n"
                "## Urgent Referral\n\n"
                "Severe non-proliferative diabetic retinopathy requires urgent retina specialist evaluation.\n"
            )
            (root / "doc_a.txt").write_text(content_block, encoding="utf-8")
            (root / "doc_a_copy.txt").write_text(content_block, encoding="utf-8")
            (root / "doc_b.txt").write_text(second_doc, encoding="utf-8")

            processor = ClinicalDocumentProcessor(min_chunk_chars=40)
            result = processor.ingest_directory(root)

            self.assertEqual(len(result.documents), 2)
            self.assertEqual(result.duplicate_documents_skipped, ["doc_a_copy.txt"])
            self.assertEqual(len(result.chunks), 2)
            self.assertEqual(result.duplicate_chunks_skipped, 1)

    def test_missing_metadata_is_not_fabricated_and_fingerprint_updates(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            txt_path = root / "unlisted_notes.txt"
            txt_path.write_text(
                "# Macular Edema\n\n"
                "Center-involving diabetic macular edema is treated with intravitreal anti-VEGF agents "
                "such as aflibercept, ranibizumab, or bevacizumab to preserve central visual acuity.",
                encoding="utf-8",
            )

            processor = ClinicalDocumentProcessor(min_chunk_chars=40)
            first = processor.ingest_directory(root)
            self.assertEqual(len(first.documents), 1)
            doc_meta = first.documents[0]
            self.assertIsNone(doc_meta.publication_year)
            self.assertIsNone(doc_meta.source_url)
            self.assertIsNone(doc_meta.organization)
            self.assertIsNone(first.chunks[0].page_number)

            # Modify file and confirm corpus fingerprint updates for re-indexing
            txt_path.write_text(
                txt_path.read_text(encoding="utf-8")
                + " Optical coherence tomography quantifies central retinal thickness.",
                encoding="utf-8",
            )
            second = processor.ingest_directory(root)
            self.assertNotEqual(first.corpus_fingerprint, second.corpus_fingerprint)

    def test_corrupted_pdf_diagram_glyphs_and_legal_boilerplate_are_filtered(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            pdf_path = root / "noisy_who.pdf"
            _create_sample_pdf(
                pdf_path,
                [
                    (
                        "Copyright Notice\n"
                        "World Intellectual Property Organization. (http://www.wipo.int/amc/en/mediation/rules/)\n"
                        "ISBN 978-92-890-5532-1. All rights reserved by the publisher.\n"
                    ),
                    (
                        "2. Clinical Classification\n"
                        "Fig. 2a. Garbled Chart \x1b\x1a\x19\x18\x17\x16\x15\x14\x13\x12\x11\x10\n"
                        "\uf0b7 Severe NPDR is defined by the 4-2-1 rule and requires prompt retina specialist referral.\n"
                    ),
                ],
            )
            processor = ClinicalDocumentProcessor(min_chunk_chars=40)
            result = processor.ingest_directory(root)
            self.assertEqual(result.errors, [])
            self.assertEqual(len(result.chunks), 1)
            content = result.chunks[0].content
            self.assertIn("4-2-1 rule", content)
            self.assertNotIn("World Intellectual Property", content)
            self.assertNotIn("\x1b", content)
            self.assertNotIn("\uf0b7", content)

            cleaned_direct = _clean_extracted_text(
                "\uf0b7 Severe NPDR\nGarbled \x1b\x1a\x19\x18\x17\x16"
            )
            self.assertIn("• Severe NPDR", cleaned_direct)
            self.assertNotIn("Garbled", cleaned_direct)


if __name__ == "__main__":
    unittest.main()
