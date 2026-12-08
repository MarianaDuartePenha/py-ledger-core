"""Testes de integração do repositório SQLite."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from py_ledger_core.application.dto import PostEntryCommand
from py_ledger_core.application.use_cases import PostEntry, ReverseEntry
from py_ledger_core.domain.ledger import build_entry
from py_ledger_core.domain.money import Money
from py_ledger_core.domain.transaction import TransactionStatus
from py_ledger_core.infrastructure.sqlite_repository import SqliteLedgerRepository


def brl(value: str) -> Money:
    return Money(Decimal(value), "BRL")


def test_persists_across_reopen(tmp_path: Path) -> None:
    database = tmp_path / "nested" / "ledger.db"
    with SqliteLedgerRepository(database) as repository:
        posted = PostEntry(repository).execute(
            PostEntryCommand(
                debits=(brl("42.10"),),
                credits=(brl("42.10"),),
                description="pedido persistido",
                occurred_at=datetime(2025, 1, 2, tzinfo=UTC),
            )
        )
        entry_id = posted.entry_id

    assert database.exists()
    with SqliteLedgerRepository(database) as reopened:
        rows = tuple(reopened.iter_transactions())
        assert len(rows) == 2
        assert {row.side.value for row in rows} == {"debit", "credit"}
        assert reopened.get_entry(entry_id) == rows


def test_get_entry_unknown_returns_empty(tmp_path: Path) -> None:
    with SqliteLedgerRepository(tmp_path / "ledger.db") as repository:
        assert repository.get_entry(uuid4()) == ()


def test_reversal_is_persisted_and_atomic(tmp_path: Path) -> None:
    database = tmp_path / "ledger.db"
    with SqliteLedgerRepository(database) as repository:
        posted = PostEntry(repository).execute(
            PostEntryCommand(debits=(brl("15.00"),), credits=(brl("15.00"),))
        )
        reversal = ReverseEntry(repository).execute(posted.entry_id)
        originals = repository.get_entry(posted.entry_id)
        mirrors = repository.get_entry(reversal.entry_id)
        assert all(item.status is TransactionStatus.REVERSED for item in originals)
        assert all(item.reversal_of is not None for item in mirrors)

    with SqliteLedgerRepository(database) as reopened:
        assert all(
            item.status is TransactionStatus.REVERSED
            for item in reopened.get_entry(posted.entry_id)
        )
        assert len(tuple(reopened.get_entry(reversal.entry_id))) == 2


def test_description_is_parameterized(tmp_path: Path) -> None:
    malicious = "'); DROP TABLE ledger_transactions; --"
    with SqliteLedgerRepository(tmp_path / "ledger.db") as repository:
        legs = build_entry(
            debits=[brl("1.00")],
            credits=[brl("1.00")],
            description=malicious,
        )
        repository.add(legs)
        rows = tuple(repository.iter_transactions())
        assert rows[0].description == malicious
        # A tabela continua existindo e aceitando escrita.
        repository.add(
            build_entry(debits=[brl("2.00")], credits=[brl("2.00")])
        )
        assert len(tuple(repository.iter_transactions())) == 4


def test_amount_precision_round_trips(tmp_path: Path) -> None:
    with SqliteLedgerRepository(tmp_path / "ledger.db") as repository:
        legs = build_entry(debits=[brl("0.01")], credits=[brl("0.01")])
        repository.add(legs)
        row = next(iter(repository.iter_transactions()))
        assert row.amount == brl("0.01")
        assert row.amount.amount == Decimal("0.01")


def test_closed_repository_raises(tmp_path: Path) -> None:
    repository = SqliteLedgerRepository(tmp_path / "ledger.db")
    legs = build_entry(debits=[brl("1.00")], credits=[brl("1.00")])
    repository.close()
    with pytest.raises(RuntimeError):
        repository.add(legs)
    with pytest.raises(RuntimeError):
        repository.get_entry(uuid4())
    with pytest.raises(RuntimeError):
        next(repository.iter_transactions())
    with pytest.raises(RuntimeError):
        repository.record_reversal((legs[0].id,), ())


def test_in_memory_database() -> None:
    with SqliteLedgerRepository(":memory:") as repository:
        posted = PostEntry(repository).execute(
            PostEntryCommand(debits=(brl("3.00"),), credits=(brl("3.00"),))
        )
        assert len(tuple(repository.iter_transactions())) == 2
        assert posted.total == brl("3.00")
