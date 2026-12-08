"""Exceções de domínio do ledger.

Todas herdam de :class:`DomainError` para que a camada de aplicação e a CLI
possam distinguir falhas de negócio de falhas técnicas sem vazar detalhes.
"""

from __future__ import annotations

from uuid import UUID


class DomainError(Exception):
    """Erro base de regra de negócio."""


class ValidationError(DomainError):
    """Entrada inválida para uma operação de domínio."""


class InvalidAmountError(ValidationError):
    """Valor monetário inválido (não finito, escala imprópria etc.)."""


class InvalidCurrencyError(ValidationError):
    """Código de moeda fora do formato ISO-4217 de três letras."""


class CurrencyMismatchError(ValidationError):
    """Operação entre moedas diferentes."""

    def __init__(self, left: str, right: str) -> None:
        self.left = left
        self.right = right
        super().__init__(f"moedas divergentes: {left} != {right}")


class UnbalancedEntryError(ValidationError):
    """Lançamento sem partidas dobradas (débito diferente de crédito)."""


class InvalidEntryError(ValidationError):
    """Lançamento vazio ou estruturalmente inválido."""


class EntryNotFoundError(DomainError):
    """Lançamento inexistente no repositório."""

    def __init__(self, entry_id: UUID) -> None:
        self.entry_id = entry_id
        super().__init__(f"lançamento não encontrado: {entry_id}")


class DuplicateReversalError(DomainError):
    """Tentativa de estornar um lançamento já estornado."""

    def __init__(self, entry_id: UUID) -> None:
        self.entry_id = entry_id
        super().__init__(f"lançamento já estornado: {entry_id}")
