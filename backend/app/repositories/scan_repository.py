"""Repository for RetinalScan, AIAnalysis, AnalysisArtifact, and AnalysisEvent persistence."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from backend.app.models.ai_analysis import AIAnalysis
from backend.app.models.analysis_artifact import AnalysisArtifact
from backend.app.models.analysis_event import AnalysisEvent
from backend.app.models.retinal_scan import RetinalScan


class ScanRepository:
    """Relational persistence queries for scans, AI analyses, artifacts, and pipeline events."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_scan_by_id(self, scan_id: uuid.UUID) -> Optional[RetinalScan]:
        stmt = (
            select(RetinalScan)
            .options(
                joinedload(RetinalScan.patient),
                joinedload(RetinalScan.clinic),
                joinedload(RetinalScan.analyses).joinedload(AIAnalysis.artifacts),
                joinedload(RetinalScan.events),
            )
            .where(RetinalScan.id == scan_id)
        )
        return self.session.execute(stmt).unique().scalar_one_or_none()

    def get_scan_by_idempotency(
        self,
        *,
        patient_id: uuid.UUID,
        idempotency_key: str,
    ) -> Optional[RetinalScan]:
        stmt = (
            select(RetinalScan)
            .options(
                joinedload(RetinalScan.patient),
                joinedload(RetinalScan.clinic),
                joinedload(RetinalScan.analyses).joinedload(AIAnalysis.artifacts),
            )
            .where(
                RetinalScan.patient_id == patient_id,
                RetinalScan.idempotency_key == idempotency_key,
            )
        )
        return self.session.execute(stmt).unique().scalar_one_or_none()

    def get_analysis_by_identifier(self, identifier: str) -> Optional[AIAnalysis]:
        """Lookup persisted AIAnalysis by UUID, analysis_ref, or request_id."""
        base = select(AIAnalysis).options(
            joinedload(AIAnalysis.scan).joinedload(RetinalScan.patient),
            joinedload(AIAnalysis.scan).joinedload(RetinalScan.clinic),
            joinedload(AIAnalysis.scan).joinedload(RetinalScan.events),
            joinedload(AIAnalysis.artifacts),
        )
        try:
            parsed_uuid = uuid.UUID(identifier)
            stmt = base.where(AIAnalysis.id == parsed_uuid)
        except ValueError:
            stmt = base.where(
                (AIAnalysis.analysis_ref == identifier) | (AIAnalysis.request_id == identifier)
            )
        return self.session.execute(stmt).unique().scalar_one_or_none()

    def get_artifact_by_id(self, artifact_id: uuid.UUID) -> Optional[AnalysisArtifact]:
        stmt = (
            select(AnalysisArtifact)
            .options(
                joinedload(AnalysisArtifact.analysis)
                .joinedload(AIAnalysis.scan)
                .joinedload(RetinalScan.patient)
            )
            .where(AnalysisArtifact.id == artifact_id)
        )
        return self.session.execute(stmt).unique().scalar_one_or_none()

    def list_scans_for_patient(
        self,
        patient_id: uuid.UUID,
        *,
        clinic_id: Optional[uuid.UUID] = None,
        status_filter: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Tuple[List[RetinalScan], int]:
        filters = [RetinalScan.patient_id == patient_id]
        if clinic_id is not None:
            filters.append(RetinalScan.clinic_id == clinic_id)
        if status_filter:
            filters.append(RetinalScan.processing_status == status_filter)
        if date_from is not None:
            filters.append(RetinalScan.uploaded_at >= date_from)
        if date_to is not None:
            filters.append(RetinalScan.uploaded_at <= date_to)

        count_stmt = select(func.count(RetinalScan.id)).where(*filters)
        total = int(self.session.execute(count_stmt).scalar_one() or 0)

        rows_stmt = (
            select(RetinalScan)
            .options(
                joinedload(RetinalScan.patient),
                joinedload(RetinalScan.clinic),
                joinedload(RetinalScan.analyses),
            )
            .where(*filters)
            .order_by(RetinalScan.uploaded_at.desc(), RetinalScan.id.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = list(self.session.execute(rows_stmt).unique().scalars().all())
        return rows, total

    def list_events_for_patient(
        self,
        patient_id: uuid.UUID,
        *,
        clinic_id: Optional[uuid.UUID] = None,
        limit: int = 50,
    ) -> List[Tuple[AnalysisEvent, RetinalScan]]:
        stmt = (
            select(AnalysisEvent, RetinalScan)
            .join(RetinalScan, RetinalScan.id == AnalysisEvent.retinal_scan_id)
            .where(RetinalScan.patient_id == patient_id)
        )
        if clinic_id is not None:
            stmt = stmt.where(RetinalScan.clinic_id == clinic_id)
        stmt = stmt.order_by(AnalysisEvent.occurred_at.desc(), AnalysisEvent.id.desc()).limit(limit)
        return list(self.session.execute(stmt).all())

    def create_scan(self, **kwargs: Any) -> RetinalScan:
        scan = RetinalScan(**kwargs)
        self.session.add(scan)
        self.session.flush()
        return scan

    def create_analysis(self, **kwargs: Any) -> AIAnalysis:
        analysis = AIAnalysis(**kwargs)
        self.session.add(analysis)
        self.session.flush()
        return analysis

    def create_artifact(self, **kwargs: Any) -> AnalysisArtifact:
        artifact = AnalysisArtifact(**kwargs)
        self.session.add(artifact)
        self.session.flush()
        return artifact

    def create_event(self, **kwargs: Any) -> AnalysisEvent:
        event = AnalysisEvent(**kwargs)
        self.session.add(event)
        self.session.flush()
        return event
