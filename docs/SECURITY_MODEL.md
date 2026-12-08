# Modelo de segurança — py-ledger-core

## 1. Ativos e fluxo de dados

```
Operador (confiável)
   |  argv
   v
CLI argparse  --grava-->  SQLite local (disco do host)
   |                           |
   |  export json/csv          |  backup/volume
   v                           v
stdout/arquivo             disco cifrado do host
```

Ativos: integridade dos lançamentos, exatidão do saldo, trilha de estorno e
disponibilidade do arquivo SQLite. Não há dados pessoais por design.

## 2. Limites de confiança

| Limite | O que cruza | Controle |
|---|---|---|
| Operador -> CLI | Valores, UUID, caminho de arquivo | Validação de `Decimal`, UUID e moeda; nenhuma execução de shell. |
| CLI -> SQLite | SQL + parâmetros | SQL parametrizado, `CHECK`, transação. |
| CLI -> arquivo exportado | JSON/CSV | Sem PII; arquivo herda permissões do usuário. |
| Domínio -> aplicação | Objetos imutáveis | `frozen=True`, exceções tipadas. |

Não há limite de rede, autenticação, sessão ou multiusuário — e isso é intencional.

## 3. Ameaças específicas do ledger

| # | Ameaça | Impacto | Controle preventivo | Controle detectivo |
|---|---|---|---|---|
| L1 | Lançamento desbalanceado | Saldo errado | `build_entry` exige débito == crédito | Teste `test_unbalanced_entry_is_rejected` |
| L2 | Moedas somadas indevidamente | Valor sem significado | `CurrencyMismatchError` | Testes de `Money` |
| L3 | Estorno duplicado | Dinheiro criado/removido duas vezes | `DuplicateReversalError` | Teste de estorno duplo |
| L4 | `float`/arredondamento | Perda de centavos | `Decimal` + `ROUND_HALF_UP` | Teste de quantização |
| L5 | SQL injection via descrição | Destruição/alteração de dados | Bind `?`, nunca f-string | Teste com payload `'); DROP TABLE` |
| L6 | PII em descrição e export | Vazamento LGPD | Regex de e-mail/CPF/cartão | Testes parametrizados de PII |
| L7 | Alteração pós-gravação | Fraude/erro | Imutabilidade do domínio + `CHECK` | Diff de saldo/auditoria |
| L8 | Arquivo SQLite legível no host | Exposição financeira | Disco cifrado + permissões | Controle de acesso do SO |

## 4. Classificação de dados

| Campo | Classificação | Justificativa |
|---|---|---|
| `amount`, `currency`, `side`, `status` | Interno | Informação financeira, sem titular. |
| `id`, `entry_id`, timestamps | Interno | Rastreabilidade. |
| `description` | Interno | Texto operacional; PII proibida. |
| nome/e-mail/CPF/cartão | Pessoal/sensível | **Não armazenar**. |

## 5. Controles e mapeamento no código

| Controle | Arquivo |
|---|---|
| Value object monetário | `src/py_ledger_core/domain/money.py` |
| Entidade imutável + bloqueio de PII | `src/py_ledger_core/domain/transaction.py` |
| Invariantes de partida dobrada | `src/py_ledger_core/domain/ledger.py` |
| Erros de negócio tipados | `src/py_ledger_core/domain/errors.py` |
| Porta pequena e falsificável | `src/py_ledger_core/application/ports.py` |
| Casos de uso sem I/O | `src/py_ledger_core/application/use_cases.py` |
| SQL parametrizado/atômico | `src/py_ledger_core/infrastructure/sqlite_repository.py` |
| Export sem PII | `src/py_ledger_core/interfaces/cli.py` |
| Configuração por ambiente | `src/py_ledger_core/config.py` |

## 6. Riscos residuais

- Sem autenticação: qualquer usuário do SO com acesso ao arquivo pode ler/gravar.
- Sem criptografia própria: dependemos de disco cifrado e backup seguro.
- SQLite não é multi-writer robusto para alta concorrência.
- A regex de PII cobre formatos comuns, não todos os formatos possíveis de CPF/e-mail.
- Export CSV pode ser aberto em planilha e reenviado por engano; não há DLP embutido.
- Não há assinatura criptográfica do ledger; um atacante com escrita no arquivo pode
  reescrever tudo. Em produção, usar banco com auditoria e/ou hash encadeado.
