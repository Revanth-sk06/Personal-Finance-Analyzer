"""
app/agents/budget_advisor/agent.py — Phidata Agent for generating financial insights.
"""

import uuid
from datetime import datetime, UTC
from typing import Literal, List

from pydantic import BaseModel, Field
from phi.agent import Agent
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.llm import get_llm_model
from app.config import get_settings
from app.agents.budget_advisor.tools import BudgetAdvisorTools

class RecommendationMetadata(BaseModel):
    model_provider: str = Field(description="e.g., anthropic, openai, google")
    model_name: str = Field(description="e.g., claude-3-5-sonnet")
    generation_timestamp: datetime
    confidence_score: float = Field(description="Agent's self-assessed confidence")

class BudgetRecommendation(BaseModel):
    category_slug: str | None = Field(description="Target category (if applicable)")
    insight_type: Literal["overspending", "trend_alert", "praise", "general_advice"]
    impact_level: Literal["high", "medium", "low"]
    actionable_step: str = Field(description="Clear, 1-sentence action the user can take")
    explanation: str = Field(description="Data-driven context explaining the 'why'")

class AdvisorResponse(BaseModel):
    recommendations: List[BudgetRecommendation]
    metadata: RecommendationMetadata


class BudgetAdvisorAgent:
    def __init__(self, db: AsyncSession, user_id: uuid.UUID):
        self.db = db
        self.user_id = user_id
        
    async def analyze_and_advise(self, start_date: str, end_date: str) -> AdvisorResponse:
        """
        Runs the Budget Advisor pipeline.
        Fetches context using tools and prompts the LLM for structured recommendations.
        """
        tools = BudgetAdvisorTools(self.db, self.user_id)
        
        # Gather data context for the prompt
        health_data = await tools.get_financial_health_score(start_date, end_date)
        overspending_data = await tools.calculate_overspending(start_date, end_date)
        trend_data = await tools.analyze_trends(start_date, end_date)
        
        settings = get_settings()
        
        agent = Agent(
            name="Budget Advisor Agent",
            model=get_llm_model(),
            description="You are an expert personal finance advisor that generates precise, actionable recommendations.",
            instructions=[
                "You are analyzing a user's financial data for a specific period.",
                "Review the provided Health Score, Overspending Data, and Trend Analysis.",
                "Generate structured recommendations based on the data.",
                "CRITICAL: Your `explanation` field MUST cite specific data points (e.g., 'Your Food spending grew by 30% to $450').",
                "Do NOT give generic advice like 'eat out less' without tying it to the data.",
                "Generate at least one recommendation for the worst overspending category or the highest growth trend.",
                "Generate at least one 'praise' recommendation if they did well in any category or savings rate.",
                "Provide a self-assessed confidence_score between 0.0 and 1.0 based on how clear the data trends are.",
                f"Fill out the metadata with model_provider='{settings.llm_provider}' and model_name='{settings.llm_model}'."
            ],
            response_model=AdvisorResponse,
        )
        
        prompt = (
            f"Analyze the following financial data for period {start_date} to {end_date}:\n\n"
            f"### Financial Health Score ###\n{health_data}\n\n"
            f"### Overspending Report ###\n{overspending_data}\n\n"
            f"### Trend Analysis ###\n{trend_data}\n\n"
            "Please provide your structured AdvisorResponse."
        )
        
        response = await agent.arun(prompt)
        
        # Override the generation_timestamp to ensure it's exact server time
        result: AdvisorResponse = response.content
        result.metadata.generation_timestamp = datetime.now(UTC)
        
        return result
