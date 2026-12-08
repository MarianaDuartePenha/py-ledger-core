"""Testes da entidade Transaction."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from py_ledger_core.domain.errors import InvalidAmountError, ValidationError
from py_ledger_core.domain.money import Money
from py_ledger_core.domain.transaction import (
    EntrySide,
    Transaction,
    TransactionStatus,
)


def _transaction(**overrides: object) -> Transaction:
    defaults: dict[str, object] = {
        "id": uuid4(),
        "entry_id": uuid4(),
        "side": EntrySide.DEBIT,
        "amount": Money(Decimal("10.00"), "BRL"),
        "status": TransactionStatus.POSTED,
        "occurred_at": datetime(2025, 1, 1, tzinfo=UTC),
        "created_at": datetime(2025, 1, 1, tzinfo=UTC),
        "description": "venda",
    }
    defaults.update(overrides)
    return Transaction(**defaults)  # type: ignore[arg-type]


def test_side_opposite() -> None:
    assert EntrySide.DEBIT.opposite is EntrySide.CREDIT
    assert EntrySide.CREDIT.opposite is EntrySide.DEBIT


def test_rejects_non_positive_amount() -> None:
    with pytest.raises(InvalidAmountError):
        _transaction(amount=Money.zero())


def test_rejects_long_description() -> None:
    with pytest.raises(ValidationError):
        _transaction(description="x" * 281)


@pytest.mark.parametrize(
    "description",
    [
        "cliente maria@loja01.example",
        "cpf 123.456.789-01",
        "cartao 4111 1111 1111 1111",
    ],
)
def test_rejects_pii_in_description(description: str) -> None:
    with pytest.raises(ValidationError, match=r"e-mail"):
        _transaction(description=description)


def test_naive_datetimes_are_normalized() -> None:
    transaction = _transaction(
        occurred_at=datetime(2025, 1, 1, 12, 0),
        created_at=datetime(2025, 1, 1, 12, 0),
    )
    assert transaction.occurred_at.tzinfo is UTC
    assert transaction.created_at.tzinfo is UTC


def test_with_status() -> None:
    transaction = _transaction()
    reversed_leg = transaction.with_status(TransactionStatus.REVERSED)
    assert reversed_leg.status is TransactionStatus.REVERSED
    assert reversed_leg.id == transaction.id
    assert transaction.status is TransactionStatus.POSTED


def test_mirror_for_reversal() -> None:
    transaction = _transaction()
    moment = datetime(2025, 2, 1, tzinfo=UTC)
    reversal_entry = uuid4()
    mirror = transaction.mirror_for_reversal(
        reversal_entry_id=reversal_entry, reversed_at=moment
    )
    assert mirror.id != transaction.id
    assert mirror.entry_id == reversal_entry
    assert mirror.side is EntrySide.CREDIT
    assert mirror.status is TransactionStatus.POSTED
    assert mirror.reversal_of == transaction.id
    assert mirror.description.startswith("Estorno:")
    assert mirror.occurred_at == moment


def test_as_dict_is_serializable() -> None:
    transaction = _transaction()
    payload = transaction.as_dict()
    assert payload["amount"] == "10.00"
    assert payload["currency"] == "BRL"
    assert payload["side"] == "debit"
    assert payload["status"] == "posted"
    assert payload["reversal_of"] is None
