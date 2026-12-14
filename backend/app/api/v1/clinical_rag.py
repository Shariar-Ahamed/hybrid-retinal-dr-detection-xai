"""FastAPI route for Clinical RAG evidence-grounded question answering."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

from backend.app.core.config import Settings, get_settings
from backend.app.schemas.clinical_rag import (
    ClinicalRagErrorDetail,
    ClinicalRagQueryRequest,
    ClinicalRagQueryResponse,
    RetrievalMetadata,
    RetrievedChunkItem,
    VerifiedCitationItem,
)
from backend.app.services.clinical_rag_service import (
    ClinicalRAGNotReadyError,
    ClinicalRAGService,
    GeminiLLMProvider,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["clinical-rag"])


def _error_response(status_code: int, code: str, message: str) -> JSONResponse:
    detail = ClinicalRagErrorDetail(code=code, message=message)
    return JSONResponse(status_code=status_code, content={"detail": detail.model_dump()})


def _resolve_clinical_rag_service(request: Request) -> ClinicalRAGService:
    existing = getattr(request.app.state, "clinical_rag_service", None)
    if existing is not None:
        return existing

    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
    llm_provider = (
        GeminiLLMProvider(settings.gemini_api_key.get_secret_value())
        if settings.gemini_api_key is not None and settings.gemini_api_key.get_secret_value().strip()
        else None
    )
    service = ClinicalRAGService(
        guidelines_dir=settings.clinical_guidelines_dir,
        index_dir=settings.clinical_index_dir,
        llm_provider=llm_provider,
        rrf_k=settings.rag_rrf_k,
        min_semantic_score=settings.rag_min_semantic_score,
        min_lexical_overlap=settings.rag_min_lexical_overlap,
        llm_timeout_seconds=settings.rag_llm_timeout_seconds,
    )
    service.initialize(raise_on_error=False)
    request.app.state.clinical_rag_service = service
    return service


@router.post(
    "/clinical-rag/query",
    response_model=ClinicalRagQueryResponse,
    summary="Query clinical diabetic retinopathy guidelines with verified citations",
    responses={
        400: {"model": ClinicalRagErrorDetail, "description": "Invalid clinical query"},
        503: {"model": ClinicalRagErrorDetail, "description": "Clinical RAG index unavailable"},
        500: {"model": ClinicalRagErrorDetail, "description": "Unexpected retrieval error"},
    },
)
def query_clinical_rag(
    request: Request,
    payload: ClinicalRagQueryRequest,
):
    """Retrieve hybrid dense+BM25 clinical guideline evidence and return citation-verified output."""
    service = _resolve_clinical_rag_service(request)

    try:
        if not service.is_ready:
            # Attempt lazy initialization once if index wasn't built at startup
            service.initialize(raise_on_error=True)

        result = service.query(
            question=payload.question,
            top_k=payload.top_k,
            include_sources=payload.include_sources,
        )
        return ClinicalRagQueryResponse(
            query_id=result.query_id,
            question=result.question,
            answer=result.answer,
            answer_status=result.answer_status,
            evidence_sufficient=result.evidence_sufficient,
            abstention_reason=result.abstention_reason,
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
                for r in result.retrieved_chunks
            ],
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
                for c in result.citations
            ],
            retrieval_metadata=RetrievalMetadata(
                embedding_model=result.embedding_model,
                vector_backend=result.vector_backend,
                generation_mode=result.generation_mode,
                total_indexed_chunks=result.total_indexed_chunks,
                total_indexed_documents=result.total_indexed_documents,
                conflict_detected=result.conflict_detected,
            ),
            limitations=result.limitations,
            processing_duration_ms=result.processing_duration_ms,
        )
    except ValueError as exc:
        return _error_response(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="invalid_query",
            message=str(exc),
        )
    except ClinicalRAGNotReadyError:
        logger.error("Clinical RAG index unavailable.")
        return _error_response(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="clinical_rag_unavailable",
            message="Clinical guideline retrieval index is currently unavailable.",
        )
    except Exception:
        logger.exception("Unhandled error in /api/v1/clinical-rag/query.")
        return _error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="clinical_rag_error",
            message="An internal error occurred while querying clinical evidence.",
        )
