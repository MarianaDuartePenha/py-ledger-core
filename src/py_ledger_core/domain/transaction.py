"""Entidade ``Transaction``: uma perna de lançamento contábil."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from py_ledger_core.domain.errors import InvalidAmountError, ValidationError
from py_ledger_core.domain.money import Money

MAX_DESCRIPTION_LENGTH = 280

# Descrições são texto livre e o único vetor de PII do ledger. O domínio
# recusa e-mail, CPF e sequências com cara de cartão por design (LGPD).
_PII_PATTERNS = (
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"),
    re.compile(r"\b(?:\d[ -]?){13,19}\b"),
)


class EntrySide(StrEnum):
    """Lado da partida dobrada."""

    DEBIT = "debit"
    CREDIT = "credit"

    @property
    def opposite(self) -> EntrySide:
        """Lado que zera esta perna em um estorno."""
        return EntrySide.CREDIT if self is EntrySide.DEBIT else EntrySide.DEBIT


class TransactionStatus(StrEnum):
    """Ciclo de vida de uma perna."""

    POSTED = "posted"
    REVERSED = "reversed"


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


@dataclass(frozen=True, slots=True)
class Transaction:
    """Perna de um lançamento de partidas dobradas.

    ``entry_id`` agrupa as pernas que formam um lançamento balanceado. ``id``
    identifica a perna individualmente. ``reversal_of`` aponta para a perna
    original quando esta transação é um estorno.
    """

    id: UUID
    entry_id: UUID
    side: EntrySide
    amount: Money
    status: TransactionStatus
    occurred_at: datetime
    created_at: datetime
    description: str = ""
    reversal_of: UUID | None = None

    def __post_init__(self) -> None:
        if self.amount.amount <= 0:
            raise InvalidAmountError(f"valor da perna deve ser positivo: {self.amount}")
        if len(self.description) > MAX_DESCRIPTION_LENGTH:
            raise ValidationError("descrição excede 280 caracteres")
        if any(pattern.search(self.description) for pattern in _PII_PATTERNS):
            raise ValidationError("descrição não pode conter e-mail, CPF ou cartão")
        object.__setattr__(self, "occurred_at", _as_utc(self.occurred_at))
        object.__setattr__(self, "created_at", _as_utc(self.created_at))

    def with_status(self, status: TransactionStatus) -> Transaction:
        """Cópia imutável com novo status."""
        return replace(self, status=status)

    def mirror_for_reversal(self, *, reversal_entry_id: UUID, reversed_at: datetime) -> Transaction:
        """Cria a perna espelhada que anula esta, preservando a trilha de auditoria."""
        return replace(
            self,
            id=uuid4(),
            entry_id=reversal_entry_id,
            side=self.side.opposite,
            status=TransactionStatus.POSTED,
            occurred_at=reversed_at,
            created_at=reversed_at,
            description=f"Estorno: {self.description}"[:MAX_DESCRIPTION_LENGTH],
            reversal_of=self.id,
        )

    def as_dict(self) -> dict[str, Any]:
        """Serialização estável para export e logs internos (sem PII)."""
        return {
            "id": str(self.id),
            "entry_id": str(self.entry_id),
            "side": self.side.value,
            "amount": f"{self.amount.amount:.2f}",
            "currency": self.amount.currency,
            "status": self.status.value,
            "occurred_at": self.occurred_at.isoformat(),
            "created_at": self.created_at.isoformat(),
            "description": self.description,
            "reversal_of": str(self.reversal_of) if self.reversal_of else None,
        }
