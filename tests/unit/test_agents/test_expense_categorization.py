import uuid
from datetime import date
from unittest.mock import patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.expense_categorization.tools import CategorizationResult, CategorizationTools
from app.db.models.category import Category
from app.db.models.transaction import Transaction
from app.db.models.user import User
from app.services.categorization_service import CategorizationService


@pytest.fixture
async def test_user(db_session: AsyncSession) -> User:
    user = User(
        id=uuid.uuid4(),
        email="cat-test@example.com",
        hashed_password="hashed_pass",
        full_name="Category Tester",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def category_map(db_session: AsyncSession) -> dict[str, uuid.UUID]:
    cat = Category(
        id=uuid.uuid4(),
        name="Food & Dining",
        slug="food-dining",
        color_hex="#F59E0B",
        icon="🍽️",
        is_system=True,
    )
    db_session.add(cat)
    await db_session.commit()
    await db_session.refresh(cat)
    return {"food-dining": cat.id}


@pytest.fixture
async def uncategorized_transaction(db_session: AsyncSession, test_user: User) -> Transaction:
    tx = Transaction(
        id=uuid.uuid4(),
        user_id=test_user.id,
        amount=24.99,
        currency="USD",
        transaction_date=date(2025, 2, 1),
        raw_description="MCDONALDS STORE 123",
        normalized_description="McDonalds",
        source="csv_upload",
    )
    db_session.add(tx)
    await db_session.commit()
    await db_session.refresh(tx)
    return tx


@pytest.mark.asyncio
async def test_categorization_tools_apply(
    db_session: AsyncSession,
    test_user: User,
    uncategorized_transaction: Transaction,
    category_map: dict[str, uuid.UUID],
):
    """Test that the agent's tool can apply categories to transactions."""
    tools = CategorizationTools(db_session, test_user.id, category_map)
    
    results = [
        CategorizationResult(
            transaction_id=str(uncategorized_transaction.id),
            category_slug="food-dining",
            confidence=0.95
        )
    ]
    
    msg = await tools.apply_categories(results)
    assert "Successfully applied categories to 1" in msg
    
    await db_session.refresh(uncategorized_transaction)
    assert uncategorized_transaction.category_id == category_map["food-dining"]
    assert uncategorized_transaction.classification_method == "llm"
    assert uncategorized_transaction.confidence_score == 0.95


@pytest.mark.asyncio
async def test_categorization_service_rule_match(
    db_session: AsyncSession,
    test_user: User,
    uncategorized_transaction: Transaction,
    category_map: dict[str, uuid.UUID],
):
    """Test the fast-path rule matching in CategorizationService."""
    service = CategorizationService(db_session, test_user.id)
    
    # Mock _get_category_map to avoid setting up all categories in DB
    with patch.object(service, '_get_category_map', return_value=category_map):
        await service.categorize_batch([uncategorized_transaction])
    
    await db_session.refresh(uncategorized_transaction)
    
    # "McDonalds" is in the default rule set mapping to "food-dining"
    assert uncategorized_transaction.category_id == category_map["food-dining"]
    assert uncategorized_transaction.classification_method == "rule"
    assert uncategorized_transaction.confidence_score == 1.0


@pytest.mark.asyncio
async def test_categorization_service_embedding_string(
    db_session: AsyncSession,
    test_user: User,
    category_map: dict[str, uuid.UUID],
):
    """Test that the embedding string properly combines merchant_name and description."""
    service = CategorizationService(db_session, test_user.id)
    
    # Create a transaction that won't match any rules
    tx = Transaction(
        id=uuid.uuid4(),
        user_id=test_user.id,
        amount=10.00,
        currency="USD",
        transaction_date=date(2025, 2, 1),
        raw_description="GENERIC STORE *123",
        merchant_name="Generic Store",
        normalized_description="Generic Store Branch",
        source="csv_upload",
    )
    db_session.add(tx)
    await db_session.commit()
    
    with patch("app.services.categorization_service.VECTOR_AVAILABLE", True), \
         patch("app.services.categorization_service.get_embedding", return_value=[0.1]*1536) as mock_get_embedding, \
         patch.object(service, '_get_category_map', return_value=category_map), \
         patch("app.services.categorization_service.select") as mock_select: # Prevent actual pgvector SQL query
        
        # We catch the exception because mock_select won't return a proper SQLAlchemy result
        # but the exception happens *after* the embedding string is generated
        await service.categorize_batch([tx])
        
    mock_get_embedding.assert_called_once_with("Generic Store Generic Store Branch")
