"""Repositório SQLite com SQL parametrizado e contexto transacional.

Os valores monetários são gravados como ``TEXT`` com duas casas decimais para
não perder precisão (SQLite não tem ``NUMERIC`` decimal real). O ``str`` de
``Decimal`` é preservado na leitura.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator, Sequence
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from types import TracebackType
from uuid import UUID

from py_ledger_core.domain.money import Money
from py_ledger_core.domain.transaction import EntrySide, Transaction, TransactionStatus

_SCHEMA = """
CREATE TABLE IF NOT EXISTS ledger_transactions (
    id          TEXT PRIMARY KEY,
    entry_id    TEXT NOT NULL,
    side        TEXT NOT NULL CHECK (side IN ('debit', 'credit')),
    amount      TEXT NOT NULL,
    currency    TEXT NOT NULL,
    status      TEXT NOT NULL CHECK (status IN ('posted', 'reversed')),
    occurred_at TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    reversal_of TEXT REFERENCES ledger_transactions(id)
);
CREATE INDEX IF NOT EXISTS idx_ledger_transactions_entry
    ON ledger_transactions (entry_id);
CREATE INDEX IF NOT EXISTS idx_ledger_transactions_reversal
    ON ledger_transactions (reversal_of);
"""

_INSERT = """
INSERT INTO ledger_transactions (
    id, entry_id, side, amount, currency, status,
    occurred_at, created_at, description, reversal_of
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_SELECT = """
SELECT id, entry_id, side, amount, currency, status,
       occurred_at, created_at, description, reversal_of
FROM ledger_transactions
"""


def _row_to_transaction(row: sqlite3.Row) -> Transaction:
    return Transaction(
        id=UUID(row["id"]),
        entry_id=UUID(row["entry_id"]),
        side=EntrySide(row["side"]),
        amount=Money(Decimal(row["amount"]), row["currency"]),
        status=TransactionStatus(row["status"]),
        occurred_at=datetime.fromisoformat(row["occurred_at"]),
        created_at=datetime.fromisoformat(row["created_at"]),
        description=row["description"],
        reversal_of=UUID(row["reversal_of"]) if row["reversal_of"] else None,
    )


def _row_values(transaction: Transaction) -> tuple[object, ...]:
    return (
        str(transaction.id),
        str(transaction.entry_id),
        transaction.side.value,
        f"{transaction.amount.amount:.2f}",
        transaction.amount.currency,
        transaction.status.value,
        transaction.occurred_at.isoformat(),
        transaction.created_at.isoformat(),
        transaction.description,
        str(transaction.reversal_of) if transaction.reversal_of else None,
    )


class SqliteLedgerRepository:
    """Persistência durável em SQLite (stdlib), com escrita em transação."""

    def __init__(self, database: str | Path = ":memory:") -> None:
        self._database = str(database)
        if self._database != ":memory:":
            Path(self._database).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
        self._connection: sqlite3.Connection | None = sqlite3.connect(self._database, timeout=5.0)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.executescript(_SCHEMA)

    def __enter__(self) -> SqliteLedgerRepository:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        """Fecha a conexão (idempotente)."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def _ensure_open(self) -> sqlite3.Connection:
        if self._connection is None:
            raise RuntimeError("repositório SQLite já foi fechado")
        return self._connection

    def add(self, transactions: Sequence[Transaction]) -> None:
        connection = self._ensure_open()
        with connection:
            connection.executemany(_INSERT, [_row_values(item) for item in transactions])

    def get_entry(self, entry_id: UUID) -> Sequence[Transaction]:
        connection = self._ensure_open()
        cursor = connection.execute(
            _SELECT + " WHERE entry_id = ? ORDER BY created_at, id", (str(entry_id),)
        )
        return tuple(_row_to_transaction(row) for row in cursor.fetchall())

    def iter_transactions(self) -> Iterator[Transaction]:
        connection = self._ensure_open()
        cursor = connection.execute(_SELECT + " ORDER BY created_at, id")
        return (_row_to_transaction(row) for row in cursor)

    def record_reversal(
        self, original_ids: Sequence[UUID], reversals: Sequence[Transaction]
    ) -> None:
        connection = self._ensure_open()
        with connection:
            connection.executemany(
                "UPDATE ledger_transactions SET status = ? WHERE id = ?",
                [(TransactionStatus.REVERSED.value, str(item)) for item in original_ids],
            )
            connection.executemany(_INSERT, [_row_values(item) for item in reversals])
