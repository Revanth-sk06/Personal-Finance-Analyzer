"""
app/services/budget_service.py — Budget CRUD and spending summary.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

import structlog
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundError
from app.db.models.budget import Budget
from app.db.models.category import Category
from app.db.models.transaction import Transaction
from app.schemas.budget import (
    BudgetCategoryStatus,
    BudgetCreate,
    BudgetResponse,
    BudgetSummaryResponse,
    BudgetUpdate,
)

logger = structlog.get_logger(__name__)


class BudgetService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_budgets(
        self,
        user_id: uuid.UUID,
        active_only: bool = True,
    ) -> list[BudgetResponse]:
        filters = [Budget.user_id == user_id]
        if active_only:
            filters.append(Budget.is_active == True)  # noqa: E712

        result = await self.db.execute(
            select(Budget)
            .options(selectinload(Budget.category))
            .where(and_(*filters))
            .order_by(Budget.created_at.desc())
        )
        budgets = result.scalars().all()
        return [BudgetResponse.model_validate(b) for b in budgets]

    async def create_budget(
        self,
        user_id: uuid.UUID,
        payload: BudgetCreate,
    ) -> BudgetResponse:
        """Create a new budget. Validates that category exists."""
        cat_result = await self.db.execute(
            select(Category).where(Category.id == payload.category_id)
        )
        if not cat_result.scalar_one_or_none():
            raise NotFoundError("Category", str(payload.category_id))

        budget = Budget(
            user_id=user_id,
            category_id=payload.category_id,
            monthly_limit=float(payload.monthly_limit),
            currency=payload.currency,
            start_date=payload.start_date,
            end_date=payload.end_date,
        )
        self.db.add(budget)
        await self.db.flush()
        await self.db.refresh(budget, ["category"])
        return BudgetResponse.model_validate(budget)

    async def update_budget(
        self,
        user_id: uuid.UUID,
        budget_id: uuid.UUID,
        payload: BudgetUpdate,
    ) -> BudgetResponse:
        result = await self.db.execute(
            select(Budget).where(
                Budget.id == budget_id,
                Budget.user_id == user_id,
            )
        )
        budget = result.scalar_one_or_none()
        if not budget:
            raise NotFoundError("Budget", str(budget_id))

        update_data = payload.model_dump(exclude_none=True)
        for field, value in update_data.items():
            setattr(budget, field, value)

        await self.db.flush()
        await self.db.refresh(budget, ["category"])
        return BudgetResponse.model_validate(budget)

    async def deactivate_budget(
        self,
        user_id: uuid.UUID,
        budget_id: uuid.UUID,
    ) -> None:
        result = await self.db.execute(
            select(Budget).where(
                Budget.id == budget_id,
                Budget.user_id == user_id,
            )
        )
        budget = result.scalar_one_or_none()
        if not budget:
            raise NotFoundError("Budget", str(budget_id))
        budget.is_active = False
        await self.db.flush()

    async def get_summary(
        self,
        user_id: uuid.UUID,
    ) -> BudgetSummaryResponse:
        """
        Calculate spending vs budget for the current calendar month.
        """
        today = date.today()
        period_start = today.replace(day=1)
        # Last day of current month
        if today.month == 12:
            period_end = today.replace(day=31)
        else:
            period_end = (today.replace(month=today.month + 1, day=1))
            period_end = period_end.replace(day=period_end.day - 1)

        # Get active budgets for this user
        budgets_result = await self.db.execute(
            select(Budget)
            .options(selectinload(Budget.category))
            .where(
                Budget.user_id == user_id,
                Budget.is_active == True,  # noqa: E712
                Budget.start_date <= today,
                and_(
                    Budget.end_date == None,  # noqa: E711
                ) | and_(Budget.end_date >= today),
            )
        )
        budgets = budgets_result.scalars().all()

        # Get category spending for this month
        spending_result = await self.db.execute(
            select(
                Transaction.category_id,
                func.sum(Transaction.amount).label("total_spend"),
            )
            .where(
                Transaction.user_id == user_id,
                Transaction.status == "active",
                Transaction.transaction_date >= period_start,
                Transaction.transaction_date <= period_end,
                Transaction.amount > 0,  # Only expenses (debits)
                Transaction.category_id != None,  # noqa: E711
            )
            .group_by(Transaction.category_id)
        )
        spending_by_category: dict[uuid.UUID, Decimal] = {
            row.category_id: Decimal(str(row.total_spend))
            for row in spending_result.all()
        }

        # Build per-category status
        category_statuses = []
        total_budget = Decimal("0")
        total_spend = Decimal("0")

        for budget in budgets:
            limit = Decimal(str(budget.monthly_limit))
            actual = spending_by_category.get(budget.category_id, Decimal("0"))
            remaining = limit - actual
            utilization = float(actual / limit * 100) if limit > 0 else 0.0

            if utilization >= 100:
                budget_status = "over_budget"
            elif utilization >= 80:
                budget_status = "warning"
            else:
                budget_status = "on_track"

            category_statuses.append(
                BudgetCategoryStatus(
                    category_id=budget.category_id,
                    category_name=budget.category.name,
                    category_slug=budget.category.slug,
                    category_color=budget.category.color_hex,
                    monthly_limit=limit,
                    actual_spend=actual,
                    remaining=remaining,
                    utilization_pct=round(utilization, 1),
                    status=budget_status,
                )
            )
            total_budget += limit
            total_spend += actual

        total_remaining = total_budget - total_spend
        overall_pct = float(total_spend / total_budget * 100) if total_budget > 0 else 0.0

        return BudgetSummaryResponse(
            period_start=period_start,
            period_end=period_end,
            total_budget=total_budget,
            total_spend=total_spend,
            total_remaining=total_remaining,
            overall_utilization_pct=round(overall_pct, 1),
            categories=category_statuses,
        )
