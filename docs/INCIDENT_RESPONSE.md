# Plano de resposta a incidentes — py-ledger-core

Plano para vazamento de dados envolvendo o ledger da `loja_01`. O repositório é uma
biblioteca/CLI local, então o vetor realista é **arquivo exportado ou banco SQLite
copiado para um local público** (repositório, ticket, drive compartilhado, anexo de
e-mail).

## 1. Classificação

| Severidade | Critério | Exemplo |
|---|---|---|
| **S1 — Crítico** | Dado pessoal sensível (CPF, cartão) exposto publicamente ou a terceiro não autorizado; volume > 1.000 titulares. | `ledger.csv` com CPF em repositório público. |
| **S2 — Alto** | Dado pessoal exposto em canal interno amplo ou público com volume < 1.000; credencial de acesso ao arquivo comprometida. | Backup `.db` em bucket aberto por engano. |
| **S3 — Médio** | Exposição interna restrita, sem indício de acesso indevido; integridade financeira duvidosa. | Export em pasta de time com 5 pessoas. |
| **S4 — Baixo** | Quase-incidente, acesso bloqueado antes de leitura; dado interno sem titular. | Scan detectou antes do push. |

Quem classifica: plantonista de segurança + tech lead, em até 15 minutos. Em dúvida,
classificar como S1 e reduzir depois.

## 2. Detecção

Sinais que disparam:

1. Scanner de segredos/PII no CI ou no pre-commit:
   ```
   detect-secrets scan --all-files | grep -E "cpf|email|credit_card"
   ```
   Exemplo de saída real esperada:
   ```
   exports/ledger-2025-11.csv:12: "cpf 123.456.789-01"
   ```
2. Alerta do GitHub/GitLab de arquivo com padrão de CPF ou de chave.
3. Denúncia de titular ou pesquisador (e-mail `security@loja01.example`).
4. Revisão de permissões do drive/repositório apontando link "anyone with link".
5. Log de acesso ao arquivo (quando o export vive em storage com auditoria).

Consulta de triagem em um repositório Git:

```bash
git log --all --diff-filter=A --name-only -- '*.csv' '*.db' '*.json'
git grep -nE '\b[0-9]{3}\.?[0-9]{3}\.?[0-9]{3}-?[0-9]{2}\b' $(git rev-list --all)
```

## 3. Contenção (meta: 30 minutos para S1/S2)

1. **Abra o incidente** e congele mudanças no repositório/arquivo afetado.
2. **Torne o artefato privado**: remova o link público, revogue o compartilhamento e,
   se necessário, torne o repositório privado.
   ```bash
   gh repo edit MarianaDuartePenha/py-ledger-core --visibility private --accept-visibility-change-consequences
   ```
3. **Remova o arquivo do HEAD** (sem apagar o histórico ainda):
   ```bash
   git rm --cached exports/ledger-2025-11.csv
   git commit -m "chore: remove export com PII"
   git push
   ```
4. **Invalide credenciais** que davam acesso ao local (token do GitHub, chave do drive,
   senha do storage). Rotacione mesmo sem certeza de uso.
5. **Preserve evidências antes de limpar** (ver seção 5).
6. **Comunique internamente** o S1/S2 em até 30 minutos ao DPO e ao gestor.

Comandos de contenção de credencial GitHub:

```bash
gh auth token | gh api -X DELETE /applications/... # revogar app/token específico
gh secret set GITHUB_TOKEN --body "$NEW_TOKEN"     # se houver automação
```

## 4. Erradicação e recuperação

1. Reescrever o histórico removendo o arquivo e purgar caches:
   ```bash
   git filter-repo --path exports/ledger-2025-11.csv --invert-paths
   git push --force --all
   git push --force --tags
   ```
   Abrir ticket no provedor para limpar cache/forks; assumir que cópias de terceiros
   podem existir.
2. Verificar se o arquivo foi baixado: logs de clone/download, audit log do provedor.
3. Restaurar o serviço a partir de um estado limpo; validar que o saldo do ledger
   permanece íntegro após qualquer restauração.
4. Rodar novamente `detect-secrets`, `gitleaks` e a regex de PII em todo o histórico.
5. Confirmar que a nova versão do código bloqueia PII em `description` e que o export
   não contém os campos proibidos.

Validação:

```bash
git grep -nE '\b[0-9]{3}\.?[0-9]{3}\.?[0-9]{3}-?[0-9]{2}\b' $(git rev-list --all) || echo "sem CPF"
uv run pytest
```

## 5. Evidências e forense

Preservar, com hash e cadeia de custódia:

- Cópia do arquivo/commit afetado e do `git log --all --stat`.
- Hash SHA-256 do artefato: `Get-FileHash .\exports\ledger-2025-11.csv -Algorithm SHA256`
  (Windows) ou `sha256sum` (Linux).
- Print/log do alerta do scanner com timestamp UTC.
- Lista de pessoas/grupos com acesso e janela de exposição.
- Registro de quem continha, quando e qual comando rodou.
- Snapshot do repositório/bucket antes da reescrita.

Guardar em cofre com acesso restrito por 5 anos (prazo legal de responsabilização),
fora do repositório de código.

## 6. Notificação (LGPD art. 48)

