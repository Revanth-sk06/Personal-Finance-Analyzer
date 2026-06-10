"""
app/agents/orchestrator.py — Main pipeline coordinator.

M3 Placeholder: Orchestrates the pipeline. Currently handles only Transaction Retrieval.
"""

import uuid

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.analysis import AnalysisRunRequest

logger = structlog.get_logger(__name__)


class AgentOrchestrator:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def run_pipeline(
        self,
        run_id: uuid.UUID,
        user_id: uuid.UUID,
        payload: AnalysisRunRequest,
    ) -> None:
        """
        Execute the multi-agent pipeline.
        
        M3 implementation: Currently only triggers Transaction Retrieval.
        M4/M5 will wire Categorization and Budget Advisor agents.
        """
        logger.info(
            "pipeline_started",
            run_id=str(run_id),
            user_id=str(user_id)
        )
        # Step 1: Retrieval (M3)
        from app.agents.transaction_retrieval.agent import TransactionRetrievalAgent
        retriever = TransactionRetrievalAgent(self.db, user_id)
        # Fetching raw transactions for the provided date range
        start_date = payload.date_range.start.isoformat()
        end_date = payload.date_range.end.isoformat()
        
        await retriever.run(start_date, end_date)
        
        # Step 2: Categorization (M4)
        from app.services.categorization_service import CategorizationService
        from app.db.models.transaction import Transaction
        from sqlalchemy import select, and_
        from datetime import date
        
        # Fetch transactions needing categorization
        uncategorized_query = select(Transaction).where(
            and_(
                Transaction.user_id == user_id,
                Transaction.transaction_date >= date.fromisoformat(start_date),
                Transaction.transaction_date <= date.fromisoformat(end_date),
                Transaction.status == "active",
                Transaction.category_id == None # Need to categorize
            )
        )
        result = await self.db.execute(uncategorized_query)
        uncategorized_txs = result.scalars().all()
        
        if uncategorized_txs:
            logger.info("categorization_started", count=len(uncategorized_txs))
            categorizer = CategorizationService(self.db, user_id)
            await categorizer.categorize_batch(list(uncategorized_txs))
        else:
            logger.info("categorization_skipped", reason="no uncategorized transactions")
        
        # Step 3: Advisory (M5)
        logger.info("advisory_started", run_id=str(run_id))
        from app.agents.budget_advisor.agent import BudgetAdvisorAgent
        from app.db.models.analysis_run import AnalysisRun
        
        advisor = BudgetAdvisorAgent(self.db, user_id)
        advisor_response = await advisor.analyze_and_advise(start_date, end_date)
        
        # Update AnalysisRun record
        run_query = select(AnalysisRun).where(AnalysisRun.id == run_id)
        run_result = await self.db.execute(run_query)
        run = run_result.scalar_one_or_none()
        
        if run:
            # We can separate health score / raw metrics into result_summary if needed,
            # but for now we store the entire Pydantic object dump into recommendations
            run.recommendations = advisor_response.model_dump(mode="json")
            run.status = "COMPLETED"
            
        await self.db.commit()
        
        logger.info("pipeline_completed", run_id=str(run_id))
