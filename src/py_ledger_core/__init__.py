"""Núcleo de domínio financeiro da loja_01.

O pacote é deliberadamente livre de dependências de runtime: toda a regra
financeira vive em ``domain``, os casos de uso em ``application`` e os
adaptadores em ``infrastructure``/``interfaces``.
"""

from py_ledger_core.domain.money import Money
from py_ledger_core.domain.transaction import EntrySide, Transaction, TransactionStatus

__all__ = ["EntrySide", "Money", "Transaction", "TransactionStatus"]
__version__ = "0.1.0"
