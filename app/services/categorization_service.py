"""
app/services/categorization_service.py — Orchestrates the categorization waterfall.

Prioritizes fast, cheap categorization methods:
1. Rule-based matching (exact or prefix merchant matches)
2. Vector similarity matching (pgvector similarity search)
3. LLM Fallback (batch categorization via Phidata Agent)
"""

import uuid
from typing import List, Dict, Any, Tuple

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.category import Category
from app.db.models.transaction import Transaction
from app.core.embeddings import get_embedding

try:
    from pgvector.sqlalchemy import Vector
    VECTOR_AVAILABLE = True
except ImportError:
    VECTOR_AVAILABLE = False

logger = structlog.get_logger(__name__)


class CategorizationService:
    def __init__(self, db: AsyncSession, user_id: uuid.UUID):
        self.db = db
        self.user_id = user_id
        
        # In-memory rule cache for the user (can be expanded to a DB table)
        self.rules = {
            "Amazon": "shopping",
            "McDonalds": "food-dining",
            "Uber": "transportation",
            "Lyft": "transportation",
            "Target": "shopping",
            "Whole Foods": "food-dining",
            "Trader Joe's": "food-dining",
            "Comcast": "bills-utilities",
            "Con Edison": "bills-utilities",
            "Payroll": "income",
            "Venmo": "transfer",
            "Zelle": "transfer",
        }
        
    async def _get_category_map(self) -> Dict[str, uuid.UUID]:
        """Fetch system categories mapped by slug."""
        result = await self.db.execute(select(Category))
        categories = result.scalars().all()
        return {cat.slug: cat.id for cat in categories}

    async def categorize_batch(self, transactions: List[Transaction]) -> None:
        """
        Categorize a batch of transactions using the waterfall strategy.
        """
        category_map = await self._get_category_map()
        if not category_map:
            logger.warning("no_categories_found", user_id=str(self.user_id))
            return

        to_embed: List[Transaction] = []
        to_llm: List[Transaction] = []
        
        # ── 1. Rule-Based Categorization ───────────────────────────────────────
        for txn in transactions:
            if txn.category_id is not None:
                continue  # Already categorized
                
            merchant = txn.merchant_name or txn.normalized_description or txn.raw_description
            matched = False
            
            for keyword, slug in self.rules.items():
                if keyword.lower() in merchant.lower() and slug in category_map:
                    txn.category_id = category_map[slug]
                    txn.classification_method = "rule"
                    txn.confidence_score = 1.0
                    matched = True
                    break
                    
            if not matched:
                to_embed.append(txn)
                
        # ── 2. Vector Similarity Matching ──────────────────────────────────────
        if VECTOR_AVAILABLE and to_embed:
            # For remaining, fetch embeddings and check similarity
            for txn in to_embed:
                try:
                    desc_parts = [p for p in (txn.merchant_name, txn.normalized_description or txn.raw_description) if p]
                    desc_to_embed = " ".join(desc_parts)
                    embedding = get_embedding(desc_to_embed)
                    txn.description_embedding = embedding
                    
                    # Search for similar historically categorized transactions for this user
                    # <-> is L2 distance in pgvector
                    # We want distance < 0.15 for high confidence
                    distance_expr = Transaction.description_embedding.l2_distance(embedding)
                    similar_query = (
                        select(Transaction)
                        .where(
                            Transaction.user_id == self.user_id,
                            Transaction.category_id.isnot(None),
                            Transaction.id != txn.id,
                            distance_expr < 0.15
                        )
                        .order_by(distance_expr)
                        .limit(1)
                    )
                    
                    result = await self.db.execute(similar_query)
                    most_similar = result.scalar_one_or_none()
                    
                    if most_similar and most_similar.category_id:
                        txn.category_id = most_similar.category_id
                        txn.classification_method = "embedding"
                        txn.confidence_score = 0.85
                    else:
                        to_llm.append(txn)
                        
                except Exception as e:
                    logger.warning("embedding_failed", error=str(e), tx_id=str(txn.id))
                    to_llm.append(txn)
        else:
            to_llm.extend(to_embed)

        # ── 3. LLM Fallback Categorization ─────────────────────────────────────
        if to_llm:
            logger.info("llm_fallback_needed", count=len(to_llm))
            # Import here to avoid circular imports if agent depends on service
            from app.agents.expense_categorization.agent import ExpenseCategorizationAgent
            
            agent = ExpenseCategorizationAgent(self.db, self.user_id)
            await agent.categorize_transactions(to_llm, category_map)

        await self.db.flush()
        
        counts = {
            "rule": len(transactions) - len(to_embed),
            "embedding": len(to_embed) - len(to_llm),
            "llm": len(to_llm)
        }
        logger.info("categorization_waterfall_complete", stats=counts)
