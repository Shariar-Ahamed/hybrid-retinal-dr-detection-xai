"""Unified orchestration service coordinating validation, prediction, Grad-CAM, Visual RAG, and Clinical RAG."""

from __future__ import annotations

import logging
import math
import time
from typing import List, Optional
import uuid

from PIL import Image

from backend.app.api.v1.predict import (
    LOW_CONFIDENCE_THRESHOLD,
    _build_probabilities_list,
    _to_validation_summary,
)
from backend.app.schemas.analysis import (
    AnalysisMetadata,
    ClinicalEvidenceModuleOutput,
    ExplainabilityModuleOutput,
    PredictionModuleOutput,
    UnifiedAnalysisPayload,
    UnifiedAnalysisResponse,
    VisualRetrievalModuleOutput,
)
from backend.app.schemas.clinical_rag import (
    RetrievalMetadata,
    RetrievedChunkItem,
    VerifiedCitationItem,
)
from backend.app.schemas.predict import (
    GradCAMPayload,
    ImageDimensions,
    ModelMetadataPayload,
)
from backend.app.schemas.visual_rag import VisualReferenceMatchItem
from backend.app.services.clinical_rag_service import (
    ClinicalRAGNotReadyError,
    ClinicalRAGService,
)
from backend.app.services.gradcam_service import GradCAMError, GradCAMService
from backend.app.services.image_validation_service import ImageValidationResult
from backend.app.services.model_service import (
    ModelLoadError,
    ModelNotReadyError,
    ModelService,
)
from backend.app.services.visual_index_service import (
    IncompatibleVisualIndexError,
    VisualIndexError,
    VisualIndexNotReadyError,
)
from backend.app.services.visual_rag_service import VisualRAGService

logger = logging.getLogger(__name__)


