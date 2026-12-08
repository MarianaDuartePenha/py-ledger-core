"""Testes dos casos de uso com repositório in-memory."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from py_ledger_core.application.dto import PostEntryCommand
from py_ledger_core.application.use_cases import GetBalance, PostEntry, ReverseEntry
from py_ledger_core.domain.errors import (
    DuplicateReversalError,
    EntryNotFoundError,
    UnbalancedEntryError,
)
from py_ledger_core.domain.money import Money
from py_ledger_core.domain.transaction import TransactionStatus
from py_ledger_core.infrastructure.in_memory import InMemoryLedgerRepository


def brl(value: str) -> Money:
    return Money(Decimal(value), "BRL")


def test_post_entry_persists_balanced_legs() -> None:
    repository = InMemoryLedgerRepository()
    result = PostEntry(repository).execute(
        PostEntryCommand(
            debits=(brl("120.00"),),
            credits=(brl("120.00"),),
            description="pedido 123",
            occurred_at=datetime(2025, 1, 10, tzinfo=UTC),
        )
    )
    assert result.total == brl("120.00")
    assert result.total_debit == brl("120.00")
    assert len(result.transactions) == 2
    assert len(tuple(repository.iter_transactions())) == 2
    assert len(repository.get_entry(result.entry_id)) == 2


def test_post_entry_rejects_unbalanced() -> None:
    repository = InMemoryLedgerRepository()
    with pytest.raises(UnbalancedEntryError):
        PostEntry(repository).execute(
            PostEntryCommand(debits=(brl("10.00"),), credits=(brl("9.00"),))
        )
    assert tuple(repository.iter_transactions()) == ()


def test_get_balance_empty() -> None:
    view = GetBalance(InMemoryLedgerRepository()).execute("BRL")
    assert view.balance == Money.zero("BRL")
    assert view.transaction_count == 0
    assert view.entry_count == 0


def test_get_balance_counts_and_filters_currency() -> None:
    repository = InMemoryLedgerRepository()
    PostEntry(repository).execute(
        PostEntryCommand(debits=(brl("50.00"),), credits=(brl("50.00"),))
    )
    PostEntry(repository).execute(
        PostEntryCommand(
            debits=(Money(Decimal("10.00"), "USD"),),
            credits=(Money(Decimal("10.00"), "USD"),),
        )
    )
    brl_view = GetBalance(repository).execute("BRL")
    usd_view = GetBalance(repository).execute("USD")
    assert brl_view.transaction_count == 2
    assert brl_view.entry_count == 1
    assert usd_view.transaction_count == 2
    assert usd_view.entry_count == 1
    assert brl_view.balance == Money.zero("BRL")


def test_reverse_entry_marks_original_and_returns_mirror() -> None:
    repository = InMemoryLedgerRepository()
    posted = PostEntry(repository).execute(
        PostEntryCommand(debits=(brl("80.00"),), credits=(brl("80.00"),))
    )
    reversal = ReverseEntry(repository).execute(
        posted.entry_id, reversed_at=datetime(2025, 2, 1, tzinfo=UTC)
    )
    assert reversal.entry_id != posted.entry_id
    assert len(reversal.transactions) == 2
    assert all(item.reversal_of is not None for item in reversal.transactions)
    original = repository.get_entry(posted.entry_id)
    assert all(item.status is TransactionStatus.REVERSED for item in original)
    assert GetBalance(repository).execute().balance == Money.zero()


def test_reverse_twice_is_rejected() -> None:
    repository = InMemoryLedgerRepository()
    posted = PostEntry(repository).execute(
        PostEntryCommand(debits=(brl("10.00"),), credits=(brl("10.00"),))
    )
    ReverseEntry(repository).execute(posted.entry_id)
    with pytest.raises(DuplicateReversalError):
        ReverseEntry(repository).execute(posted.entry_id)


def test_reverse_unknown_entry() -> None:
    with pytest.raises(EntryNotFoundError):
        ReverseEntry(InMemoryLedgerRepository()).execute(uuid4())


def test_command_requires_tuples() -> None:
    with pytest.raises(TypeError):
        PostEntryCommand(debits=[brl("1.00")], credits=(brl("1.00"),))  # type: ignore[arg-type]


def test_in_memory_repository_clear() -> None:
    repository = InMemoryLedgerRepository()
    PostEntry(repository).execute(
        PostEntryCommand(debits=(brl("1.00"),), credits=(brl("1.00"),))
    )
    repository.clear()
    assert tuple(repository.iter_transactions()) == ()
