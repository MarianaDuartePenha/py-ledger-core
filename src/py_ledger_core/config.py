"""Configuração por variáveis de ambiente (sem pydantic, por ser lib pura)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

from py_ledger_core.domain.money import Money


@dataclass(frozen=True, slots=True)
class Settings:
    """Configuração mínima da CLI.

    O projeto não usa ``pydantic-settings`` de propósito: a biblioteca de
    domínio tem zero dependências de runtime e a configuração é trivial.
    """

    db_path: str = "data/ledger.db"
    default_currency: str = "BRL"

    def __post_init__(self) -> None:
        Money.zero(self.default_currency)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        """Lê ``PY_LEDGER_DB_PATH`` e ``PY_LEDGER_CURRENCY``."""
        source = os.environ if env is None else env
        return cls(
            db_path=source.get("PY_LEDGER_DB_PATH", "data/ledger.db"),
            default_currency=source.get("PY_LEDGER_CURRENCY", "BRL"),
        )
