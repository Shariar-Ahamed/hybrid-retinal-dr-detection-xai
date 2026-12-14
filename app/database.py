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


