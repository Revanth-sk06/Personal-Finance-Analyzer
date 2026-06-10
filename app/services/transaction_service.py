"""
app/services/transaction_service.py — Business logic for transactions.

Handles CRUD, CSV parsing, and category overrides.
Agent integration will be added in M3.

All methods are user-scoped: every query filters by user_id.
"""

import uuid
from datetime import date
from io import BytesIO

import pandas as pd
import structlog
from fastapi import UploadFile
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import FileUploadError, NotFoundError, ValidationError
from app.db.models.category import Category
from app.db.models.transaction import Transaction
from app.schemas.transaction import (
    TransactionCreate,
    TransactionListResponse,
    TransactionResponse,
    TransactionUpdate,
    TransactionUploadResponse,
)

logger = structlog.get_logger(__name__)

# CSV column name aliases (maps variations to canonical names)
CSV_COLUMN_MAP = {
    "date": "transaction_date",
    "transaction date": "transaction_date",
    "trans date": "transaction_date",
    "posted date": "transaction_date",
    "description": "raw_description",
    "memo": "raw_description",
    "narrative": "raw_description",
    "details": "raw_description",
    "amount": "amount",
    "debit": "amount",
    "credit": "amount",
    "value": "amount",
    "merchant": "merchant_name",
    "payee": "merchant_name",
    "currency": "currency",
    "ccy": "currency",
}


