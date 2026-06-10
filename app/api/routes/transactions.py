"""
app/api/routes/transactions.py — Transaction CRUD + CSV upload endpoints.

GET    /transactions          — List with filters + pagination
POST   /transactions          — Create single transaction manually
GET    /transactions/{id}     — Get single transaction
PATCH  /transactions/{id}     — Update transaction fields
DELETE /transactions/{id}     — Soft-delete transaction
PATCH  /transactions/{id}/category — Manual category override
POST   /transactions/upload   — Upload CSV file
"""

import uuid

from fastapi import APIRouter, Query, UploadFile, status

from app.api.dependencies import CurrentUser, DBSession
from app.schemas.transaction import (
    TransactionCategoryUpdate,
    TransactionCreate,
    TransactionFilter,
    TransactionListResponse,
    TransactionResponse,
    TransactionUpdate,
    TransactionUploadResponse,
)
from app.services.transaction_service import TransactionService

router = APIRouter(prefix="/transactions", tags=["Transactions"])


def _get_service(db: DBSession) -> TransactionService:
    return TransactionService(db)


@router.get(
    "",
    response_model=TransactionListResponse,
    summary="List transactions with optional filters",
)
async def list_transactions(
    current_user: CurrentUser,
    db: DBSession,
    start_date: str | None = Query(None, description="ISO date YYYY-MM-DD"),
    end_date: str | None = Query(None, description="ISO date YYYY-MM-DD"),
    category_id: uuid.UUID | None = Query(None),
    min_amount: float | None = Query(None),
    max_amount: float | None = Query(None),
    source: str | None = Query(None),
    search: str | None = Query(None, max_length=255),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
) -> TransactionListResponse:
    """
    Return paginated transactions for the authenticated user.
    All filters are optional and combinable.
    """
    service = _get_service(db)
    return await service.list_transactions(
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        category_id=category_id,
        min_amount=min_amount,
        max_amount=max_amount,
        source=source,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a single transaction manually",
)
async def create_transaction(
    payload: TransactionCreate,
    current_user: CurrentUser,
    db: DBSession,
) -> TransactionResponse:
    """Manually create a transaction. Useful for cash transactions."""
    service = _get_service(db)
    return await service.create_transaction(
        user_id=current_user.id, payload=payload
    )


@router.get(
    "/{transaction_id}",
    response_model=TransactionResponse,
    summary="Get a single transaction by ID",
)
async def get_transaction(
    transaction_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
) -> TransactionResponse:
    """Fetch a single transaction. Returns 404 if not found or not owned by user."""
    service = _get_service(db)
    return await service.get_transaction(
        user_id=current_user.id, transaction_id=transaction_id
    )


@router.patch(
    "/{transaction_id}",
    response_model=TransactionResponse,
    summary="Update transaction fields",
)
async def update_transaction(
    transaction_id: uuid.UUID,
    payload: TransactionUpdate,
    current_user: CurrentUser,
    db: DBSession,
) -> TransactionResponse:
    """Partially update a transaction. Only provided fields are changed."""
    service = _get_service(db)
    return await service.update_transaction(
        user_id=current_user.id,
        transaction_id=transaction_id,
        payload=payload,
    )


@router.delete(
    "/{transaction_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft-delete a transaction",
)
async def delete_transaction(
    transaction_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
) -> None:
    """Soft-delete: sets status='deleted'. Transaction is excluded from future queries."""
    service = _get_service(db)
    await service.delete_transaction(
        user_id=current_user.id, transaction_id=transaction_id
    )


@router.patch(
    "/{transaction_id}/category",
    response_model=TransactionResponse,
    summary="Manually override the category for a transaction",
)
async def override_category(
    transaction_id: uuid.UUID,
    payload: TransactionCategoryUpdate,
    current_user: CurrentUser,
    db: DBSession,
) -> TransactionResponse:
    """
    Manually assign a category to a transaction.
    Sets classification_method='manual' and confidence_score=1.0.
    """
    service = _get_service(db)
    return await service.override_category(
        user_id=current_user.id,
        transaction_id=transaction_id,
        category_id=payload.category_id,
    )


@router.post(
    "/upload",
    response_model=TransactionUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a CSV file of transactions",
)
async def upload_csv(
    file: UploadFile,
    current_user: CurrentUser,
    db: DBSession,
) -> TransactionUploadResponse:
    """
    Upload a CSV file containing transactions.

    Expected columns (flexible — service handles variations):
    date, description, amount, currency (optional)

    Returns a summary of imported, skipped, and errored rows.
    """
    service = _get_service(db)
    return await service.upload_csv(
        user_id=current_user.id, file=file
    )