class AnalysisOrchestrator:
    """
    Coordinates end-to-end retinal fundus analysis across:
      1. Shared image validation & preprocessing
      2. HybridDRPredictor 5-stage ICDR inference
      3. Grad-CAM spatial explainability (with graceful fallback preserving predictions)
      4. Visual RAG similar reference-case search (reusing compatible preprocessed tensor)
      5. Optional Clinical RAG guideline evidence retrieval with verified citations
    """

    BASE_LIMITATIONS = [
        "AI-generated ICDR predictions require qualified clinician and ophthalmologist review.",
        "Visual similarity does not establish diagnostic equivalence or clinical progression.",
        "Clinical RAG returns evidence summaries only and does not replace individualized care.",
    ]

    def __init__(
        self,
        model_service: ModelService,
        gradcam_service: GradCAMService,
        visual_rag_service: VisualRAGService,
        clinical_rag_service: ClinicalRAGService,
    ) -> None:
        self.model_service = model_service
        self.gradcam_service = gradcam_service
        self.visual_rag_service = visual_rag_service
        self.clinical_rag_service = clinical_rag_service

    def run_analysis(
        self,
        pil_image: Image.Image,
        validation_result: ImageValidationResult,
        validation_duration_ms: float,
        query_sha256: str,
        model_variant: Optional[str] = None,
        use_ben_graham: bool = True,
        include_gradcam: bool = True,
        overlay_opacity: float = 0.45,
        target_class: Optional[int] = None,
        top_k: int = 5,
        icdr_grade_filter: Optional[int] = None,
        clinical_question: Optional[str] = None,
    ) -> UnifiedAnalysisResponse:
        """
        Execute the unified analysis workflow on an already-validated RGB image.

        Model checkpoint readiness / integrity failures raise `ModelNotReadyError`
        or `ModelLoadError` directly so the caller never receives a fake prediction.
        Optional component failures (Grad-CAM, Visual RAG, Clinical RAG) degrade
        gracefully to module `status="failed"` and overall `status="partial"`.
        """
        orchestration_start = time.perf_counter()
        request_id = f"req_{uuid.uuid4().hex[:12]}"
        analysis_id = f"anl_{uuid.uuid4().hex[:12]}"

        resolved_variant = model_variant or self.model_service.default_variant
        self.model_service._validate_variant(resolved_variant)

        width, height = pil_image.size
        validation_summary = _to_validation_summary(validation_result)

        # Preprocess once for prediction/Grad-CAM (and reuse in Visual RAG if config matches)
        input_tensor = self.model_service.preprocess_for_inference(
            pil_image,
            use_ben_graham=use_ben_graham,
        )

        # Ensure checkpoint-verified model loads cleanly before any prediction or explainability.
        model = self.model_service.get_or_load_model(variant=resolved_variant, auto_load=True)
        model_lock = self.model_service.get_model_lock(variant=resolved_variant)

        # 1 & 2. Core Prediction + Grad-CAM Explainability
        gradcam_output: ExplainabilityModuleOutput
        pred_start = time.perf_counter()

        if include_gradcam:
            cam_start = time.perf_counter()
            try:
                cam_result = self.gradcam_service.generate(
                    model=model,
                    input_tensor=input_tensor,
                    original_image=pil_image,
                    overlay_opacity=overlay_opacity,
                    target_class=target_class,
                    model_lock=model_lock,
                )
                cam_duration = round((time.perf_counter() - cam_start) * 1000.0, 2)
                predicted_grade = cam_result.predicted_grade
                predicted_label = cam_result.predicted_label
                confidence_pct = cam_result.confidence
                probabilities = _build_probabilities_list(cam_result.probabilities)
                gradcam_output = ExplainabilityModuleOutput(
                    status="completed",
                    gradcam=GradCAMPayload(
                        target_class=cam_result.target_class,
                        target_class_label=cam_result.target_class_label,
                        target_layer=cam_result.target_layer,
                        activation_shape=cam_result.activation_shape,
                        heatmap_dimensions=ImageDimensions(
                            width=cam_result.original_width,
                            height=cam_result.original_height,
                        ),
                        overlay_opacity=cam_result.overlay_opacity,
                        heatmap_data_url=cam_result.heatmap_data_url,
                        overlay_data_url=cam_result.overlay_data_url,
                    ),
                    duration_ms=cam_duration,
                )
            except GradCAMError as exc:
                cam_duration = round((time.perf_counter() - cam_start) * 1000.0, 2)
                logger.error("Grad-CAM failed in unified analysis (%s): %s", request_id, exc)
                gradcam_output = ExplainabilityModuleOutput(
                    status="failed",
                    error="Explainability heatmap generation failed; prediction was computed without Grad-CAM.",
                    gradcam=None,
                    duration_ms=cam_duration,
                )
                # Preserve clinical prediction even when Grad-CAM fails
                pred_res = self.model_service.predict(
                    image=pil_image,
                    variant=resolved_variant,
                    use_ben_graham=use_ben_graham,
                    auto_load=True,
                )
                predicted_grade = pred_res.grade
                predicted_label = pred_res.grade_name
                confidence_pct = pred_res.confidence
                probabilities = _build_probabilities_list(pred_res.probabilities)
        else:
            pred_res = self.model_service.predict(
                image=pil_image,
                variant=resolved_variant,
                use_ben_graham=use_ben_graham,
                auto_load=True,
            )
            predicted_grade = pred_res.grade
            predicted_label = pred_res.grade_name
            confidence_pct = pred_res.confidence
            probabilities = _build_probabilities_list(pred_res.probabilities)
            gradcam_output = ExplainabilityModuleOutput(
                status="skipped",
                reason="Grad-CAM disabled for this request.",
                gradcam=None,
                duration_ms=0.0,
            )

        pred_duration = round((time.perf_counter() - pred_start) * 1000.0, 2)
        if not math.isfinite(confidence_pct):
            raise ValueError("Model inference produced non-finite confidence output.")

        confidence_pct = max(0.0, min(100.0, float(confidence_pct)))
        confidence = max(0.0, min(1.0, confidence_pct / 100.0))

        pred_warnings: List[str] = []
        if confidence < LOW_CONFIDENCE_THRESHOLD:
            pred_warnings.append(
                f"Low model confidence ({confidence_pct:.1f}% < 70%). "
                "Human-in-the-loop specialist review is strongly recommended."
            )
        if predicted_grade >= 3:
            pred_warnings.append(
                f"Referable vision-threatening severity detected ({predicted_label}). "
                "Prioritize ophthalmology evaluation."
            )

        prediction_output = PredictionModuleOutput(
            status="completed",
            analysis_id=analysis_id,
            predicted_grade=predicted_grade,
            predicted_label=predicted_label,
            confidence=round(confidence, 6),
            confidence_percentage=round(confidence_pct, 2),
            probabilities=probabilities,
            model=ModelMetadataPayload(
                variant=resolved_variant,
                device=str(self.model_service.device),
                use_ben_graham=use_ben_graham,
            ),
            warnings=pred_warnings,
            duration_ms=pred_duration,
        )

        # 3. Visual RAG Retrieval (reuse preprocessed tensor when model & preprocessing match)
        can_reuse_tensor = (
            resolved_variant == self.visual_rag_service.embedding_service.variant
            and use_ben_graham == self.visual_rag_service.embedding_service.use_ben_graham
        )
        vrag_start = time.perf_counter()
        try:
            vsearch = self.visual_rag_service.search(
                image=pil_image,
                top_k=top_k,
                icdr_grade_filter=icdr_grade_filter,
                query_sha256=query_sha256,
                precomputed_tensor=input_tensor if can_reuse_tensor else None,
            )
            vrag_duration = round((time.perf_counter() - vrag_start) * 1000.0, 2)
            visual_output = VisualRetrievalModuleOutput(
                status="completed",
                query_id=vsearch.query_id,
                query_embedding_model=vsearch.query_embedding_model,
                query_embedding_version=vsearch.query_embedding_version,
                embedding_dimension=vsearch.embedding_dimension,
                model_fingerprint=vsearch.model_fingerprint,
                distance_metric=vsearch.distance_metric,
                index_version=vsearch.index_version,
                total_reference_cases_searched=vsearch.total_reference_cases_searched,
                requested_top_k=vsearch.requested_top_k,
                returned_count=vsearch.returned_count,
                no_relevant_match=vsearch.no_relevant_match,
                similar_cases=[
                    VisualReferenceMatchItem(
                        retrieval_rank=m.retrieval_rank,
                        case_id=m.case_id,
                        dataset_name=m.dataset_name,
                        similarity_score=m.similarity_score,
                        distance=m.distance,
                        icdr_grade=m.icdr_grade,
                        icdr_label=m.icdr_label,
                        image_reference=m.image_reference,
                        metadata=m.metadata,
                    )
                    for m in vsearch.matches
                ],
                warnings=vsearch.warnings,
                clinical_restrictions=vsearch.clinical_restrictions,
                duration_ms=vrag_duration,
            )
        except (ModelNotReadyError, ModelLoadError):
            vrag_duration = round((time.perf_counter() - vrag_start) * 1000.0, 2)
            logger.error("Visual RAG embedding model unavailable (%s).", request_id)
            visual_output = VisualRetrievalModuleOutput(
                status="failed",
                error="Visual embedding model checkpoint is unavailable or invalid.",
                duration_ms=vrag_duration,
            )
        except IncompatibleVisualIndexError as exc:
            vrag_duration = round((time.perf_counter() - vrag_start) * 1000.0, 2)
            logger.error("Visual RAG index incompatible (%s): %s", request_id, exc)
            visual_output = VisualRetrievalModuleOutput(
                status="failed",
                error="Visual reference index is incompatible with active embedding configuration.",
                duration_ms=vrag_duration,
            )
        except (VisualIndexNotReadyError, VisualIndexError) as exc:
            vrag_duration = round((time.perf_counter() - vrag_start) * 1000.0, 2)
            logger.warning("Visual RAG index unavailable (%s): %s", request_id, exc)
            visual_output = VisualRetrievalModuleOutput(
                status="failed",
                error="Visual retinal reference index is currently unavailable.",
                duration_ms=vrag_duration,
            )
        except Exception:
            vrag_duration = round((time.perf_counter() - vrag_start) * 1000.0, 2)
            logger.exception("Unexpected Visual RAG error (%s).", request_id)
            visual_output = VisualRetrievalModuleOutput(
                status="failed",
                error="Visual reference retrieval encountered an internal error.",
                duration_ms=vrag_duration,
            )

        # 4. Optional Clinical RAG Retrieval (only when user supplies clinical_question)
        if clinical_question is None:
            clinical_output = ClinicalEvidenceModuleOutput(
                status="skipped",
                reason="No clinical question supplied.",
                duration_ms=0.0,
            )
        else:
            crag_start = time.perf_counter()
            try:
                if not self.clinical_rag_service.is_ready:
                    self.clinical_rag_service.initialize(raise_on_error=True)

                crag_res = self.clinical_rag_service.query(
                    question=clinical_question,
                    top_k=min(top_k, 15),
                    include_sources=True,
                )
                crag_duration = round((time.perf_counter() - crag_start) * 1000.0, 2)
                clinical_output = ClinicalEvidenceModuleOutput(
                    status="completed",
                    query_id=crag_res.query_id,
                    question=crag_res.question,
                    answer_status=crag_res.answer_status,
                    evidence_sufficient=crag_res.evidence_sufficient,
                    abstention_reason=crag_res.abstention_reason,
                    answer=crag_res.answer,
                    citations=[
                        VerifiedCitationItem(
                            citation_id=c.citation_id,
                            chunk_id=c.chunk_id,
                            document_id=c.document_id,
                            document_title=c.document_title,
                            organization=c.organization,
                            publication_year=c.publication_year,
                            page_number=c.page_number,
                            section=c.section,
                            source_url=c.source_url,
                            supporting_excerpt=c.supporting_excerpt,
                        )
                        for c in crag_res.citations
                    ],
                    retrieved_chunks=[
                        RetrievedChunkItem(
                            chunk_id=r.chunk.chunk_id,
                            document_id=r.chunk.document_id,
                            document_title=r.chunk.document_title,
                            page_number=r.chunk.page_number,
                            section=r.chunk.section,
                            content=r.chunk.content,
                            rank=r.rank,
                            rrf_score=r.rrf_score,
                            semantic_score=r.semantic_score,
                            bm25_score=r.bm25_score,
                            semantic_rank=r.semantic_rank,
                            bm25_rank=r.bm25_rank,
                        )
                        for r in crag_res.retrieved_chunks
                    ],
                    retrieval_metadata=RetrievalMetadata(
                        embedding_model=crag_res.embedding_model,
                        vector_backend=crag_res.vector_backend,
                        generation_mode=crag_res.generation_mode,
                        total_indexed_chunks=crag_res.total_indexed_chunks,
                        total_indexed_documents=crag_res.total_indexed_documents,
                        conflict_detected=crag_res.conflict_detected,
                    ),
                    limitations=crag_res.limitations,
                    duration_ms=crag_duration,
                )
            except ClinicalRAGNotReadyError as exc:
                crag_duration = round((time.perf_counter() - crag_start) * 1000.0, 2)
                logger.warning("Clinical RAG unavailable (%s): %s", request_id, exc)
                clinical_output = ClinicalEvidenceModuleOutput(
                    status="failed",
                    question=clinical_question,
                    error="Clinical guideline retrieval index is currently unavailable.",
                    duration_ms=crag_duration,
                )
            except Exception:
                crag_duration = round((time.perf_counter() - crag_start) * 1000.0, 2)
                logger.exception("Unexpected Clinical RAG error (%s).", request_id)
                clinical_output = ClinicalEvidenceModuleOutput(
                    status="failed",
                    question=clinical_question,
                    error="Clinical evidence retrieval encountered an internal error.",
                    duration_ms=crag_duration,
                )

        # 5. Aggregate overall status & limitations transparently
        failed_modules = []
        if gradcam_output.status == "failed":
            failed_modules.append("explainability")
        if visual_output.status == "failed":
            failed_modules.append("visual_retrieval")
        if clinical_output.status == "failed":
            failed_modules.append("clinical_evidence")

        overall_status = "partial" if failed_modules else "completed"
        limitations = list(self.BASE_LIMITATIONS)
        if failed_modules:
            limitations.append(
                "Partial completion: the following optional modules failed during execution: "
                + ", ".join(failed_modules)
                + "."
            )

        total_duration = round((time.perf_counter() - orchestration_start) * 1000.0, 2)
        return UnifiedAnalysisResponse(
            request_id=request_id,
            status=overall_status,
            validation=validation_summary,
            image_dimensions=ImageDimensions(width=width, height=height),
            analysis=UnifiedAnalysisPayload(
                prediction=prediction_output,
                explainability=gradcam_output,
                visual_retrieval=visual_output,
                clinical_evidence=clinical_output,
            ),
            metadata=AnalysisMetadata(
                validation_duration_ms=round(validation_duration_ms, 2),
                shared_preprocessing_reused=can_reuse_tensor,
                model_variant_requested=resolved_variant,
                use_ben_graham=use_ben_graham,
                top_k_requested=top_k,
                icdr_grade_filter=icdr_grade_filter,
            ),
            limitations=limitations,
            processing_duration_ms=total_duration,
        )
