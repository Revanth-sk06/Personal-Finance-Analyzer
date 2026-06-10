"""
app/agents/transaction_retrieval/tools.py — Phidata tools for retrieval agent.
"""

import uuid
from datetime import date
from typing import Any

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.transaction import Transaction


class TransactionRetrievalTools:
    def __init__(self, db: AsyncSession, user_id: uuid.UUID):
        self.db = db
        self.user_id = user_id

    async def get_raw_transactions(self, start_date: str, end_date: str) -> list[dict[str, Any]]:
        """
        Fetch up to 100 raw, unnormalized transactions for a given date range.
        
        Args:
            start_date: ISO format start date (YYYY-MM-DD)
            end_date: ISO format end date (YYYY-MM-DD)
            
        Returns:
            List of transaction dictionaries.
        """
        query = (
            select(Transaction)
            .where(
                and_(
                    Transaction.user_id == self.user_id,
                    Transaction.transaction_date >= date.fromisoformat(start_date),
                    Transaction.transaction_date <= date.fromisoformat(end_date),
                    Transaction.status == "active",
                    Transaction.normalized_description == None,  # noqa: E711
                )
            )
            .limit(100)
        )
        
        result = await self.db.execute(query)
        transactions = result.scalars().all()
        
        return [
            {
                "id": str(t.id),
                "date": str(t.transaction_date),
                "amount": float(t.amount),
                "raw_description": t.raw_description,
            }
            for t in transactions
        ]

    async def update_normalized_descriptions(self, updates: list[dict[str, Any]]) -> str:
        """
        Update the database with the agent's normalized merchant names and descriptions.
        
        Args:
            updates: List of dicts. Format: [{"id": "uuid", "normalized_description": "Clean", "merchant_name": "Merchant"}]
            
        Returns:
            Success message.
        """
        success_count = 0
        for update in updates:
            t_id_str = update.get("id")
            if not t_id_str:
                continue
                
            t_id = uuid.UUID(t_id_str)
            result = await self.db.execute(
                select(Transaction).where(
                    Transaction.id == t_id,
                    Transaction.user_id == self.user_id,
                )
            )
            transaction = result.scalar_one_or_none()
            
            if transaction:
                transaction.normalized_description = update.get("normalized_description")
                transaction.merchant_name = update.get("merchant_name")
                success_count += 1
                
        await self.db.flush()
        return f"Successfully updated {success_count} transactions."
