"""
app/agents/transaction_retrieval/agent.py — Phidata Agent for cleaning and normalizing transactions.
"""

import uuid

from phi.agent import Agent
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.transaction_retrieval.tools import TransactionRetrievalTools
from app.config import get_settings
from app.core.llm import get_llm_model


class TransactionRetrievalAgent:
    def __init__(self, db: AsyncSession, user_id: uuid.UUID):
        self.db = db
        self.user_id = user_id
        self.settings = get_settings()
        
        self.tools = TransactionRetrievalTools(db, user_id)
        
        # Configure the Phidata agent using the LLM abstraction
        self.agent = Agent(
            name="Transaction Retrieval Agent",
            model=get_llm_model(),
            tools=[
                self.tools.get_raw_transactions,
                self.tools.update_normalized_descriptions,
            ],
            description="You are a meticulous financial data normalization assistant.",
            instructions=[
                "Your objective is to fetch raw bank transactions for a given date range and clean them.",
                "1. Call `get_raw_transactions` with the user-provided start and end dates.",
                "2. For each returned transaction, analyze its `raw_description`.",
                "3. Extract a clean, highly readable `merchant_name` (e.g., 'AMZN MKTP US' -> 'Amazon').",
                "4. Create a concise `normalized_description` that removes gibberish, store numbers, and location codes.",
                "5. If a transaction is a transfer or fee, state it clearly (e.g., 'Zelle Transfer to John', 'Monthly Maintenance Fee').",
                "6. Call `update_normalized_descriptions` to save your cleaned data.",
                "7. Return a short summary of how many transactions you processed.",
            ],
            show_tool_calls=True,
            markdown=True,
        )

    async def run(self, start_date: str, end_date: str) -> str:
        """
        Execute the retrieval agent for a given date range.
        
        Args:
            start_date: YYYY-MM-DD
            end_date: YYYY-MM-DD
            
        Returns:
            The agent's summary message.
        """
        prompt = (
            f"Please fetch and normalize transactions for the period "
            f"between {start_date} and {end_date}."
        )
        # agent.arun is used for async execution
        response = await self.agent.arun(prompt)
        return response.content
