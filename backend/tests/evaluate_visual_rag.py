"""Deterministic Visual RAG retrieval evaluation on held-out IDRiD test split."""

from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
import time
from typing import Dict, List

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import get_settings  # noqa: E402
from backend.app.services.model_service import ModelService  # noqa: E402
from backend.app.services.visual_embedding_service import VisualEmbeddingService  # noqa: E402
from backend.app.services.visual_index_service import VisualIndexService  # noqa: E402
from backend.app.services.visual_rag_service import VisualRAGService  # noqa: E402


def run_evaluation(top_k: int = 5) -> None:
    settings = get_settings()
    model_svc = ModelService(
        model_dir=settings.model_dir,
        default_variant=settings.default_model_variant,
        device_preference="cpu",
    )
    emb_svc = VisualEmbeddingService(
        model_service=model_svc,
        variant=settings.visual_embedding_variant,
        embedding_layer=settings.visual_embedding_layer,
        use_ben_graham=settings.visual_use_ben_graham,
    )
    idx_svc = VisualIndexService(index_dir=settings.visual_index_dir, embedding_service=emb_svc)
    idx_svc.load_index(check_model_compatibility=True, raise_on_error=True)
    vrag = VisualRAGService(
        embedding_service=emb_svc,
        index_service=idx_svc,
        min_similarity_threshold=settings.visual_min_similarity_threshold,
    )

    loaded = idx_svc.loaded_index
    assert loaded is not None
    indexed_shas = {rec.sha256 for rec in loaded.records}

    meta = json.loads((settings.visual_reference_dir / "metadata.json").read_text(encoding="utf-8"))
    raw_test = [m for m in meta if m["split"] == "test"]
    test_cases = [m for m in raw_test if m["sha256"] not in indexed_shas]
    excluded_dups = len(raw_test) - len(test_cases)

    top1_hits = 0
    recall_hits = 0
    precisions: List[float] = []
    rrs: List[float] = []
    top1_sims: List[float] = []
    all_sims: List[float] = []
    latencies_ms: List[float] = []
    per_grade_total: Counter = Counter()
    per_grade_recall: Counter = Counter()
    per_grade_top1: Counter = Counter()
    cross_grade_pairs: Dict[int, Counter] = defaultdict(Counter)
    dup_returned_count = 0

    for item in test_cases:
        q_grade = int(item["icdr_grade"])
        img_path = settings.visual_reference_dir / item["relative_path"]
        with Image.open(img_path) as im:
            t0 = time.perf_counter()
            res = vrag.search(im, top_k=top_k, query_sha256=item["sha256"])
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        ret_grades = [m.icdr_grade for m in res.matches]
        ret_ids = [m.case_id for m in res.matches]
        if len(ret_ids) != len(set(ret_ids)):
            dup_returned_count += 1

        top1_sims.append(res.matches[0].similarity_score)
        all_sims.extend(m.similarity_score for m in res.matches)

        per_grade_total[q_grade] += 1
        if ret_grades[0] == q_grade:
            top1_hits += 1
            per_grade_top1[q_grade] += 1
        if any(g == q_grade for g in ret_grades):
            recall_hits += 1
            per_grade_recall[q_grade] += 1

        precisions.append(sum(1 for g in ret_grades if g == q_grade) / len(ret_grades))
        rrs.append(next((1.0 / (i + 1) for i, g in enumerate(ret_grades) if g == q_grade), 0.0))
        cross_grade_pairs[q_grade][ret_grades[0]] += 1

    n = len(test_cases)
    faiss_kb = round((settings.visual_index_dir / "visual.index").stat().st_size / 1024.0, 1)
    records_kb = round((settings.visual_index_dir / "records.json").stat().st_size / 1024.0, 1)

    print(
        f"Index Version: {loaded.index_manifest['index_version']} | "
        f"Gallery={loaded.faiss_index.ntotal} | Dim={loaded.faiss_index.d} | "
        f"FAISS={faiss_kb} KB | Metadata={records_kb} KB"
    )
    print(f"Queries Evaluated: {n} unseen test cases (excluded cross-split SHA256 dups: {excluded_dups})")
    print(f"Duplicate references returned across queries: {dup_returned_count}")
    print(f"Top-1 Same-Grade Match: {top1_hits}/{n} ({top1_hits / n:.3f})")
    print(f"Recall@{top_k} (Same-Grade): {recall_hits}/{n} ({recall_hits / n:.3f})")
    print(f"Mean Precision@{top_k}: {np.mean(precisions):.3f}")
    print(f"MRR@{top_k}: {np.mean(rrs):.3f}")
    print(
        f"Top-1 Cosine Similarity: min={np.min(top1_sims):.3f} | p25={np.percentile(top1_sims, 25):.3f} | "
        f"median={np.median(top1_sims):.3f} | mean={np.mean(top1_sims):.3f} | max={np.max(top1_sims):.3f}"
    )
    print(
        f"Query Latency (4288x2848 decode->preprocess->embed->FAISS): "
        f"mean={np.mean(latencies_ms):.1f} ms | median={np.median(latencies_ms):.1f} ms | "
        f"p95={np.percentile(latencies_ms, 95):.1f} ms"
    )
    print("\nPer-Grade Breakdown (IDRiD Test):")
    for g in sorted(per_grade_total.keys()):
        cnt = per_grade_total[g]
        print(
            f"  Grade {g} (n={cnt}): Top-1={per_grade_top1[g]/cnt:.3f}, "
            f"Recall@{top_k}={per_grade_recall[g]/cnt:.3f}, "
            f"Top-1 retrieved grades={dict(sorted(cross_grade_pairs[g].items()))}"
        )


if __name__ == "__main__":
    run_evaluation(top_k=5)
