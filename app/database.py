# -*- coding: utf-8 -*-
"""
Zero-PHI PostgreSQL Persistence Layer (via SQLAlchemy) — RetinaRAG Clinical API.

Stores ONLY de-identified clinical screening telemetry (case_ref, predicted ICDR grade,
confidence, systemic risk score, HITL status, citations) when DATABASE_URL is provided.
Patient names, PII, and retinal fundus images are strictly excluded (Zero-PHI compliant).
"""
from datetime import datetime, timezone
import json
import os
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text, create_engine, desc
from sqlalchemy.orm import declarative_base, sessionmaker

Base = declarative_base()


class ScreeningLog(Base):
    __tablename__ = "screening_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    case_ref = Column(String(64), nullable=False, default="DR-ANON")
    eye_side = Column(String(32), nullable=False, default="Right Eye (OD)")
    backbone = Column(String(32), nullable=False)
    rag_mode = Column(String(32), nullable=False, default="dual")
    predicted_grade = Column(Integer, nullable=False)
    grade_name = Column(String(64), nullable=False)
    confidence_pct = Column(Float, nullable=False)
    risk_score = Column(Integer, nullable=False)
    risk_tier = Column(String(64), nullable=False)
    hitl_required = Column(Boolean, nullable=False, default=False)
    citations_json = Column(Text, nullable=False, default="[]")
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "case_ref": self.case_ref,
            "eye_side": self.eye_side,
            "backbone": self.backbone,
            "rag_mode": self.rag_mode,
            "predicted_grade": self.predicted_grade,
            "grade_name": self.grade_name,
            "confidence_pct": round(float(self.confidence_pct), 2),
            "risk_score": self.risk_score,
            "risk_tier": self.risk_tier,
            "hitl_required": bool(self.hitl_required),
            "citations": json.loads(self.citations_json or "[]"),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class DatabaseManager:
    """Manages PostgreSQL (or compatible SQLAlchemy DB) connection with clean fallback."""

    def __init__(self, database_url: Optional[str] = None):
        raw_url = (database_url if database_url is not None else os.environ.get("DATABASE_URL", "")).strip()
        # Normalize legacy Heroku/Neon postgres:// prefix for SQLAlchemy 2.x
        if raw_url.startswith("postgres://"):
            raw_url = "postgresql://" + raw_url[len("postgres://"):]

        self.database_url = raw_url
        self.enabled = False
        self.backend_name = "In-Memory (No DATABASE_URL configured)"
        self.engine = None
        self.SessionLocal = None
        self._memory_fallback: List[Dict[str, Any]] = []

        if self.database_url:
            try:
                connect_args = {"check_same_thread": False} if self.database_url.startswith("sqlite") else {}
                self.engine = create_engine(
                    self.database_url,
                    pool_pre_ping=True,
                    connect_args=connect_args,
                )
                Base.metadata.create_all(bind=self.engine)
                self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
                self.enabled = True
                self.backend_name = (
                    "PostgreSQL" if "postgresql" in self.database_url else "SQLAlchemy SQL"
                )
            except Exception as exc:
                print(f"[WARN] Could not initialize DATABASE_URL ({exc}); using in-memory fallback.")
                self.enabled = False
                self.backend_name = f"In-Memory (Fallback: {type(exc).__name__})"

    def log_screening(
        self,
        case_ref: str,
        eye_side: str,
        backbone: str,
        rag_mode: str,
        predicted_grade: int,
        grade_name: str,
        confidence_pct: float,
        risk_score: int,
        risk_tier: str,
        hitl_required: bool,
        citations: List[str],
    ) -> Dict[str, Any]:
        safe_ref = (case_ref or "DR-ANON")[:64]
        if self.enabled and self.SessionLocal is not None:
            with self.SessionLocal() as db:
                row = ScreeningLog(
                    case_ref=safe_ref,
                    eye_side=eye_side or "Right Eye (OD)",
                    backbone=backbone,
                    rag_mode=rag_mode,
                    predicted_grade=predicted_grade,
                    grade_name=grade_name,
                    confidence_pct=confidence_pct,
                    risk_score=risk_score,
                    risk_tier=risk_tier,
                    hitl_required=hitl_required,
                    citations_json=json.dumps(citations),
                )
                db.add(row)
                db.commit()
                db.refresh(row)
                return row.to_dict()

        entry = {
            "id": len(self._memory_fallback) + 1,
            "case_ref": safe_ref,
            "eye_side": eye_side or "Right Eye (OD)",
            "backbone": backbone,
            "rag_mode": rag_mode,
            "predicted_grade": predicted_grade,
            "grade_name": grade_name,
            "confidence_pct": round(float(confidence_pct), 2),
            "risk_score": risk_score,
            "risk_tier": risk_tier,
            "hitl_required": bool(hitl_required),
            "citations": list(citations),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        self._memory_fallback.insert(0, entry)
        return entry

    def get_recent_logs(self, limit: int = 25) -> Dict[str, Any]:
        if self.enabled and self.SessionLocal is not None:
            with self.SessionLocal() as db:
                rows = (
                    db.query(ScreeningLog)
                    .order_by(desc(ScreeningLog.id))
                    .limit(max(1, min(100, limit)))
                    .all()
                )
                all_grades = [r[0] for r in db.query(ScreeningLog.predicted_grade).all()]
                records = [r.to_dict() for r in rows]
        else:
            records = self._memory_fallback[:limit]
            all_grades = [r["predicted_grade"] for r in self._memory_fallback]

        stats = {
            "scans": len(all_grades),
            "nodr": sum(1 for g in all_grades if g <= 1),
            "referable": sum(1 for g in all_grades if g >= 2),
            "vtdr": sum(1 for g in all_grades if g >= 3),
        }
        return {"backend": self.backend_name, "persistent": self.enabled, "stats": stats, "records": records}

    def clear_logs(self) -> int:
        if self.enabled and self.SessionLocal is not None:
            with self.SessionLocal() as db:
                deleted = db.query(ScreeningLog).delete()
                db.commit()
                return int(deleted)
        count = len(self._memory_fallback)
        self._memory_fallback.clear()
        return count
