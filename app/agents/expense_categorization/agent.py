"""
app/agents/expense_categorization/agent.py — Phidata Agent for fallback categorization.
"""

import uuid
from typing import List

from phi.agent import Agent
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.expense_categorization.tools import CategorizationTools
from app.core.llm import get_llm_model
from app.db.models.transaction import Transaction


class ExpenseCategorizationAgent:
    def __init__(self, db: AsyncSession, user_id: uuid.UUID):
        self.db = db
        self.user_id = user_id

    async def categorize_transactions(self, transactions: List[Transaction], category_map: dict[str, uuid.UUID]) -> str:
        """
        Execute the categorization agent on a batch of transactions.
        
        Args:
            transactions: Transactions that need categorization (LLM fallback)
            category_map: Map of valid category slugs to UUIDs
            
        Returns:
            The agent's summary message.
        """
        if not transactions:
            return "No transactions to categorize."
            
        tools = CategorizationTools(self.db, self.user_id, category_map)
        
        agent = Agent(
            name="Expense Categorization Agent",
            model=get_llm_model(),
            tools=[tools.apply_categories],
            description="You are an expert financial categorization assistant.",
            instructions=[
                "You will be given a list of transactions (ID, amount, description) and a list of valid category slugs.",
                "Your objective is to accurately categorize each transaction into ONE of the provided category slugs.",
                "1. Analyze the transaction description and amount.",
                "2. Select the most appropriate category slug.",
                "3. Assign a confidence score (0.0 to 1.0). Use 1.0 for obvious matches, 0.5-0.8 for ambiguous ones.",
                "4. You MUST call `apply_categories` with your results exactly ONCE at the end.",
                "5. Never invent category slugs. Only use the ones provided in the prompt.",
            ],
            show_tool_calls=True,
            markdown=True,
        )
        
        # Prepare context for the prompt
        valid_categories_str = ", ".join(category_map.keys())
        
        tx_lines = []
        for t in transactions:
            desc = t.normalized_description or t.raw_description
            tx_lines.append(f"- ID: {t.id} | Amount: {t.amount} | Desc: {desc}")
            
        tx_list_str = "\n".join(tx_lines)
        
        prompt = (
            f"Please categorize the following {len(transactions)} transactions.\n\n"
            f"Valid Category Slugs:\n[{valid_categories_str}]\n\n"
            f"Transactions:\n{tx_list_str}"
        )
        
        response = await agent.arun(prompt)
        return response.content
