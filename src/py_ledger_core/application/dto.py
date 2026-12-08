"""DTOs de entrada e saída dos casos de uso."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from py_ledger_core.domain.money import Money
from py_ledger_core.domain.transaction import EntrySide, Transaction


@dataclass(frozen=True, slots=True)
class PostEntryCommand:
    """Comando para registrar um lançamento balanceado."""

    debits: tuple[Money, ...]
    credits: tuple[Money, ...]
    description: str = ""
    occurred_at: datetime | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.debits, tuple) or not isinstance(self.credits, tuple):
            raise TypeError("debits e credits devem ser tuplas de Money")


@dataclass(frozen=True, slots=True)
class PostedEntry:
    """Resultado de um lançamento (post ou estorno)."""

    entry_id: UUID
    transactions: tuple[Transaction, ...]
    total: Money
    description: str

    @property
    def total_debit(self) -> Money:
        """Soma dos débitos do lançamento."""
        return Money(
            sum(
                (
                    item.amount.amount
                    for item in self.transactions
                    if item.side is EntrySide.DEBIT
                ),
                Decimal("0"),
            ),
            self.total.currency,
        )


@dataclass(frozen=True, slots=True)
class BalanceView:
    """Saldo consolidado por moeda."""

    currency: str
    balance: Money
    transaction_count: int
    entry_count: int
