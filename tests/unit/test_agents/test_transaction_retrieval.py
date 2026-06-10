import uuid
from datetime import date

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.transaction_retrieval.tools import TransactionRetrievalTools
from app.db.models.transaction import Transaction
from app.db.models.user import User


@pytest.fixture
async def test_user(db_session: AsyncSession) -> User:
    """Create a test user for agent tools to use."""
    user = User(
        id=uuid.uuid4(),
        email="agent-test@example.com",
        hashed_password="hashed_pass",
        full_name="Agent Tester",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def raw_transaction(db_session: AsyncSession, test_user: User) -> Transaction:
    """Create a raw, unnormalized transaction."""
    tx = Transaction(
        id=uuid.uuid4(),
        user_id=test_user.id,
        amount=50.00,
        currency="USD",
        transaction_date=date(2025, 1, 15),
        raw_description="AMZN MKTP US*12345",
        source="csv_upload",
    )
    db_session.add(tx)
    await db_session.commit()
    await db_session.refresh(tx)
    return tx


@pytest.mark.asyncio
async def test_get_raw_transactions(
    db_session: AsyncSession, test_user: User, raw_transaction: Transaction
):
    """Test that the agent's tool can fetch unnormalized transactions."""
    tools = TransactionRetrievalTools(db_session, test_user.id)
    
    # Fetch across a wide date range
    transactions = await tools.get_raw_transactions(
        start_date="2025-01-01", end_date="2025-01-31"
    )
    
    assert len(transactions) == 1
    assert transactions[0]["id"] == str(raw_transaction.id)
    assert transactions[0]["raw_description"] == "AMZN MKTP US*12345"


@pytest.mark.asyncio
async def test_update_normalized_descriptions(
    db_session: AsyncSession, test_user: User, raw_transaction: Transaction
):
    """Test that the agent's tool successfully updates the DB with normalized data."""
    tools = TransactionRetrievalTools(db_session, test_user.id)
    
    # Simulate LLM response
    updates = [
        {
            "id": str(raw_transaction.id),
            "normalized_description": "Amazon Purchase",
            "merchant_name": "Amazon",
        }
    ]
    
    result_msg = await tools.update_normalized_descriptions(updates)
    assert "Successfully updated 1" in result_msg
    
    # Verify in DB
    await db_session.refresh(raw_transaction)
    assert raw_transaction.merchant_name == "Amazon"
    assert raw_transaction.normalized_description == "Amazon Purchase"
