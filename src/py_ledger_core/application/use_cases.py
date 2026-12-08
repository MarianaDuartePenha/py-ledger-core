"""Casos de uso do ledger (orquestração pura, sem I/O)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from py_ledger_core.application.dto import BalanceView, PostedEntry, PostEntryCommand
from py_ledger_core.application.ports import LedgerRepository
from py_ledger_core.domain.errors import (
    DuplicateReversalError,
    EntryNotFoundError,
)
from py_ledger_core.domain.ledger import balance_of, build_entry
from py_ledger_core.domain.money import Money
from py_ledger_core.domain.transaction import TransactionStatus


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class PostEntry:
    """Registra um lançamento de partidas dobradas."""

    repository: LedgerRepository

    def execute(self, command: PostEntryCommand) -> PostedEntry:
        legs = build_entry(
            debits=command.debits,
            credits=command.credits,
            description=command.description,
            occurred_at=command.occurred_at,
        )
        self.repository.add(legs)
        total = sum(
            (money.amount for money in command.debits), Decimal("0")
        )
        currency = command.debits[0].currency
        return PostedEntry(
            entry_id=legs[0].entry_id,
            transactions=legs,
            total=Money(total, currency),
            description=command.description,
        )


@dataclass(frozen=True, slots=True)
class GetBalance:
    """Consolida o saldo da moeda informada."""

    repository: LedgerRepository

    def execute(self, currency: str = "BRL") -> BalanceView:
        transactions = tuple(self.repository.iter_transactions())
        balance = balance_of(transactions, currency)
        relevant = [item for item in transactions if item.amount.currency == currency]
        return BalanceView(
            currency=currency,
            balance=balance,
            transaction_count=len(relevant),
            entry_count=len({item.entry_id for item in relevant}),
        )


@dataclass(frozen=True, slots=True)
class ReverseEntry:
    """Estorna um lançamento exatamente uma vez."""

    repository: LedgerRepository

    def execute(self, entry_id: UUID, *, reversed_at: datetime | None = None) -> PostedEntry:
        original = tuple(self.repository.get_entry(entry_id))
        if not original:
            raise EntryNotFoundError(entry_id)
        if any(item.status is TransactionStatus.REVERSED for item in original):
            raise DuplicateReversalError(entry_id)

        moment = reversed_at or _now()
        reversal_entry_id = uuid4()
        reversals = tuple(
            item.mirror_for_reversal(reversal_entry_id=reversal_entry_id, reversed_at=moment)
            for item in original
        )
        self.repository.record_reversal(tuple(item.id for item in original), reversals)
        total = sum((item.amount.amount for item in reversals), Decimal("0"))
        return PostedEntry(
            entry_id=reversal_entry_id,
            transactions=reversals,
            total=Money(total, reversals[0].amount.currency),
            description=f"Estorno de {entry_id}",
        )
