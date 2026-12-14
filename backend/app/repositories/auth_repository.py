"""Refresh-token and security audit log repository."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional
import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.app.core.security import sanitize_audit_metadata
from backend.app.models.audit_log import AuditLog
from backend.app.models.refresh_token import RefreshToken


class AuthRepository:
    """Persistence operations for hashed refresh tokens and audit logs."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def create_refresh_token(
        self,
        *,
        user_id: uuid.UUID,
        family_id: uuid.UUID,
        token_hash: str,
        expires_at: datetime,
        remember_me: bool = False,
    ) -> RefreshToken:
        record = RefreshToken(
            user_id=user_id,
            family_id=family_id,
            token_hash=token_hash,
            expires_at=expires_at,
            remember_me=remember_me,
        )
        self.session.add(record)
        self.session.flush()
        return record

    def get_refresh_token_by_hash(self, token_hash: str) -> Optional[RefreshToken]:
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        return self.session.execute(stmt).scalar_one_or_none()

    def revoke_token(
        self,
        token_record: RefreshToken,
        *,
        revoked_at: datetime,
        reason: str,
        replaced_by_id: Optional[uuid.UUID] = None,
    ) -> None:
        token_record.revoked_at = revoked_at
        token_record.revocation_reason = reason
        token_record.last_used_at = revoked_at
        if replaced_by_id is not None:
            token_record.replaced_by_id = replaced_by_id
        self.session.add(token_record)

    def revoke_family(
        self,
        *,
        family_id: uuid.UUID,
        revoked_at: datetime,
        reason: str,
    ) -> int:
        stmt = (
            update(RefreshToken)
            .where(
                RefreshToken.family_id == family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at, revocation_reason=reason)
        )
        result = self.session.execute(stmt)
        return int(result.rowcount or 0)

    def revoke_all_user_tokens(
        self,
        *,
        user_id: uuid.UUID,
        revoked_at: datetime,
        reason: str,
    ) -> int:
        stmt = (
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at, revocation_reason=reason)
        )
        result = self.session.execute(stmt)
        return int(result.rowcount or 0)

    def record_audit_log(
        self,
        *,
        user_id: Optional[uuid.UUID],
        event_type: str,
        resource_type: str,
        resource_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AuditLog:
        entry = AuditLog(
            user_id=user_id,
            event_type=event_type,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata_json=sanitize_audit_metadata(metadata),
        )
        self.session.add(entry)
        self.session.flush()
        return entry
