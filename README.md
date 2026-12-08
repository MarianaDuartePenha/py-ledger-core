# py-ledger-core

[![CI](https://github.com/MarianaDuartePenha/py-ledger-core/actions/workflows/ci.yml/badge.svg)](https://github.com/MarianaDuartePenha/py-ledger-core/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-green)

Núcleo de domínio financeiro em **Python puro**, sem framework e sem dependências de
runtime, que implementa **partidas dobradas** com `Decimal`, casos de uso isolados,
repositórios in-memory/SQLite e uma CLI `argparse`.

## O problema

Regras de dinheiro costumam nascer espalhadas em controllers, SQL e jobs, com `float`,
valores negativos aceitos por engano e estornos que podem ser aplicados duas vezes.
Isso gera saldo inconsistente, dificulta auditoria e transforma qualquer mudança em
risco contábil.

## A solução

Este repositório isola o dinheiro em um domínio puro: `Money` quantiza com
`ROUND_HALF_UP`, `Money` de moedas diferentes não se somam, todo lançamento exige
`débito == crédito` e o estorno é uma perna espelhada com trilha (`reversal_of`),
aplicável uma única vez. A aplicação conhece apenas portas; SQLite e CLI são detalhes
substituíveis. É a base que qualquer serviço de pagamentos pode importar sem arrastar
FastAPI, banco ou cloud.

## Arquitetura

```
                    +-----------------------------+
   argv/stdin ----> | interfaces/cli.py           |
                    | (argparse, export, wiring)  |
                    +--------------+--------------+
                                   |
                                   v
                    +-----------------------------+
                    | application/                |
                    | use_cases + ports + DTOs    |
                    +--------------+--------------+
                                   |
                                   v
                    +-----------------------------+
                    | domain/                     |
                    | Money, Transaction, Ledger  |
                    | regras puras, Zero I/O      |
                    +--------------+--------------+
                                   ^
                                   | implementa portas
                    +--------------+--------------+
                    | infrastructure/             |
                    | in-memory | SQLite          |
                    +-----------------------------+
```

Regra de dependências: `interfaces -> application -> domain`; `infrastructure`
implementa `application.ports.LedgerRepository`; `domain` não importa nada das outras
camadas nem da stdlib de I/O.

## Como rodar

### Sem Docker (recomendado para desenvolvimento)

```powershell
uv venv
uv pip install -e ".[dev]"
uv run py-ledger --db data/ledger.db post --debit 100.00 --credit 100.00 --description "venda loja_01"
uv run py-ledger --db data/ledger.db balance
uv run py-ledger --db data/ledger.db export --format json
```

### Com Docker

```powershell
docker build -t py-ledger-core .
docker run --rm -v ${PWD}/data:/data py-ledger-core --db /data/ledger.db balance
```

A imagem final roda com UID/GID `10001` (non-root), base `python:3.12-slim-bookworm`
e sem dependências de runtime para instalar.

## CLI

| Comando | Exemplo | O que faz |
|---|---|---|
| `post` | `py-ledger post --debit 50 --credit 50` | Registra lançamento balanceado (repetível nos dois lados). |
| `balance` | `py-ledger balance` | Saldo `créditos - débitos`, contagem de pernas e lançamentos. |
| `reverse` | `py-ledger reverse --entry-id <uuid>` | Estorna uma única vez, criando o espelho contábil. |
| `export` | `py-ledger export --format csv --output ledger.csv` | Exporta JSON/CSV sem PII. |

Opções globais: `--db` (arquivo SQLite ou `:memory:`) e `--currency` (ISO-4217).
Valores aceitam `10.50` ou `USD:10.50`.

## Testes e cobertura

```powershell
uv run pytest
uv run ruff check .
uv run mypy src
uv run bandit -q -r src
```

Resultado medido neste repositório:

- **71 testes** (unitários de domínio, casos de uso, integração SQLite e CLI).
- **Cobertura total: 97,17%** (domínio 90–100%, aplicação 100%).
- `ruff`: 0 erros. `mypy --strict`: 0 erros em `src`.

## Decisões técnicas

- **`Decimal`, nunca `float`**: `Money` quantiza em duas casas com `ROUND_HALF_UP` e
  rejeita `NaN`/`Infinity`; é a única forma segura de somar centavos.
- **Zero dependências de runtime**: o domínio é stdlib-only; isso prova Python puro e
  mantém a superfície de ataque/dependências mínima. `config.py` usa `os.environ` em vez
  de `pydantic-settings` por decisão consciente.
- **Partidas dobradas no agregado**: `build_entry` valida moeda única, valores positivos
  e `débito == crédito` antes de qualquer persistência.
- **Estorno imutável e idempotente**: a perna original vira `reversed`, o espelho aponta
  `reversal_of`; uma segunda tentativa levanta `DuplicateReversalError`.
- **SQLite com SQL parametrizado e `TEXT`**: dinheiro é serializado com duas casas para
  não perder precisão; toda escrita ocorre em transação.
- **PII fora do ledger**: descrições rejeitam e-mail, CPF e sequência de cartão — o
  único campo livre do modelo não pode virar vazamento.

## Segurança

- Nenhum segredo no código; configuração via `.env`/ambiente (`.env.example` incluso).
- SQL 100% parametrizado; nenhuma interpolação de string em consulta.
- Descrição livre com bloqueio de PII (LGPD by design).
- Sem logs de valores de negócio; erros de domínio não expõem stack trace na CLI.
- Detalhes: [SECURITY.md](SECURITY.md), [modelo de segurança](docs/SECURITY_MODEL.md) e
  [resposta a incidentes](docs/INCIDENT_RESPONSE.md).

## English summary

A dependency-free Python domain library for double-entry financial ledgers. It models
`Money` with `Decimal`, enforces balanced debit/credit entries, and supports one-shot
reversals with an audit trail. Clean architecture separates the pure domain from
in-memory and SQLite repositories and an `argparse` CLI. Tests cover happy paths and
error cases with 97% measured coverage. No secrets, no PII in free-text fields, and
parameterized SQL throughout.

## Licença

MIT — veja [LICENSE](LICENSE).