- **ANPD**: comunicar em até **3 dias úteis** da confirmação, com natureza dos dados,
  titulares afetados, medidas técnicas e riscos. Usar o formulário oficial e anexar o
  relatório de forense.
- **Titulares**: comunicar em até **5 dias úteis** quando houver risco relevante, por
  e-mail/telefone cadastrado, com linguagem simples e canal de dúvidas.
- **Encarregado (DPO)**: decide em conjunto com jurídico e CISO; registra a decisão.
- **Autoridade/terceiros**: somente se houver determinação legal ou contrato.

Textos prontos:

> **Assunto:** Comunicação de incidente de segurança — dados cadastrais
>
> Prezado(a), em 07/12/2026 identificamos que um arquivo de relatório interno da
> `loja_01` foi disponibilizado inadvertidamente por 3 horas e 20 minutos. O arquivo
> continha nome, e-mail e CPF de 412 titulares. Não havia senhas, dados de cartão ou
> dados bancários. O acesso foi bloqueado, o arquivo removido e as credenciais
> rotacionadas. Recomendamos atenção a e-mails e ligações suspeitas. Dúvidas:
> `privacidade@loja01.example`.

> **Nota pública:** A `loja_01` identificou e conteve um acesso indevido a um
> relatório interno. Nenhum sistema de pagamento foi comprometido. Titulares afetados
> estão sendo contatados. Atualizações em `loja01.example/status`.

## 7. Comunicação

| Público | Canal | Prazo | Dono |
|---|---|---|---|
| Time interno | Chat de incidente + e-mail | T+30min | Plantonista |
| DPO/jurídico | Chamado confidencial | T+1h | Tech lead |
| Titulares | E-mail individual | T+5 dias úteis | DPO |
| ANPD | Formulário oficial | T+3 dias úteis | DPO + jurídico |

Regra: uma voz oficial (DPO/comunicação). Engenheiros não respondem publicamente.
Nunca incluir PII, stack trace ou detalhes exploráveis na nota pública.

## 8. Pós-incidente

- RCA em até **5 dias úteis** com linha do tempo, causa raiz e ações.
- Ações mínimas: bloqueio de PII no domínio (feito), export sem campos livres por
  padrão, scanner no pre-commit, revisão de permissões, treinamento do time.
- Dono e prazo por ação; acompanhamento semanal até fechar.
- Tabletop trimestral repetindo este cenário.

## 9. Exemplo narrado — export com CPF em repositório público (S1)

Cenário: em 07/12/2026, uma pessoa analista precisou conciliar 3 pedidos e rodou:

```powershell
uv run py-ledger --db data/ledger.db export --format csv --output exports/conciliacao.csv
git add exports/conciliacao.csv
git commit -m "dados para conciliação"
git push origin main
```

O arquivo tinha 2.318 linhas e, em 17 delas, a `description` livre continha
`"cliente Maria Souza cpf 123.456.789-01"` — PII que a versão antiga aceitava.

| Momento | O que aconteceu |
|---|---|
| **T+0** | `detect-secrets` do CI falha no PR de um ajuste posterior, apontando CPF em `exports/conciliacao.csv`; alerta no canal `#sec-alerts`. |
| **T+8min** | Plantonista confirma o padrão, abre incidente **S1**, congela o repo e aciona tech lead + DPO. |
| **T+14min** | Repositório vira privado; link do commit revogado; token do CI rotacionado. |
| **T+22min** | Evidência preservada: `sha256` do arquivo, `git log --all --stat`, print do alerta, lista de 3 usuários com acesso. |
| **T+38min** | `git filter-repo` remove o CSV de todo o histórico; force push; ticket ao provedor para purgar cache/forks; 2 forks internos identificados e limpos. |
| **T+55min** | Auditoria do provedor mostra 1 clone HTTP às 14:02 UTC, IP de VPN corporativa; dono identificado; workstation isolada e disco preservado. |
| **T+2h** | DPO classifica 17 titulares com CPF + nome; jurídico decide notificar ANPD e titulares por risco relevante. |
| **T+1 dia** | Credenciais de storage/drive rotacionadas; export passa a mascarar `description` e a bloquear PII no domínio; testes de PII adicionados. |
| **T+2 dias** | ANPD notificada com relatório; titulares recebem o e-mail template acima. |
| **T+5 dias** | RCA: causa raiz = ausência de guardrail no campo livre e permissão de push direto na main. Ações: pre-commit `detect-secrets`, branch protection, revisão obrigatória, treinamento. |
| **T+30 dias** | Tabletop de repetição; métricas: tempo de contenção 38 min (meta ≤ 30 min), tempo de detecção 4 h (meta ≤ 1 h). |

Consulta que detectou (equivalente local):

```bash
detect-secrets scan --all-files | grep -i "cpf"
# exports/conciliacao.csv: linha 12 -> "cpf 123.456.789-01"
```

O que mudou no código depois:

1. `domain/transaction.py` passou a rejeitar e-mail, CPF e cartão na descrição
   (`_PII_PATTERNS`), coberto por `tests/unit/test_transaction.py`.
2. O export não deve receber texto livre com PII; a CLI não tem flag para ignorar a
   validação, e o README documenta a proibição.
3. CI ganhou scanner de segredos/PII e o repositório passou a exigir PR revisado.

Lição: o controle mais barato foi impedir a PII na origem, não confiar em limpeza
posterior do histórico.
