"""
app/api/routes/analysis.py — Agent pipeline trigger + results endpoints.

POST /analysis/run         — Submit analysis (returns 202)
GET  /analysis/{run_id}    — Poll status + results
GET  /analysis/history     — Past runs list
WS   /ws/analysis/{run_id} — Real-time progress (registered in main.py)
"""

import uuid

from fastapi import APIRouter, BackgroundTasks, status

from app.api.dependencies import CurrentUser, DBSession
from app.schemas.analysis import (
    AnalysisRunCreatedResponse,
    AnalysisRunRequest,
    AnalysisRunResponse,
)
from app.services.analysis_service import AnalysisService

router = APIRouter(prefix="/analysis", tags=["Analysis"])


def _get_service(db: DBSession) -> AnalysisService:
    return AnalysisService(db)


@router.post(
    "/run",
    response_model=AnalysisRunCreatedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Submit a new financial analysis pipeline run",
)
async def run_analysis(
    payload: AnalysisRunRequest,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser,
    db: DBSession,
) -> AnalysisRunCreatedResponse:
    """
    Trigger the full 3-agent pipeline asynchronously:
    1. Transaction Retrieval Agent
    2. Expense Categorization Agent
    3. Budget Advisor Agent

    Returns immediately with a run_id and WebSocket URL for progress tracking.
    Pipeline runs in FastAPI BackgroundTasks (extensible to Celery in future).
    """
    service = _get_service(db)
    return await service.submit_analysis(
        user_id=current_user.id,
        payload=payload,
        background_tasks=background_tasks,
    )


@router.get(
    "/history",
    response_model=list[AnalysisRunResponse],
    summary="Get analysis run history for the current user",
)
async def get_analysis_history(
    current_user: CurrentUser,
    db: DBSession,
    limit: int = 10,
) -> list[AnalysisRunResponse]:
    """Return the last N analysis runs, ordered by most recent first."""
    service = _get_service(db)
    return await service.get_history(user_id=current_user.id, limit=limit)


@router.get(
    "/{run_id}",
    response_model=AnalysisRunResponse,
    summary="Get status and results of a specific analysis run",
)
async def get_analysis_run(
    run_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
) -> AnalysisRunResponse:
    """
    Poll this endpoint to get the current status and results of an analysis run.
    For real-time updates, connect to the WebSocket endpoint instead.
    """
    service = _get_service(db)
    return await service.get_run(user_id=current_user.id, run_id=run_id)
