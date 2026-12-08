# Arquitetura — py-ledger-core

## Visão geral

Biblioteca de domínio financeiro com arquitetura em camadas e dependências apontando
para dentro. O núcleo não conhece banco, CLI, framework web ou cloud.

```
+-------------------------------+       +-------------------------------+
| interfaces/                   |       | infrastructure/               |
|  cli.py (argparse)            |       |  in_memory.py                 |
|  export json/csv              |       |  sqlite_repository.py         |
+---------------+---------------+       +---------------+---------------+
                |                                       |
                | chama casos de uso                    | implementa portas
                v                                       v
+---------------------------------------------------------------+
| application/                                                  |
|  dto.py (comandos/resultados)                                 |
|  ports.py (LedgerRepository)                                  |
|  use_cases.py (PostEntry, GetBalance, ReverseEntry)           |
+-------------------------------+-------------------------------+
                                |
                                v
+---------------------------------------------------------------+
| domain/                                                       |
|  money.py (Money)  transaction.py (Transaction)               |
|  ledger.py (Ledger, build_entry, balance_of)                  |
|  errors.py (exceções de negócio)                              |
+---------------------------------------------------------------+
```

## Regra de dependências

1. `domain` importa apenas stdlib pura (`decimal`, `dataclasses`, `datetime`, `uuid`).
2. `application` importa `domain` e define `Protocol` para persistência.
3. `infrastructure` importa `domain`/`application` e implementa a porta.
4. `interfaces` importa `application`, `infrastructure` (composition root) e `domain`
   apenas para tratar erros.
5. Nenhuma camada interna importa `interfaces` ou `infrastructure`.

O teste rápido de aderência é `grep -R "infrastructure\|interfaces" src/py_ledger_core/domain`
(não deve retornar nada).

## Modelo de domínio

### Money

- `amount: Decimal`, `currency: str` (ISO-4217, normalizada para maiúsculas).
- Quantização em duas casas com `ROUND_HALF_UP` no `__post_init__`.
- Operações `+`, `-`, `*`, `abs`, `neg` e comparações exigem mesma moeda.
- `require_positive()` é usado nas pernas; saldo pode ser negativo.

### Transaction (perna)

- `id` (perna), `entry_id` (lançamento), `side` (`debit`/`credit`), `amount`, `status`
  (`posted`/`reversed`), `occurred_at`, `created_at`, `description`, `reversal_of`.
- Imutável; mudanças de status/estorno retornam novas instâncias.
- Descrição limitada a 280 caracteres e sem PII (e-mail, CPF, cartão).

### Ledger (agregado)

- `post(debits, credits)` valida e adiciona as pernas.
- `reverse(entry_id)` marca os originais como `reversed`, cria o espelho com novo
  `entry_id` e bloqueia segundo estorno.
- `balance(currency)` = `soma(créditos) - soma(débitos)` na moeda informada.
- Pernas estornadas continuam contando para o saldo; o espelho as anula, preservando
  a leitura contábil.

## Fluxo de um lançamento

```
CLI post --debit 100 --credit 100
  -> PostEntryCommand
  -> PostEntry.execute
       -> build_entry: valida moeda, positividade, débito == crédito
       -> repository.add(legs)   (SQLite: BEGIN/INSERT/COMMIT)
  -> PostedEntry(entry_id, legs, total)
```

Fluxo de estorno:

```
ReverseEntry.execute(entry_id)
  -> repository.get_entry(entry_id)  (vazio -> EntryNotFoundError)
  -> status já reversed?             (sim -> DuplicateReversalError)
  -> cria pernas espelhadas (side oposto, reversal_of=id original)
  -> repository.record_reversal(original_ids, reversals)  (atômico)
```

## Persistência SQLite

```sql
CREATE TABLE ledger_transactions (
  id TEXT PRIMARY KEY,
  entry_id TEXT NOT NULL,
  side TEXT NOT NULL CHECK (side IN ('debit','credit')),
  amount TEXT NOT NULL,          -- duas casas, sem float
  currency TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('posted','reversed')),
  occurred_at TEXT NOT NULL,
  created_at TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  reversal_of TEXT REFERENCES ledger_transactions(id)
);
CREATE INDEX idx_ledger_transactions_entry ON ledger_transactions(entry_id);
CREATE INDEX idx_ledger_transactions_reversal ON ledger_transactions(reversal_of);
```

Escolhas:

- `TEXT` para dinheiro preserva exatamente duas casas; `REAL` perderia centavos.
- `entry_id` indexado porque `get_entry` é a consulta de leitura mais frequente.
- `reversal_of` indexado para detectar estornos existentes e auditoria.
- `CHECK` de lado/status protege contra escrita corrompida fora do domínio.

## Extensões previstas

- **PostgreSQL**: nova implementação de `LedgerRepository`; o domínio não muda.
- **API**: um adaptador FastAPI chamaria os mesmos casos de uso.
- **Múltiplas moedas por lançamento**: exige taxa de câmbio explícita; hoje o domínio
  rejeita mistura dentro do mesmo lançamento.
- **Concorrência**: trocar SQLite por banco com `SELECT ... FOR UPDATE` e versão
  otimista no lançamento.

## Decisões e trade-offs

| Decisão | Alternativa descartada | Motivo |
|---|---|---|
| `Money` próprio com `Decimal` | `float` / biblioteca externa | Controle explícito de arredondamento e zero dependências. |
| Perna + `entry_id` | Saldo materializado | Auditoria completa e reversão exata. |
| `LedgerRepository` com poucos métodos | ORM/repository genérico | Porta pequena, fácil de falsificar em teste. |
| Estorno como espelho | `DELETE`/`UPDATE` do lançamento | Imutabilidade e rastreabilidade contábil. |
| CLI `argparse` | Click/Typer | Prova Python puro, sem dependências. |
