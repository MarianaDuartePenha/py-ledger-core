"""Testes de integração da CLI com SQLite real em diretório temporário."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import pytest

from py_ledger_core.config import Settings
from py_ledger_core.interfaces.cli import main
from py_ledger_core.main import main as composition_main


def _base(db: Path) -> list[str]:
    return ["--db", str(db), "--currency", "BRL"]


def _post(db: Path, debit: str = "100.00", credit: str = "100.00") -> int:
    return main([*_base(db), "post", "--debit", debit, "--credit", credit])


def test_post_and_balance(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "ledger.db"
    assert _post(db) == 0
    assert "registrado" in capsys.readouterr().out

    assert main([*_base(db), "balance"]) == 0
    output = capsys.readouterr().out
    assert "saldo BRL: 0.00" in output
    assert "transações: 2" in output


def test_post_unbalanced_returns_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _post(tmp_path / "ledger.db", "100.00", "90.00") == 2
    assert "erro de domínio" in capsys.readouterr().err


def test_reverse_flow(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "ledger.db"
    assert _post(db) == 0
    match = re.search(r"lançamento ([0-9a-f-]{36})", capsys.readouterr().out)
    assert match is not None
    entry_id = match.group(1)

    assert main([*_base(db), "reverse", "--entry-id", entry_id]) == 0
    assert "estorno" in capsys.readouterr().out

    assert main([*_base(db), "reverse", "--entry-id", entry_id]) == 2
    assert "já estornado" in capsys.readouterr().err


def test_reverse_invalid_uuid(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main([*_base(tmp_path / "ledger.db"), "reverse", "--entry-id", "x"]) == 2
    assert "inválido" in capsys.readouterr().err


def test_export_json_stdout(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "ledger.db"
    assert _post(db) == 0
    capsys.readouterr()
    assert main([*_base(db), "export", "--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert len(payload) == 2
    assert payload[0]["currency"] == "BRL"


def test_export_csv_to_file(tmp_path: Path) -> None:
    db = tmp_path / "ledger.db"
    target = tmp_path / "out" / "ledger.csv"
    assert _post(db) == 0
    assert (
        main([*_base(db), "export", "--format", "csv", "--output", str(target)]) == 0
    )
    with target.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 2
    assert rows[0]["amount"] == "100.00"
    assert rows[0]["status"] == "posted"


def test_export_empty_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([*_base(tmp_path / "ledger.db"), "export"]) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_invalid_amount_returns_two(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _post(tmp_path / "ledger.db", "abc", "abc") == 2
    assert "erro" in capsys.readouterr().err


def test_invalid_datetime_returns_two(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(
        [
            *_base(tmp_path / "ledger.db"),
            "post",
            "--debit",
            "1.00",
            "--credit",
            "1.00",
            "--occurred-at",
            "ontem",
        ]
    )
    assert code == 2
    assert "erro" in capsys.readouterr().err


def test_currency_inside_amount(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "ledger.db"
    code = main(
        [
            "--db",
            str(db),
            "post",
            "--debit",
            "USD:10.00",
            "--credit",
            "USD:10.00",
        ]
    )
    assert code == 0
    capsys.readouterr()
    assert main(["--db", str(db), "--currency", "USD", "balance"]) == 0
    assert "saldo USD: 0.00" in capsys.readouterr().out


def test_composition_root(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert composition_main([*_base(tmp_path / "ledger.db"), "balance"]) == 0
    assert "saldo" in capsys.readouterr().out


def test_settings_from_env() -> None:
    settings = Settings.from_env(
        {"PY_LEDGER_DB_PATH": ":memory:", "PY_LEDGER_CURRENCY": "usd"}
    )
    assert settings.db_path == ":memory:"
    assert settings.default_currency == "usd"
    assert Settings.from_env({}).db_path == "data/ledger.db"
