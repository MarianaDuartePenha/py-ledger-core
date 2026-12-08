"""Fixtures compartilhadas."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from py_ledger_core.domain.money import Money

FIXED_MOMENT = datetime(2025, 1, 15, 12, 0, tzinfo=UTC)


@pytest.fixture
def moment() -> datetime:
    """Instante determinístico para testes."""
    return FIXED_MOMENT


@pytest.fixture
def brl() -> type[Money]:
    """Atalho para construir valores em BRL."""
    return Money


def money(value: str, currency: str = "BRL") -> Money:
    """Helper de teste para valores decimais."""
    return Money(Decimal(value), currency)
