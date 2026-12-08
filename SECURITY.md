# Segurança — py-ledger-core

## 1. Versões suportadas

| Versão | Suporte |
|---|---|
| 0.1.x | Sim, correções de segurança até 12 meses após a release. |

Python 3.11+ em Windows, Linux e macOS. Não há serviço de rede neste repositório.

## 2. Como reportar uma vulnerabilidade

- Canal: `security@loja01.example` (caixa fictícia do projeto de portfólio).
- Prazo de primeira resposta: **2 dias úteis**.
- Prazo de correção: **30 dias** para severidade alta, **90 dias** para as demais.
- Disclosure responsável: não abra issue pública antes do alinhamento; combinamos prazo
  de embargo e publicamos um advisory após a correção.
- Não envie dados reais de clientes nem segredos no relato.

## 3. Modelo de ameaças (STRIDE)

| Ameaça | Cenário no ledger | Controle | Onde está no código |
|---|---|---|---|
| **S**poofing | Processo grava lançamento em nome de outro operador | CLI local sem autenticação por design; a autenticação pertence ao serviço consumidor. Descrição não carrega identidade. | `interfaces/cli.py`, `docs/SECURITY_MODEL.md` |
| **T**ampering | Alteração de valor/moeda após gravação | `Transaction`/`Money` são `frozen`; SQLite com `CHECK` de lado/status; escrita transacional. | `domain/money.py`, `domain/transaction.py`, `infrastructure/sqlite_repository.py` |
| **R**epudiation | Negar que estornou um lançamento | Estorno gera perna espelhada com `reversal_of`, timestamps UTC e status `reversed` no original. | `domain/ledger.py::Ledger.reverse` |
| **I**nformation disclosure | PII em descrição vaza no export | Regex bloqueia e-mail, CPF e cartão na descrição; export não inclui dados pessoais. | `domain/transaction.py`, `interfaces/cli.py` |
| **D**enial of service | Lançamento com milhares de pernas | Limite de descrição (280) e validação antes de persistir; CLI local, sem superfície remota. | `domain/transaction.py`, `domain/ledger.py` |
| **E**levation of privilege | Consulta SQL manipulada | SQL sempre parametrizado (`?`); nenhuma f-string em query. | `infrastructure/sqlite_repository.py` |

## 4. Controles implementados

- [x] Dinheiro com `Decimal`, quantização `ROUND_HALF_UP` e rejeição de não finitos —
      `src/py_ledger_core/domain/money.py`.
- [x] Entidades imutáveis (`frozen=True`, `slots=True`) — `domain/money.py`,
      `domain/transaction.py`.
- [x] Invariante `débito == crédito`, moeda única e valores positivos —
      `domain/ledger.py::build_entry`.
- [x] Estorno único com trilha de auditoria — `domain/ledger.py::Ledger.reverse`,
      `application/use_cases.py::ReverseEntry`.
- [x] SQL parametrizado e transações atômicas — `infrastructure/sqlite_repository.py`.
- [x] Bloqueio de PII em texto livre — `domain/transaction.py`.
- [x] Sem segredos no código; configuração por ambiente e `.env.example` falso.
- [x] Erros de domínio tipados, sem vazar stack trace na CLI — `domain/errors.py`.
- [x] Dependências de runtime: nenhuma; dev fixadas por faixa e auditadas no CI.

## 5. Dados tratados e classificação

| Dado | Classificação | Onde vive | Retenção |
|---|---|---|---|
| Valor, moeda, lado, status | Interno/financeiro | SQLite local | Definida pelo consumidor; demo não retém |
| IDs e timestamps | Interno | SQLite local | Idem |
| Descrição do lançamento | Interno | SQLite local | Idem; PII proibida |
| Nome, e-mail, CPF, cartão | **Pessoal/sensível** | **Não permitido** | Não se aplica |

O ledger não deve armazenar nome, e-mail, CPF, telefone, endereço ou cartão. A descrição
é validada no domínio e rejeita esses padrões.

## 6. Limites conhecidos e fora de escopo

- Não há autenticação/autorização: a CLI é local e a autorização deve ser feita pelo
  serviço que a invoca.
- SQLite é single-writer e não substitui um banco contábil transacional de produção.
- Não há criptografia em repouso além do filesystem; use disco cifrado no host.
- Não há rate limiting (não há endpoint).
- Concorrência entre processos não é coordenada além do lock do SQLite.
- Não há integração com conciliação bancária, PIX, boleto ou cartão.

## 7. Verificação local

```powershell
uv run ruff check .
uv run mypy src
uv run bandit -q -r src
uv run pytest
```

No CI, além disso, roda `pip-audit` e um scanner simples de segredos. Nenhum teste
depende de rede ou de serviço externo.
