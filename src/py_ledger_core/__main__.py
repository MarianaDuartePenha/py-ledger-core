"""Permite ``python -m py_ledger_core``."""

from __future__ import annotations

import sys

from py_ledger_core.main import main

if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main(sys.argv[1:]))
