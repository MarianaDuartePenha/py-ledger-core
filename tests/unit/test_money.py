"""Testes do objeto de valor Money."""

from __future__ import annotations

from decimal import Decimal

import pytest

from py_ledger_core.domain.errors import (
    CurrencyMismatchError,
    InvalidAmountError,
    InvalidCurrencyError,
)
from py_ledger_core.domain.money import Money


def test_quantizes_half_up_to_two_places() -> None:
    assert Money(Decimal("1.005"), "BRL").amount == Decimal("1.01")
    assert Money(Decimal("1.004"), "BRL").amount == Decimal("1.00")


def test_currency_is_normalized_to_uppercase() -> None:
    assert Money(Decimal("1"), "brl").currency == "BRL"


@pytest.mark.parametrize("currency", ["BR", "BRLX", "1RL", ""])
def test_rejects_invalid_currency(currency: str) -> None:
    with pytest.raises(InvalidCurrencyError):
        Money(Decimal("1"), currency)


def test_rejects_float() -> None:
    with pytest.raises(InvalidAmountError):
        Money(1.5, "BRL")  # type: ignore[arg-type]


def test_rejects_non_finite() -> None:
    with pytest.raises(InvalidAmountError):
        Money(Decimal("NaN"), "BRL")
    with pytest.raises(InvalidAmountError):
        Money(Decimal("Infinity"), "BRL")


def test_zero_and_parse() -> None:
    assert Money.zero("usd") == Money(Decimal("0.00"), "USD")
    assert Money.parse("10.5") == Money(Decimal("10.50"), "BRL")
    assert Money.parse("USD:7") == Money(Decimal("7.00"), "USD")


def test_parse_rejects_garbage() -> None:
    with pytest.raises(InvalidAmountError):
        Money.parse("dez reais")


def test_add_and_subtract_same_currency() -> None:
    total = Money(Decimal("10.10"), "BRL") + Money(Decimal("0.20"), "BRL")
    assert total == Money(Decimal("10.30"), "BRL")
    assert total - Money(Decimal("0.30"), "BRL") == Money(Decimal("10.00"), "BRL")


def test_add_currency_mismatch() -> None:
    with pytest.raises(CurrencyMismatchError):
        Money(Decimal("1"), "BRL") + Money(Decimal("1"), "USD")
    with pytest.raises(CurrencyMismatchError):
        Money(Decimal("1"), "BRL") - Money(Decimal("1"), "USD")


def test_neg_abs_and_mul() -> None:
    value = Money(Decimal("-12.345"), "BRL")
    assert (-value).amount == Decimal("12.35")
    assert abs(value).amount == Decimal("12.35")
    assert (Money(Decimal("10.00"), "BRL") * 3).amount == Decimal("30.00")
    assert (Money(Decimal("10.00"), "BRL") * Decimal("0.5")).amount == Decimal("5.00")
    assert (2 * Money(Decimal("10.00"), "BRL")).amount == Decimal("20.00")


def test_mul_invalid_factor_raises_type_error() -> None:
    with pytest.raises(TypeError):
        _ = Money(Decimal("1"), "BRL") * "2"  # type: ignore[operator]
    with pytest.raises(InvalidAmountError):
        _ = Money(Decimal("1"), "BRL") * Decimal("NaN")


def test_comparisons() -> None:
    one = Money(Decimal("1"), "BRL")
    two = Money(Decimal("2"), "BRL")
    assert one < two
    assert one <= two
    assert two > one
    assert two >= one
    with pytest.raises(CurrencyMismatchError):
        _ = one < Money(Decimal("1"), "USD")


def test_require_positive() -> None:
    assert Money(Decimal("0.01"), "BRL").require_positive().amount == Decimal("0.01")
    with pytest.raises(InvalidAmountError):
        Money.zero().require_positive()
    with pytest.raises(InvalidAmountError):
        Money(Decimal("-1"), "BRL").require_positive()


def test_is_zero_str_and_dict() -> None:
    assert Money.zero().is_zero
    assert not Money(Decimal("0.01"), "BRL").is_zero
    assert str(Money(Decimal("1234.5"), "BRL")) == "BRL 1,234.50"
    assert Money(Decimal("1234.5"), "BRL").as_dict() == {
        "amount": "1234.50",
        "currency": "BRL",
    }


def test_equality_and_hash() -> None:
    left = Money(Decimal("5.00"), "BRL")
    right = Money(Decimal("5"), "brl")
    assert left == right
    assert hash(left) == hash(right)
    assert left != Money(Decimal("5.00"), "USD")
