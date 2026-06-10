"""
app/api/routes/budgets.py — Budget management endpoints.

GET  /budgets           — List all active budgets
POST /budgets           — Create a category budget
PUT  /budgets/{id}      — Update a budget
GET  /budgets/summary   — Spending vs budget report for current month
"""

import uuid

from fastapi import APIRouter, status

from app.api.dependencies import CurrentUser, DBSession
from app.schemas.budget import (
    BudgetCreate,
    BudgetResponse,
    BudgetSummaryResponse,
    BudgetUpdate,
)
from app.services.budget_service import BudgetService

router = APIRouter(prefix="/budgets", tags=["Budgets"])


def _get_service(db: DBSession) -> BudgetService:
    return BudgetService(db)


@router.get(
    "",
    response_model=list[BudgetResponse],
    summary="List all budgets for the current user",
)
async def list_budgets(
    current_user: CurrentUser,
    db: DBSession,
    active_only: bool = True,
) -> list[BudgetResponse]:
    """Return all budgets. By default, only active budgets are returned."""
    service = _get_service(db)
    return await service.list_budgets(
        user_id=current_user.id, active_only=active_only
    )


@router.get(
    "/summary",
    response_model=BudgetSummaryResponse,
    summary="Get spending vs budget report for the current month",
)
async def get_budget_summary(
    current_user: CurrentUser,
    db: DBSession,
) -> BudgetSummaryResponse:
    """
    Compare actual spending against budget limits for the current calendar month.
    Returns per-category utilization with on_track / warning / over_budget status.
    """
    service = _get_service(db)
    return await service.get_summary(user_id=current_user.id)


@router.post(
    "",
    response_model=BudgetResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new monthly budget for a category",
)
async def create_budget(
    payload: BudgetCreate,
    current_user: CurrentUser,
    db: DBSession,
) -> BudgetResponse:
    """Create a budget limit for a specific category."""
    service = _get_service(db)
    return await service.create_budget(user_id=current_user.id, payload=payload)


@router.put(
    "/{budget_id}",
    response_model=BudgetResponse,
    summary="Update an existing budget",
)
async def update_budget(
    budget_id: uuid.UUID,
    payload: BudgetUpdate,
    current_user: CurrentUser,
    db: DBSession,
) -> BudgetResponse:
    """Update budget limit, end date, or active status."""
    service = _get_service(db)
    return await service.update_budget(
        user_id=current_user.id,
        budget_id=budget_id,
        payload=payload,
    )


@router.delete(
    "/{budget_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deactivate a budget",
)
async def delete_budget(
    budget_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
) -> None:
    """Soft-deactivate a budget (sets is_active=False)."""
    service = _get_service(db)
    await service.deactivate_budget(user_id=current_user.id, budget_id=budget_id)
