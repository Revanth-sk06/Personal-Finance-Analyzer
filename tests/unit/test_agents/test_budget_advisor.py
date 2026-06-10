import uuid
from datetime import date
from unittest.mock import patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.budget_advisor.tools import BudgetAdvisorTools
from app.db.models.budget import Budget
from app.db.models.category import Category
from app.db.models.transaction import Transaction
from app.db.models.user import User


@pytest.fixture
async def test_user(db_session: AsyncSession) -> User:
    user = User(
        id=uuid.uuid4(),
        email="advisor-test@example.com",
        hashed_password="hashed_pass",
        full_name="Advisor Tester",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def categories(db_session: AsyncSession) -> dict[str, Category]:
    food = Category(id=uuid.uuid4(), name="Food & Dining", slug="food-dining")
    housing = Category(id=uuid.uuid4(), name="Housing", slug="housing")
    db_session.add_all([food, housing])
    await db_session.commit()
    await db_session.refresh(food)
    await db_session.refresh(housing)
    return {"food": food, "housing": housing}


@pytest.fixture
async def setup_financial_data(
    db_session: AsyncSession, test_user: User, categories: dict[str, Category]
):
    # Set a budget of $500 for Food
    food_budget = Budget(
        id=uuid.uuid4(),
        user_id=test_user.id,
        category_id=categories["food"].id,
        monthly_limit=500.00,
        period="monthly",
        start_date=date(2025, 1, 1),
        is_active=True,
    )
    db_session.add(food_budget)
    
    # Transactions in CURRENT period (Feb 1 - Feb 15)
    tx1 = Transaction(
        id=uuid.uuid4(), user_id=test_user.id, amount=300.00, currency="USD",
        transaction_date=date(2025, 2, 5), category_id=categories["food"].id,
        raw_description="Grocery", source="seed"
    )
    # Income in current period
    tx2 = Transaction(
        id=uuid.uuid4(), user_id=test_user.id, amount=-2000.00, currency="USD",
        transaction_date=date(2025, 2, 1), category_id=None,
        raw_description="Salary", source="seed"
    )
    
    # Transactions in PREVIOUS period (Jan 17 - Jan 31) -> exactly 15 days before Feb 1-15
    tx3 = Transaction(
        id=uuid.uuid4(), user_id=test_user.id, amount=150.00, currency="USD",
        transaction_date=date(2025, 1, 20), category_id=categories["food"].id,
        raw_description="Grocery Past", source="seed"
    )
    
    db_session.add_all([tx1, tx2, tx3])
    await db_session.commit()


@pytest.mark.asyncio
async def test_calculate_overspending(
    db_session: AsyncSession, test_user: User, setup_financial_data
):
    tools = BudgetAdvisorTools(db_session, test_user.id)
    # 15 days
    result = await tools.calculate_overspending("2025-02-01", "2025-02-15")
    
    assert result["days_analyzed"] == 15
    assert result["proration_factor"] == 0.5 # 15/30
    assert result["total_spent"] == 300.0
    # Prorated budget for Food is 500 * 0.5 = 250.
    # Spent 300 > 250, so overspending by 50.
    assert result["total_prorated_budget"] == 250.0
    assert result["total_overspending"] == 50.0
    
    food_detail = next(c for c in result["category_details"] if c["category"] == "food-dining")
    assert food_detail["is_overspending"] is True
    assert food_detail["overspend_amount"] == 50.0
    assert food_detail["percentage_of_budget"] == 120.0 # 300/250 = 120%


@pytest.mark.asyncio
async def test_analyze_trends(
    db_session: AsyncSession, test_user: User, setup_financial_data
):
    tools = BudgetAdvisorTools(db_session, test_user.id)
    # Current period: 2025-02-01 to 2025-02-15 (15 days)
    # Previous period: 2025-01-17 to 2025-01-31
    result = await tools.analyze_trends("2025-02-01", "2025-02-15")
    
    assert result["total_current_spend"] == 300.0
    assert result["total_previous_spend"] == 150.0
    assert result["overall_growth_percentage"] == 100.0 # (300-150)/150 = 100%
    
    food_trend = next(c for c in result["category_trends"] if c["category"] == "food-dining")
    assert food_trend["current_spend"] == 300.0
    assert food_trend["previous_spend"] == 150.0
    assert food_trend["growth_percentage"] == 100.0
    assert food_trend["trend_alert"] is True


@pytest.mark.asyncio
async def test_get_financial_health_score(
    db_session: AsyncSession, test_user: User, setup_financial_data
):
    tools = BudgetAdvisorTools(db_session, test_user.id)
    result = await tools.get_financial_health_score("2025-02-01", "2025-02-15")
    
    # Income: 2000
    # Expenses: 300
    # Savings Rate: (2000-300)/2000 = 85% -> 30/30 points
    # Fixed Ratio: 0 fixed expenses -> 20/20 points
    # Trend Modifier: Spend grew (150 -> 300) -> 0 points
    # Budget Adherence: Total budget 250, Overspend 50. Adherence ratio = (250-50)/250 = 80%. 0.8 * 40 = 32 points.
    # Total Score = 30 + 20 + 0 + 32 = 82
    
    assert result["health_score"] == 82
    assert result["components"]["savings_rate_score"] == 30.0
    assert result["components"]["fixed_ratio_score"] == 20.0
    assert result["components"]["trend_modifier_score"] == 0
    assert result["components"]["budget_adherence_score"] == 32.0
