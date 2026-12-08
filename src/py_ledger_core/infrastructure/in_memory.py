"""Repositório in-memory, útil para testes e para a CLI efêmera."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import replace
from uuid import UUID

from py_ledger_core.domain.transaction import Transaction, TransactionStatus


class InMemoryLedgerRepository:
    """Implementação simples e determinística da porta ``LedgerRepository``."""

    def __init__(self) -> None:
        self._transactions: list[Transaction] = []

    def add(self, transactions: Sequence[Transaction]) -> None:
        self._transactions.extend(transactions)

    def get_entry(self, entry_id: UUID) -> Sequence[Transaction]:
        return tuple(item for item in self._transactions if item.entry_id == entry_id)

    def iter_transactions(self) -> Iterator[Transaction]:
        return iter(tuple(self._transactions))

    def record_reversal(
        self, original_ids: Sequence[UUID], reversals: Sequence[Transaction]
    ) -> None:
        marked = set(original_ids)
        self._transactions = [
            replace(item, status=TransactionStatus.REVERSED) if item.id in marked else item
            for item in self._transactions
        ]
        self._transactions.extend(reversals)

    def clear(self) -> None:
        """Remove tudo (conveniência para testes e demos)."""
        self._transactions.clear()
