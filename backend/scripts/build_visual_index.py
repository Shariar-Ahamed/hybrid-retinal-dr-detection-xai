"""Standalone script to build the persisted FAISS Visual RAG index from IDRiD."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import get_settings  # noqa: E402
from backend.app.services.image_validation_service import ImageValidationService  # noqa: E402
from backend.app.services.model_service import ModelService  # noqa: E402
from backend.app.services.visual_embedding_service import VisualEmbeddingService  # noqa: E402
from backend.app.services.visual_index_service import VisualIndexService  # noqa: E402


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="Build PredictRX Visual RAG FAISS index.")
    parser.add_argument("--source-dir", type=Path, default=settings.visual_reference_dir)
    parser.add_argument("--index-dir", type=Path, default=settings.visual_index_dir)
    parser.add_argument("--split", type=str, default="train")
    parser.add_argument("--incremental", action="store_true")
    parser.add_argument("--batch-size", type=int, default=16)
    args = parser.parse_args()

    model_service = ModelService(
        model_dir=settings.model_dir,
        default_variant=settings.default_model_variant,
        device_preference=settings.device,
    )
    embedding_service = VisualEmbeddingService(
        model_service=model_service,
        variant=settings.visual_embedding_variant,
        embedding_layer=settings.visual_embedding_layer,
        use_ben_graham=settings.visual_use_ben_graham,
    )
    index_service = VisualIndexService(
        index_dir=args.index_dir,
        embedding_service=embedding_service,
        validation_service=ImageValidationService(),
    )

    report = index_service.build_index(
        source_dir=args.source_dir,
        split_filter=args.split if args.split != "all" else None,
        incremental=args.incremental,
        validate_images=True,
        batch_size=args.batch_size,
    )
    print(
        f"BUILT_INDEX version={report.index_version} total={report.total_indexed} "
        f"added={report.newly_added} dup_skipped={report.duplicates_skipped} "
        f"invalid_skipped={report.invalid_skipped} dim={report.dimension} "
        f"sec={report.build_duration_seconds} fp={report.model_fingerprint}"
    )


if __name__ == "__main__":
    main()
