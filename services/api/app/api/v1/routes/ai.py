"""AI endpoints: insights list and the read-only chat."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, current_user, operator
from app.db.session import get_db
from app.models import AiInsight as AiInsightRow
from app.schemas.monitoring import AiAnswer, AiInsight, ChatRequest
from app.services import ai as ai_service

router = APIRouter(tags=["ai"])


@router.get("/ai/insights", response_model=list[AiInsight])
def list_insights(
    _user: CurrentUser = Depends(current_user), db: Session = Depends(get_db)
) -> list[AiInsight]:
    rows = (
        db.query(AiInsightRow)
        .order_by(AiInsightRow.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        AiInsight(
            id=r.insight_code,
            title=r.title,
            summary=r.summary,
            scope=r.scope,
            window_start=r.window_start,
            window_end=r.window_end,
            evidence=r.evidence_json or [],
            model=r.model,
            created_at=r.created_at,
            expires_at=r.expires_at,
        )
        for r in rows
    ]


@router.post("/ai/chat", response_model=AiAnswer)
def chat(
    payload: ChatRequest,
    _user: CurrentUser = Depends(operator),
    db: Session = Depends(get_db),
) -> AiAnswer:
    """
    Restricted to ADMIN/ENGINEERING (ARCH §7.4). The implementation is the
    deterministic tool layer: no SQL is generated and nothing is written.
    """
    return ai_service.answer(db, payload.question)
