"""CLI de linha de comando (entrada do sistema, sem regra de negócio)."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import TextIO
from uuid import UUID

from py_ledger_core.application.dto import PostEntryCommand
from py_ledger_core.application.use_cases import GetBalance, PostEntry, ReverseEntry
from py_ledger_core.config import Settings
from py_ledger_core.domain.errors import DomainError
from py_ledger_core.domain.money import Money
from py_ledger_core.domain.transaction import Transaction
from py_ledger_core.infrastructure.sqlite_repository import SqliteLedgerRepository

_EXPORT_FIELDS = (
    "id",
    "entry_id",
    "side",
    "amount",
    "currency",
    "status",
    "occurred_at",
    "created_at",
    "description",
    "reversal_of",
)


def _parse_amounts(values: Sequence[str], currency: str) -> tuple[Money, ...]:
    try:
        return tuple(Money.parse(value, currency) for value in values)
    except DomainError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def _build_parser(settings: Settings) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="py-ledger",
        description="Ledger de partidas dobradas da loja_01 (SQLite local).",
    )
    parser.add_argument(
        "--db",
        default=settings.db_path,
        help="caminho do arquivo SQLite ou ':memory:'",
    )
    parser.add_argument(
        "--currency",
        default=settings.default_currency,
        help="moeda ISO-4217 usada para interpretar valores e saldo",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    post = subparsers.add_parser("post", help="registra um lançamento balanceado")
    post.add_argument(
        "--debit",
        action="append",
        required=True,
        metavar="VALOR",
        help="perna de débito; pode repetir",
    )
    post.add_argument(
        "--credit",
        action="append",
        required=True,
        metavar="VALOR",
        help="perna de crédito; pode repetir",
    )
    post.add_argument("--description", default="", help="descrição sem dados pessoais")
    post.add_argument("--occurred-at", default=None, help="ISO-8601 opcional")

    subparsers.add_parser("balance", help="mostra o saldo consolidado")

    reverse = subparsers.add_parser("reverse", help="estorna um lançamento uma única vez")
    reverse.add_argument("--entry-id", required=True, help="UUID do lançamento")

    export = subparsers.add_parser("export", help="exporta as transações")
    export.add_argument("--format", choices=("json", "csv"), default="json")
    export.add_argument("--output", default=None, help="arquivo de saída (padrão: stdout)")

    return parser


def _render_export(transactions: Sequence[Transaction], fmt: str, output: TextIO) -> None:
    if fmt == "json":
        payload = [item.as_dict() for item in transactions]
        json.dump(payload, output, ensure_ascii=False, indent=2)
        output.write("\n")
        return

    writer = csv.DictWriter(output, fieldnames=_EXPORT_FIELDS)
    writer.writeheader()
    for item in transactions:
        writer.writerow(item.as_dict())


def _export_to_file(
    transactions: Sequence[Transaction], fmt: str, target: Path
) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as handle:
        _render_export(transactions, fmt, handle)


def _handle_post(repository: SqliteLedgerRepository, args: argparse.Namespace) -> int:
    command = PostEntryCommand(
        debits=_parse_amounts(args.debit, args.currency),
        credits=_parse_amounts(args.credit, args.currency),
        description=args.description,
        occurred_at=datetime.fromisoformat(args.occurred_at) if args.occurred_at else None,
    )
    result = PostEntry(repository).execute(command)
    print(
        f"lançamento {result.entry_id} registrado: "
        f"{result.total} em {len(result.transactions)} pernas"
    )
    return 0


def _handle_balance(repository: SqliteLedgerRepository, currency: str) -> int:
    view = GetBalance(repository).execute(currency)
    print(f"saldo {view.currency}: {view.balance.amount:.2f}")
    print(f"transações: {view.transaction_count} | lançamentos: {view.entry_count}")
    return 0


def _handle_reverse(repository: SqliteLedgerRepository, raw_entry_id: str) -> int:
    try:
        entry_id = UUID(raw_entry_id)
    except ValueError:
        print(f"erro: entry-id inválido: {raw_entry_id}", file=sys.stderr)
        return 2
    result = ReverseEntry(repository).execute(entry_id)
    print(f"estorno {result.entry_id} registrado com {len(result.transactions)} pernas")
    return 0


def _handle_export(repository: SqliteLedgerRepository, args: argparse.Namespace) -> int:
    transactions = tuple(repository.iter_transactions())
    if args.output:
        _export_to_file(transactions, args.format, Path(args.output))
        print(f"{len(transactions)} transações exportadas para {args.output}")
    else:
        _render_export(transactions, args.format, sys.stdout)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Ponto de entrada da CLI; retorna código de saída do processo."""
    settings = Settings.from_env()
    parser = _build_parser(settings)
    args = parser.parse_args(argv)

    repository = SqliteLedgerRepository(args.db)
    try:
        if args.command == "post":
            return _handle_post(repository, args)
        if args.command == "balance":
            return _handle_balance(repository, args.currency)
        if args.command == "reverse":
            return _handle_reverse(repository, args.entry_id)
        if args.command == "export":
            return _handle_export(repository, args)
        parser.error(f"comando desconhecido: {args.command}")
        return 2
    except DomainError as exc:
        print(f"erro de domínio: {exc}", file=sys.stderr)
        return 2
    except (OSError, ValueError, argparse.ArgumentTypeError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2
    finally:
        repository.close()