class TransactionService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_transactions(
        self,
        user_id: uuid.UUID,
        start_date: str | None = None,
        end_date: str | None = None,
        category_id: uuid.UUID | None = None,
        min_amount: float | None = None,
        max_amount: float | None = None,
        source: str | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> TransactionListResponse:
        """Return paginated, filtered transactions for a user."""
        filters = [
            Transaction.user_id == user_id,
            Transaction.status == "active",
        ]

        if start_date:
            filters.append(Transaction.transaction_date >= date.fromisoformat(start_date))
        if end_date:
            filters.append(Transaction.transaction_date <= date.fromisoformat(end_date))
        if category_id:
            filters.append(Transaction.category_id == category_id)
        if min_amount is not None:
            filters.append(Transaction.amount >= min_amount)
        if max_amount is not None:
            filters.append(Transaction.amount <= max_amount)
        if source:
            filters.append(Transaction.source == source)
        if search:
            search_term = f"%{search}%"
            filters.append(
                or_(
                    Transaction.raw_description.ilike(search_term),
                    Transaction.normalized_description.ilike(search_term),
                    Transaction.merchant_name.ilike(search_term),
                )
            )

        # Count total
        count_q = select(func.count(Transaction.id)).where(and_(*filters))
        total_result = await self.db.execute(count_q)
        total = total_result.scalar_one()

        # Fetch page
        offset = (page - 1) * page_size
        query = (
            select(Transaction)
            .options(selectinload(Transaction.category))
            .where(and_(*filters))
            .order_by(Transaction.transaction_date.desc(), Transaction.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        result = await self.db.execute(query)
        transactions = result.scalars().all()

        return TransactionListResponse(
            items=[TransactionResponse.model_validate(t) for t in transactions],
            total=total,
            page=page,
            page_size=page_size,
            has_next=(offset + page_size) < total,
        )

    async def create_transaction(
        self,
        user_id: uuid.UUID,
        payload: TransactionCreate,
    ) -> TransactionResponse:
        """Create a single transaction manually."""
        transaction = Transaction(
            user_id=user_id,
            amount=float(payload.amount),
            currency=payload.currency,
            transaction_date=payload.transaction_date,
            merchant_name=payload.merchant_name,
            raw_description=payload.raw_description,
            source=payload.source,
            external_id=payload.external_id,
            raw_metadata=payload.raw_metadata,
        )
        self.db.add(transaction)
        await self.db.flush()
        await self.db.refresh(transaction)
        logger.info("transaction_created", transaction_id=str(transaction.id), user_id=str(user_id))
        return TransactionResponse.model_validate(transaction)

    async def get_transaction(
        self,
        user_id: uuid.UUID,
        transaction_id: uuid.UUID,
    ) -> TransactionResponse:
        """Fetch a single transaction, asserting user ownership."""
        result = await self.db.execute(
            select(Transaction)
            .options(selectinload(Transaction.category))
            .where(
                Transaction.id == transaction_id,
                Transaction.user_id == user_id,
                Transaction.status == "active",
            )
        )
        transaction = result.scalar_one_or_none()
        if not transaction:
            raise NotFoundError("Transaction", str(transaction_id))
        return TransactionResponse.model_validate(transaction)

    async def update_transaction(
        self,
        user_id: uuid.UUID,
        transaction_id: uuid.UUID,
        payload: TransactionUpdate,
    ) -> TransactionResponse:
        """Partially update a transaction's editable fields."""
        result = await self.db.execute(
            select(Transaction).where(
                Transaction.id == transaction_id,
                Transaction.user_id == user_id,
                Transaction.status == "active",
            )
        )
        transaction = result.scalar_one_or_none()
        if not transaction:
            raise NotFoundError("Transaction", str(transaction_id))

        update_data = payload.model_dump(exclude_none=True)
        for field, value in update_data.items():
            setattr(transaction, field, value)

        await self.db.flush()
        await self.db.refresh(transaction)
        return TransactionResponse.model_validate(transaction)

    async def delete_transaction(
        self,
        user_id: uuid.UUID,
        transaction_id: uuid.UUID,
    ) -> None:
        """Soft-delete: set status='deleted'."""
        result = await self.db.execute(
            select(Transaction).where(
                Transaction.id == transaction_id,
                Transaction.user_id == user_id,
            )
        )
        transaction = result.scalar_one_or_none()
        if not transaction:
            raise NotFoundError("Transaction", str(transaction_id))
        transaction.status = "deleted"
        await self.db.flush()

    async def override_category(
        self,
        user_id: uuid.UUID,
        transaction_id: uuid.UUID,
        category_id: uuid.UUID,
    ) -> TransactionResponse:
        """
        Manually assign a category to a transaction.
        Sets method='manual' and confidence=1.0.
        """
        from datetime import UTC, datetime

        # Verify transaction ownership
        result = await self.db.execute(
            select(Transaction).where(
                Transaction.id == transaction_id,
                Transaction.user_id == user_id,
                Transaction.status == "active",
            )
        )
        transaction = result.scalar_one_or_none()
        if not transaction:
            raise NotFoundError("Transaction", str(transaction_id))

        # Verify category exists
        cat_result = await self.db.execute(
            select(Category).where(Category.id == category_id)
        )
        if not cat_result.scalar_one_or_none():
            raise NotFoundError("Category", str(category_id))

        transaction.category_id = category_id
        transaction.confidence_score = 1.0
        transaction.classification_method = "manual"
        transaction.classified_at = datetime.now(UTC)

        await self.db.flush()
        await self.db.refresh(transaction, ["category"])
        return TransactionResponse.model_validate(transaction)

    async def upload_csv(
        self,
        user_id: uuid.UUID,
        file: UploadFile,
    ) -> TransactionUploadResponse:
        """
        Parse and import a CSV file of transactions.

        Handles:
        - Flexible column naming (see CSV_COLUMN_MAP)
        - Duplicate detection via external_id hash
        - Row-level error isolation (one bad row doesn't abort the whole file)
        """
        from app.config import get_settings
        settings = get_settings()

        # ── Validate file ──────────────────────────────────────────────────
        if not file.filename or not file.filename.lower().endswith(".csv"):
            raise FileUploadError("Only CSV files are accepted (.csv extension required)")

        content = await file.read()
        if len(content) > settings.max_upload_size_bytes:
            raise FileUploadError(
                f"File too large. Maximum size is {settings.max_upload_size_mb}MB"
            )

        # ── Parse CSV ──────────────────────────────────────────────────────
        try:
            df = pd.read_csv(BytesIO(content), dtype=str)
        except Exception as e:
            raise FileUploadError(f"Could not parse CSV: {e}") from e

        # Normalize column names
        df.columns = [c.strip().lower() for c in df.columns]
        df = df.rename(columns={k: v for k, v in CSV_COLUMN_MAP.items() if k in df.columns})

        required_cols = {"transaction_date", "raw_description", "amount"}
        missing = required_cols - set(df.columns)
        if missing:
            raise FileUploadError(
                f"CSV missing required columns: {missing}. "
                f"Found: {set(df.columns)}"
            )

        # ── Import rows ────────────────────────────────────────────────────
        imported = 0
        duplicates = 0
        errors = 0
        error_details = []

        for row_num, row in df.iterrows():
            try:
                # Parse date
                txn_date = date.fromisoformat(str(row["transaction_date"]).strip())

                # Parse amount (handle parentheses for negatives like accounting format)
                amount_str = str(row["amount"]).strip().replace(",", "").replace("$", "")
                if amount_str.startswith("(") and amount_str.endswith(")"):
                    amount_str = "-" + amount_str[1:-1]
                amount = float(amount_str)

                # Generate stable external_id for deduplication
                import hashlib
                raw_desc = str(row["raw_description"]).strip()
                ext_id = hashlib.md5(
                    f"{user_id}:{txn_date}:{raw_desc}:{amount}".encode()
                ).hexdigest()

                # Check for duplicate
                dup_check = await self.db.execute(
                    select(Transaction).where(
                        Transaction.user_id == user_id,
                        Transaction.external_id == ext_id,
                    )
                )
                if dup_check.scalar_one_or_none():
                    duplicates += 1
                    continue

                transaction = Transaction(
                    user_id=user_id,
                    external_id=ext_id,
                    source="csv_upload",
                    amount=amount,
                    currency=str(row.get("currency", "USD")).strip() or "USD",
                    transaction_date=txn_date,
                    raw_description=raw_desc,
                    merchant_name=str(row.get("merchant_name", "")).strip() or None,
                    raw_metadata={"csv_row": int(row_num) + 2},  # +2 for header + 1-index
                )
                self.db.add(transaction)
                imported += 1

            except Exception as e:
                errors += 1
                error_details.append({"row": int(row_num) + 2, "error": str(e)})
                logger.warning("csv_row_error", row=row_num, error=str(e))

        await self.db.flush()
        logger.info(
            "csv_upload_complete",
            user_id=str(user_id),
            imported=imported,
            duplicates=duplicates,
            errors=errors,
        )

        return TransactionUploadResponse(
            total_rows=len(df),
            imported=imported,
            duplicates_skipped=duplicates,
            errors=errors,
            error_details=error_details[:20],  # Cap error list to avoid huge responses
        )
