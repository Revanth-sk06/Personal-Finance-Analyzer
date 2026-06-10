"""
app/agents/expense_categorization/tools.py — Tools for the categorization agent.
"""

import uuid
from typing import List

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.transaction import Transaction

class CategorizationResult(BaseModel):
    transaction_id: str = Field(..., description="UUID of the transaction")
    category_slug: str = Field(..., description="Slug of the selected category (e.g., 'food-dining')")
    confidence: float = Field(..., description="Confidence score between 0.0 and 1.0")

class CategorizationTools:
    def __init__(self, db: AsyncSession, user_id: uuid.UUID, category_map: dict[str, uuid.UUID]):
        self.db = db
        self.user_id = user_id
        self.category_map = category_map

    async def apply_categories(self, results: List[CategorizationResult]) -> str:
        """
        Apply categories to a batch of transactions in the database.
        
        Args:
            results: A list of categorization objects.
            
        Returns:
            A success message summarizing the updates.
        """
        success_count = 0
        for res in results:
            try:
                t_id = uuid.UUID(res.transaction_id)
                cat_id = self.category_map.get(res.category_slug)
                
                if not cat_id:
                    continue  # Invalid category slug provided by LLM
                    
                query = select(Transaction).where(
                    Transaction.id == t_id,
                    Transaction.user_id == self.user_id
                )
                db_result = await self.db.execute(query)
                transaction = db_result.scalar_one_or_none()
                
                if transaction:
                    transaction.category_id = cat_id
                    transaction.classification_method = "llm"
                    transaction.confidence_score = res.confidence
                    success_count += 1
                    
            except ValueError:
                continue # Invalid UUID format
                
        await self.db.flush()
        return f"Successfully applied categories to {success_count} transactions."
