"""Portas (interfaces) implementadas pela infraestrutura."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from typing import Protocol
from uuid import UUID

from py_ledger_core.domain.transaction import Transaction


class LedgerRepository(Protocol):
    """Persistência de pernas do ledger.

    A porta é intencionalmente pequena: a aplicação não conhece SQL, arquivo
    nem tabela. A implementação deve ser atômica em ``record_reversal``.
    """

    def add(self, transactions: Sequence[Transaction]) -> None:
        """Persiste um conjunto de pernas já validado."""

    def get_entry(self, entry_id: UUID) -> Sequence[Transaction]:
        """Retorna as pernas de um lançamento (sequência vazia se não existir)."""

    def iter_transactions(self) -> Iterator[Transaction]:
        """Itera sobre todas as pernas registradas."""

    def record_reversal(
        self, original_ids: Sequence[UUID], reversals: Sequence[Transaction]
    ) -> None:
        """Marca as pernas originais como estornadas e grava o espelho, atomicamente."""
