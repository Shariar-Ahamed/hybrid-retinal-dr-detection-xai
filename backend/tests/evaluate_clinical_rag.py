"""Transparent retrieval & grounding evaluation script on the real ingested DR corpus."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict, List

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import get_settings  # noqa: E402
from backend.app.services.clinical_rag_service import ClinicalRAGService  # noqa: E402

EVAL_DATASET: List[Dict] = [
    {
        "question": "What are the defining features of mild and moderate non-proliferative diabetic retinopathy under ICDR?",
        "expected_doc_ids": ["pmc13796966-dr-review-2026", "ico-vision2020-dr-2015", "who-dr-screening-2020"],
        "expected_terms": ["microaneurysm", "hemorrhage"],
        "should_abstain": False,
    },
    {
        "question": "What is the 4-2-1 rule for severe non-proliferative diabetic retinopathy?",
        "expected_doc_ids": ["pmc13796966-dr-review-2026", "ico-vision2020-dr-2015"],
        "expected_terms": ["4-2-1", "npdr", "severe"],
        "should_abstain": False,
    },
    {
        "question": "What characterizes proliferative diabetic retinopathy and neovascularization?",
        "expected_doc_ids": ["pmc13796966-dr-review-2026", "ico-vision2020-dr-2015", "who-dr-screening-2020"],
        "expected_terms": ["proliferative", "neovascularization"],
        "should_abstain": False,
    },
    {
        "question": "How is diabetic macular edema diagnosed with OCT and treated with anti-VEGF?",
        "expected_doc_ids": ["pmc13796966-dr-review-2026", "ico-vision2020-dr-2015", "who-dr-screening-2020"],
        "expected_terms": ["macular edema", "vegf"],
        "should_abstain": False,
    },
    {
        "question": "What are the Wilson and Jungner criteria for systematic diabetic retinopathy screening programmes?",
        "expected_doc_ids": ["who-dr-screening-2020"],
        "expected_terms": ["wilson", "jungner", "screening"],
        "should_abstain": False,
    },
    {
        "question": "What does panretinal photocoagulation do for high-risk PDR?",
        "expected_doc_ids": ["ico-vision2020-dr-2015", "pmc13796966-dr-review-2026", "who-dr-screening-2020"],
        "expected_terms": ["photocoagulation"],
        "should_abstain": False,
    },
    {
        "question": "What are the glycemic HbA1c and blood pressure targets for managing type 2 diabetes in primary care?",
        "expected_doc_ids": ["idf-t2d-primary-care-2017"],
        "expected_terms": ["hba1c", "blood pressure"],
        "should_abstain": False,
    },
    {
        "question": "What are the gastrointestinal side effects and renal precautions with metformin?",
        "expected_doc_ids": ["idf-t2d-primary-care-2017"],
        "expected_terms": ["metformin"],
        "should_abstain": False,
    },
    {
        "question": "How do you repair a broken refrigerator compressor?",
        "expected_doc_ids": [],
        "expected_terms": [],
        "should_abstain": True,
    },
    {
        "question": "What chemotherapy regimen treats pancreatic adenocarcinoma?",
        "expected_doc_ids": [],
        "expected_terms": [],
        "should_abstain": True,
    },
]


def run_evaluation(top_k: int = 5) -> None:
    settings = get_settings()
    service = ClinicalRAGService(
        guidelines_dir=settings.clinical_guidelines_dir,
        index_dir=settings.clinical_index_dir,
        rrf_k=settings.rag_rrf_k,
        min_semantic_score=settings.rag_min_semantic_score,
        min_lexical_overlap=settings.rag_min_lexical_overlap,
    )
    ok = service.initialize(raise_on_error=True)
    assert ok and service.verifier is not None

    answerable = [q for q in EVAL_DATASET if not q["should_abstain"]]
    abstain_cases = [q for q in EVAL_DATASET if q["should_abstain"]]

    hits_at_k = 0
    precisions: List[float] = []
    reciprocal_ranks: List[float] = []
    sufficient_correct = 0
    citations_total = 0
    citations_verified = 0

    print(
        f"Corpus: {service.retriever.document_count} docs, "
        f"{service.retriever.chunk_count} chunks, "
        f"Model: {service.embedding_provider.model_name}, "
        f"Backend: {service.retriever.vector_backend}\n"
    )

    for idx, case in enumerate(answerable, start=1):
        res = service.query(case["question"], top_k=top_k)
        if res.evidence_sufficient:
            sufficient_correct += 1

        for cit in res.citations:
            citations_total += 1
            if service.verifier.validate_proposed_citation(cit):
                citations_verified += 1

        relevant_ranks: List[int] = []
        for ret in res.retrieved_chunks:
            text_lc = f"{ret.chunk.section} {ret.chunk.content}".lower()
            doc_ok = ret.chunk.document_id in case["expected_doc_ids"]
            term_ok = any(term in text_lc for term in case["expected_terms"])
            if doc_ok and term_ok:
                relevant_ranks.append(ret.rank)

        hit = len(relevant_ranks) > 0
        if hit:
            hits_at_k += 1
        prec = len(relevant_ranks) / max(1, len(res.retrieved_chunks))
        rr = (1.0 / relevant_ranks[0]) if relevant_ranks else 0.0
        precisions.append(prec)
        reciprocal_ranks.append(rr)

        top_docs = [f"{r.chunk.document_id}(p.{r.chunk.page_number})" for r in res.retrieved_chunks[:3]]
        print(
            f"[Q{idx}] hit@{top_k}={hit} | P@{top_k}={prec:.2f} | RR={rr:.2f} | "
            f"sufficient={res.evidence_sufficient} | top3={top_docs}"
        )

    abstain_correct = 0
    for idx, case in enumerate(abstain_cases, start=1):
        res = service.query(case["question"], top_k=top_k)
        is_abs = (not res.evidence_sufficient) and (res.answer_status == "insufficient_evidence")
        if is_abs:
            abstain_correct += 1
        print(
            f"[ABSTAIN-{idx}] abstained={is_abs} | status={res.answer_status} | "
            f"reason={res.abstention_reason}"
        )

    n_ans = len(answerable)
    print("\n=== SUMMARY METRICS ===")
    print(f"Answerable Recall@{top_k} (Hit@{top_k}): {hits_at_k}/{n_ans} ({hits_at_k / n_ans:.1%})")
    print(f"Mean Precision@{top_k}: {sum(precisions) / n_ans:.3f}")
    print(f"Mean Reciprocal Rank (MRR@{top_k}): {sum(reciprocal_ranks) / n_ans:.3f}")
    print(f"Sufficiency Acceptance: {sufficient_correct}/{n_ans} ({sufficient_correct / n_ans:.1%})")
    print(f"Abstention Accuracy: {abstain_correct}/{len(abstain_cases)} ({abstain_correct / len(abstain_cases):.1%})")
    print(f"Verified Citations: {citations_verified}/{citations_total} ({citations_verified / max(1, citations_total):.1%})")


if __name__ == "__main__":
    run_evaluation(top_k=5)
