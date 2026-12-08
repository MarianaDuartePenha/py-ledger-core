"""Agregado ``Ledger`` e funções puras de partidas dobradas.

Convenção de sinal do saldo: ``créditos - débitos``. O significado contábil
(ativo/passivo/receita) depende do plano de contas; o núcleo só garante que
cada lançamento tenha débito total igual ao crédito total.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from py_ledger_core.domain.errors import (
    CurrencyMismatchError,
    DuplicateReversalError,
    EntryNotFoundError,
    InvalidAmountError,
    InvalidEntryError,
    UnbalancedEntryError,
)
from py_ledger_core.domain.money import Money
from py_ledger_core.domain.transaction import EntrySide, Transaction, TransactionStatus


def _now() -> datetime:
    return datetime.now(UTC)


def _normalize_moment(value: datetime | None) -> datetime:
    moment = value if value is not None else _now()
    if moment.tzinfo is None:
        return moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC)


def build_entry(
    *,
    debits: Sequence[Money],
    credits: Sequence[Money],
    entry_id: UUID | None = None,
    description: str = "",
    occurred_at: datetime | None = None,
) -> tuple[Transaction, ...]:
    """Valida e materializa um lançamento balanceado.

    Regras: pelo menos uma perna de cada lado, todas as pernas na mesma moeda,
    valores estritamente positivos e soma dos débitos igual à soma dos créditos.
    """
    if not debits or not credits:
        raise InvalidEntryError("lançamento exige ao menos um débito e um crédito")

    amounts = (*debits, *credits)
    currencies = {money.currency for money in amounts}
    if len(currencies) != 1:
        ordered = sorted(currencies)
        raise CurrencyMismatchError(ordered[0], ordered[-1])

    for money in amounts:
        money.require_positive()

    total_debit = sum((money.amount for money in debits), Decimal("0"))
    total_credit = sum((money.amount for money in credits), Decimal("0"))
    if total_debit != total_credit:
        currency = amounts[0].currency
        raise UnbalancedEntryError(
            f"débito {currency} {total_debit:.2f} != crédito {currency} {total_credit:.2f}"
        )

    moment = _normalize_moment(occurred_at)
    group_id = entry_id if entry_id is not None else uuid4()
    legs: list[Transaction] = []
    for side, side_amounts in ((EntrySide.DEBIT, debits), (EntrySide.CREDIT, credits)):
        for money in side_amounts:
            if money.amount <= 0:  # defensivo: require_positive acima já cobre
                raise InvalidAmountError("perna com valor não positivo")
            legs.append(
                Transaction(
                    id=uuid4(),
                    entry_id=group_id,
                    side=side,
                    amount=money,
                    status=TransactionStatus.POSTED,
                    occurred_at=moment,
                    created_at=moment,
                    description=description,
                )
            )
    return tuple(legs)


def balance_of(transactions: Iterable[Transaction], currency: str = "BRL") -> Money:
    """Soma ``créditos - débitos`` filtrando pela moeda informada."""
    net = Decimal("0")
    for transaction in transactions:
        if transaction.amount.currency != currency:
            continue
        if transaction.side is EntrySide.CREDIT:
            net += transaction.amount.amount
        else:
            net -= transaction.amount.amount
    return Money(net, currency)


@dataclass(slots=True)
class Ledger:
    """Agregado em memória com as invariantes do ledger."""

    _transactions: list[Transaction]

    def __init__(self, transactions: Iterable[Transaction] = ()) -> None:
        self._transactions = list(transactions)
        seen: set[UUID] = set()
        for transaction in self._transactions:
            if transaction.id in seen:
                raise InvalidEntryError(f"transação duplicada: {transaction.id}")
            seen.add(transaction.id)

    def __iter__(self) -> Iterator[Transaction]:
        return iter(tuple(self._transactions))

    def __len__(self) -> int:
        return len(self._transactions)

    @property
    def transactions(self) -> tuple[Transaction, ...]:
        """Visão imutável das transações registradas."""
        return tuple(self._transactions)

    def entry(self, entry_id: UUID) -> tuple[Transaction, ...]:
        """Retorna as pernas de um lançamento ou levanta ``EntryNotFoundError``."""
        legs = tuple(item for item in self._transactions if item.entry_id == entry_id)
        if not legs:
            raise EntryNotFoundError(entry_id)
        return legs

    def post(
        self,
        *,
        debits: Sequence[Money],
        credits: Sequence[Money],
        entry_id: UUID | None = None,
        description: str = "",
        occurred_at: datetime | None = None,
    ) -> tuple[Transaction, ...]:
        """Adiciona um lançamento balanceado ao agregado."""
        legs = build_entry(
            debits=debits,
            credits=credits,
            entry_id=entry_id,
            description=description,
            occurred_at=occurred_at,
        )
        self._transactions.extend(legs)
        return legs

    def reverse(
        self, entry_id: UUID, *, reversed_at: datetime | None = None
    ) -> tuple[Transaction, ...]:
        """Estorna um lançamento exatamente uma vez."""
        original = self.entry(entry_id)
        if any(item.status is TransactionStatus.REVERSED for item in original):
            raise DuplicateReversalError(entry_id)

        original_ids = {item.id for item in original}
        if any(item.reversal_of in original_ids for item in self._transactions):
            raise DuplicateReversalError(entry_id)

        moment = _normalize_moment(reversed_at)
        reversal_entry_id = uuid4()
        reversals = tuple(
            item.mirror_for_reversal(reversal_entry_id=reversal_entry_id, reversed_at=moment)
            for item in original
        )
        self._transactions = [
            item.with_status(TransactionStatus.REVERSED) if item.id in original_ids else item
            for item in self._transactions
        ]
        self._transactions.extend(reversals)
        return reversals

    def is_reversed(self, entry_id: UUID) -> bool:
        """Informa se o lançamento já foi estornado."""
        return any(
            item.status is TransactionStatus.REVERSED for item in self.entry(entry_id)
        )

    def balance(self, currency: str = "BRL") -> Money:
        """Saldo líquido (créditos - débitos) na moeda informada."""
        return balance_of(self._transactions, currency)
