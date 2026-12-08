"""Testes do agregado Ledger e das invariantes de partidas dobradas."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from py_ledger_core.domain.errors import (
    CurrencyMismatchError,
    DuplicateReversalError,
    EntryNotFoundError,
    InvalidAmountError,
    InvalidEntryError,
    UnbalancedEntryError,
)
from py_ledger_core.domain.ledger import Ledger, balance_of, build_entry
from py_ledger_core.domain.money import Money
from py_ledger_core.domain.transaction import EntrySide, TransactionStatus


def brl(value: str) -> Money:
    return Money(Decimal(value), "BRL")


def test_post_balanced_entry() -> None:
    ledger = Ledger()
    legs = ledger.post(debits=[brl("100.00")], credits=[brl("100.00")], description="venda")
    assert len(ledger) == 2
    assert {leg.side for leg in legs} == {EntrySide.DEBIT, EntrySide.CREDIT}
    assert len({leg.entry_id for leg in legs}) == 1
    assert ledger.balance() == Money.zero()
    assert [item.description for item in ledger] == ["venda", "venda"]


def test_multiple_legs_must_balance() -> None:
    ledger = Ledger()
    ledger.post(
        debits=[brl("60.00"), brl("40.00")],
        credits=[brl("70.00"), brl("30.00")],
    )
    assert len(ledger) == 4


def test_unbalanced_entry_is_rejected() -> None:
    ledger = Ledger()
    with pytest.raises(
        UnbalancedEntryError, match=r"débito BRL 100\.00 != crédito BRL 90\.00"
    ):
        ledger.post(debits=[brl("100.00")], credits=[brl("90.00")])
    assert len(ledger) == 0


def test_empty_side_is_rejected() -> None:
    with pytest.raises(InvalidEntryError):
        build_entry(debits=[], credits=[brl("1.00")])
    with pytest.raises(InvalidEntryError):
        build_entry(debits=[brl("1.00")], credits=[])


def test_currency_mismatch_is_rejected() -> None:
    with pytest.raises(CurrencyMismatchError):
        build_entry(
            debits=[brl("100.00")],
            credits=[Money(Decimal("100.00"), "USD")],
        )


def test_zero_and_negative_legs_are_rejected() -> None:
    with pytest.raises(InvalidAmountError):
        build_entry(debits=[brl("0.00")], credits=[brl("0.00")])
    with pytest.raises(InvalidAmountError):
        build_entry(debits=[brl("-1.00")], credits=[brl("-1.00")])


def test_balance_is_credits_minus_debits_per_currency() -> None:
    ledger = Ledger()
    ledger.post(debits=[brl("150.00")], credits=[brl("150.00")])
    ledger.post(
        debits=[Money(Decimal("30.00"), "USD")],
        credits=[Money(Decimal("30.00"), "USD")],
    )
    assert ledger.balance("BRL") == Money.zero("BRL")
    assert ledger.balance("USD") == Money.zero("USD")
    assert ledger.balance("EUR") == Money.zero("EUR")

    imbalance = Ledger()
    imbalance.post(debits=[brl("10.00")], credits=[brl("4.00"), brl("6.00")])
    # O saldo global é zero, mas um recorte de uma perna específica não é o
    # objetivo do agregado: ele só valida o lançamento como um todo.
    assert imbalance.balance() == Money.zero()


def test_balance_of_filters_currency() -> None:
    transactions = build_entry(
        debits=[brl("10.00")], credits=[brl("10.00")]
    )
    assert balance_of(transactions, "BRL") == Money.zero()
    assert balance_of(transactions, "USD") == Money.zero("USD")


def test_reverse_once_and_duplicate() -> None:
    ledger = Ledger()
    legs = ledger.post(debits=[brl("25.00")], credits=[brl("25.00")])
    entry_id = legs[0].entry_id

    reversals = ledger.reverse(entry_id, reversed_at=datetime(2025, 2, 1, tzinfo=UTC))
    assert len(reversals) == 2
    assert ledger.is_reversed(entry_id)
    assert all(item.status is TransactionStatus.REVERSED for item in ledger.entry(entry_id))
    assert ledger.balance() == Money.zero()

    with pytest.raises(DuplicateReversalError):
        ledger.reverse(entry_id)


def test_reverse_unknown_entry() -> None:
    ledger = Ledger()
    with pytest.raises(EntryNotFoundError):
        ledger.reverse(uuid4())


def test_manual_reversal_blocks_duplicate() -> None:
    ledger = Ledger()
    legs = ledger.post(debits=[brl("5.00")], credits=[brl("5.00")])
    entry_id = legs[0].entry_id
    original = ledger.entry(entry_id)
    manual = tuple(
        item.mirror_for_reversal(
            reversal_entry_id=uuid4(), reversed_at=datetime(2025, 3, 1, tzinfo=UTC)
        )
        for item in original
    )
    # Simula um repositório que gravou o espelho sem marcar os originais.
    ledger._transactions.extend(manual)
    with pytest.raises(DuplicateReversalError):
        ledger.reverse(entry_id)


def test_entry_not_found() -> None:
    ledger = Ledger()
    missing = uuid4()
    with pytest.raises(EntryNotFoundError, match=str(missing)):
        ledger.entry(missing)


def test_constructor_rejects_duplicate_ids() -> None:
    legs = build_entry(debits=[brl("1.00")], credits=[brl("1.00")])
    with pytest.raises(InvalidEntryError):
        Ledger([legs[0], legs[0]])


def test_transactions_view_is_immutable_snapshot() -> None:
    ledger = Ledger()
    ledger.post(debits=[brl("1.00")], credits=[brl("1.00")])
    snapshot = ledger.transactions
    assert len(snapshot) == 2
    assert isinstance(snapshot, tuple)
    assert len(tuple(ledger)) == 2


def test_naive_occurred_at_is_normalized() -> None:
    ledger = Ledger()
    legs = ledger.post(
        debits=[brl("1.00")],
        credits=[brl("1.00")],
        occurred_at=datetime(2025, 1, 1, 10, 0),
    )
    assert legs[0].occurred_at.tzinfo is UTC
