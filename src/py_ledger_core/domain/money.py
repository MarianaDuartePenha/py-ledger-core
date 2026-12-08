"""Objeto de valor monetário baseado em :class:`decimal.Decimal`.

Regras:

* nunca usar ``float`` para dinheiro;
* a quantia é normalizada para duas casas decimais com ``ROUND_HALF_UP``;
* o código da moeda é ISO-4217 (três letras maiúsculas);
* operações aritméticas exigem a mesma moeda.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from py_ledger_core.domain.errors import (
    CurrencyMismatchError,
    InvalidAmountError,
    InvalidCurrencyError,
)

_CENT = Decimal("0.01")
_CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")


@dataclass(frozen=True, slots=True)
class Money:
    """Quantia + moeda, imutável e segura para dinheiro.

    ``Money`` aceita valores negativos porque o saldo de uma conta pode ser
    negativo. Valores de lançamento, porém, precisam ser estritamente
    positivos e são validados por :meth:`require_positive`.
    """

    amount: Decimal
    currency: str

    def __post_init__(self) -> None:
        if not isinstance(self.amount, Decimal):
            raise InvalidAmountError("amount deve ser decimal.Decimal, nunca float")
        if not self.amount.is_finite():
            raise InvalidAmountError("amount deve ser finito")
        currency = self.currency.strip().upper()
        if not _CURRENCY_PATTERN.fullmatch(currency):
            raise InvalidCurrencyError(f"moeda inválida: {self.currency!r}")
        object.__setattr__(self, "amount", self.amount.quantize(_CENT, rounding=ROUND_HALF_UP))
        object.__setattr__(self, "currency", currency)

    @classmethod
    def zero(cls, currency: str = "BRL") -> Money:
        """Retorna o zero da moeda informada."""
        return cls(Decimal("0"), currency)

    @classmethod
    def parse(cls, raw: str, currency: str = "BRL") -> Money:
        """Converte texto em ``Money``; aceita ``10.50`` ou ``BRL:10.50``."""
        text = raw.strip()
        if ":" in text:
            currency, text = text.split(":", 1)
        try:
            amount = Decimal(text)
        except InvalidOperation as exc:
            raise InvalidAmountError(f"valor não numérico: {raw!r}") from exc
        return cls(amount, currency)

    def _ensure_same_currency(self, other: Money) -> None:
        if self.currency != other.currency:
            raise CurrencyMismatchError(self.currency, other.currency)

    def __add__(self, other: object) -> Money:
        if not isinstance(other, Money):
            return NotImplemented
        self._ensure_same_currency(other)
        return Money(self.amount + other.amount, self.currency)

    def __sub__(self, other: object) -> Money:
        if not isinstance(other, Money):
            return NotImplemented
        self._ensure_same_currency(other)
        return Money(self.amount - other.amount, self.currency)

    def __neg__(self) -> Money:
        return Money(-self.amount, self.currency)

    def __abs__(self) -> Money:
        return Money(abs(self.amount), self.currency)

    def __mul__(self, factor: int | Decimal) -> Money:
        if isinstance(factor, bool) or not isinstance(factor, (int, Decimal)):
            return NotImplemented
        if isinstance(factor, Decimal) and not factor.is_finite():
            raise InvalidAmountError("fator deve ser finito")
        return Money(self.amount * Decimal(factor), self.currency)

    __rmul__ = __mul__

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        self._ensure_same_currency(other)
        return self.amount < other.amount

    def __le__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        self._ensure_same_currency(other)
        return self.amount <= other.amount

    def __gt__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        self._ensure_same_currency(other)
        return self.amount > other.amount

    def __ge__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        self._ensure_same_currency(other)
        return self.amount >= other.amount

    @property
    def is_zero(self) -> bool:
        """Indica se a quantia é exatamente zero."""
        return self.amount == 0

    def require_positive(self) -> Money:
        """Garante valor estritamente positivo para uso em pernas de lançamento."""
        if self.amount <= 0:
            raise InvalidAmountError(f"valor deve ser positivo: {self}")
        return self

    def as_dict(self) -> dict[str, Any]:
        """Representação serializável (sem perder precisão)."""
        return {"amount": f"{self.amount:.2f}", "currency": self.currency}

    def __str__(self) -> str:
        return f"{self.currency} {self.amount:,.2f}"
