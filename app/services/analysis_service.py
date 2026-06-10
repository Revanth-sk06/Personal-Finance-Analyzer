"""
app/services/analysis_service.py — Pipeline submission and status management.

Handles:
- Creating AnalysisRun records
- Submitting pipeline to FastAPI BackgroundTasks
- Status polling
- History retrieval

Actual agent orchestration is delegated to app/agents/orchestrator.py (M3).
"""

import uuid

import structlog
from fastapi import BackgroundTasks
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AnalysisAlreadyRunningError, AnalysisRunNotFoundError
from app.db.models.analysis_run import AnalysisRun
from app.schemas.analysis import (
    AnalysisRunCreatedResponse,
    AnalysisRunRequest,
    AnalysisRunResponse,
)

logger = structlog.get_logger(__name__)


class AnalysisService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def submit_analysis(
        self,
        user_id: uuid.UUID,
        payload: AnalysisRunRequest,
        background_tasks: BackgroundTasks,
    ) -> AnalysisRunCreatedResponse:
        """
        Create an AnalysisRun record and submit the pipeline as a background task.

        Returns immediately with run_id and WebSocket URL.
        Prevents concurrent runs for the same user.
        """
        # Check for in-progress run
        existing = await self.db.execute(
            select(AnalysisRun).where(
                AnalysisRun.user_id == user_id,
                AnalysisRun.status.in_(["PENDING", "RUNNING"]),
            )
        )
        if existing.scalar_one_or_none():
            raise AnalysisAlreadyRunningError()

        # Create the run record
        run = AnalysisRun(
            user_id=user_id,
            status="PENDING",
            parameters={
                "date_range": {
                    "start": payload.date_range.start.isoformat(),
                    "end": payload.date_range.end.isoformat(),
                },
                "options": payload.options.model_dump(),
            },
            current_stage="pending",
        )
        self.db.add(run)
        await self.db.flush()
        await self.db.refresh(run)

        run_id = run.id

        # Submit to background (M3: replace with Celery task)
        background_tasks.add_task(
            self._run_pipeline_background,
            run_id=run_id,
            user_id=user_id,
            payload=payload,
        )

        logger.info(
            "analysis_submitted",
            run_id=str(run_id),
            user_id=str(user_id),
            date_range=run.parameters["date_range"],
        )

        return AnalysisRunCreatedResponse(
            run_id=run_id,
            status="PENDING",
            estimated_duration_seconds=30,
            websocket_url=f"/ws/analysis/{run_id}",
        )

    async def _run_pipeline_background(
        self,
        run_id: uuid.UUID,
        user_id: uuid.UUID,
        payload: AnalysisRunRequest,
    ) -> None:
        """
        Background task: run the full agent pipeline.

        M3 Placeholder: orchestrator.run_pipeline() will be wired here.
        For M2, this updates status to RUNNING then COMPLETED (stub).
        """
        from app.db.session import AsyncSessionLocal

        async with AsyncSessionLocal() as bg_db:
            try:
                # Update to RUNNING
                result = await bg_db.execute(
                    select(AnalysisRun).where(AnalysisRun.id == run_id)
                )
                run = result.scalar_one()
                run.status = "RUNNING"
                run.current_stage = "retrieval"
                await bg_db.commit()

                # ── M3: Wire agent orchestrator here ──────────────────────
                # from app.agents.orchestrator import AgentOrchestrator
                # orchestrator = AgentOrchestrator(bg_db)
                # result = await orchestrator.run_pipeline(run_id, user_id, payload)
                # ─────────────────────────────────────────────────────────

                logger.info(
                    "analysis_pipeline_stub",
                    run_id=str(run_id),
                    message="M3 will wire agent orchestrator here",
                )

                # Stub: mark complete
                run.status = "COMPLETED"
                run.current_stage = "complete"
                await bg_db.commit()

            except Exception as e:
                logger.error("analysis_pipeline_failed", run_id=str(run_id), error=str(e))
                async with AsyncSessionLocal() as err_db:
                    err_result = await err_db.execute(
                        select(AnalysisRun).where(AnalysisRun.id == run_id)
                    )
                    run = err_result.scalar_one_or_none()
                    if run:
                        run.status = "FAILED"
                        run.error_message = str(e)
                        await err_db.commit()

    async def get_run(
        self,
        user_id: uuid.UUID,
        run_id: uuid.UUID,
    ) -> AnalysisRunResponse:
        """Fetch a specific analysis run, asserting user ownership."""
        result = await self.db.execute(
            select(AnalysisRun).where(
                AnalysisRun.id == run_id,
                AnalysisRun.user_id == user_id,
            )
        )
        run = result.scalar_one_or_none()
        if not run:
            raise AnalysisRunNotFoundError(str(run_id))
        return AnalysisRunResponse.model_validate(run)

    async def get_history(
        self,
        user_id: uuid.UUID,
        limit: int = 10,
    ) -> list[AnalysisRunResponse]:
        """Return the last N analysis runs for a user."""
        result = await self.db.execute(
            select(AnalysisRun)
            .where(AnalysisRun.user_id == user_id)
            .order_by(AnalysisRun.started_at.desc())
            .limit(limit)
        )
        runs = result.scalars().all()
        return [AnalysisRunResponse.model_validate(r) for r in runs]
