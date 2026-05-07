# Busca de Conversas CX por Tópico (NLP)

Ferramenta para contar e analisar conversas WhatsApp/Chat do **Assistente CX GenAI** por tópico, com expansão automática de variações via NLP. Pensada para responder perguntas como _"quantas conversas tivemos este mês sobre Desenrola Brasil?"_ — incluindo formulações ambíguas (sinônimos, paráfrases, nomes alternativos).

> **Coleção:** `CUSTOMER_SERVICE.HISTORIC_SERVICE` (33M+ docs).
> **Filtro fixo:** `PARTNER_INTEGRATION_ORIGEM_NM = "AiAssistant"`.

---

## Por que usar

- **Custo zero por busca.** Toda a expansão de variações, busca, agregação e plotagem é **determinística em Python** — nenhuma chamada de LLM em runtime. O Claude Code só interpreta a pergunta em linguagem natural e chama o script.
- **Lida com ambiguidade lexical.** _"Desenrola"_, _"Desenrola Brasil"_, _"programa do governo para quitar dívidas"_, _"renegociação federal"_ — todas caem no mesmo tópico via dicionário curado + embeddings multilíngues.
- **Pipeline reproduzível.** Cada busca gera um diretório `reports/<timestamp>/` com tabela, PNGs, amostras e JSON da agregação. Fácil de versionar, auditar e compartilhar.
- **Conversacional.** Use a skill `/buscar` no Claude Code e pergunte em português normal.

---

## Como funciona a expansão de termos

Quando você pede _"conversas sobre Desenrola"_ ou _"programa do governo para quitar dívidas"_, o pipeline tenta nesta ordem:

| Camada | Técnica | Quando aciona |
|---|---|---|
| 1. **Match direto** | normalização (lowercase + sem acento) contra `canonical`, `variations`, `related_concepts`, `keywords` em `configs/topics/*.yaml` | input casa exatamente com algum termo curado |
| 2. **Match semântico** | `sentence-transformers` (`paraphrase-multilingual-MiniLM-L12-v2`) — cosine ≥ 0,55 | input é paráfrase de algum tópico curado |
| 3. **Match fuzzy** | `rapidfuzz.token_set_ratio` ≥ 80 | input tem typo ou variação não prevista |
| 4. **Fallback ad-hoc** | trata o input como termo bruto e busca pelas tokens dele | nada bateu — sinaliza pra rodar `/add-termo` |

A saída é uma lista de regex case-insensitive aplicada via `$elemMatch` em `SERVICE_HISTORY.MESSAGE_TX`.

---

## Setup

Pré-requisitos: **Python 3.11+**, acesso ao MongoDB de produção (mesmas credenciais do projeto `analise_conversas_cx_claude_code`).

```powershell
# 1. Clone
git clone https://github.com/joaoguiangelo/busca_conversas_cx.git
cd busca_conversas_cx

# 2. Crie o .env (copie o do projeto irmao ou preencha o template)
copy .env.example .env
# edite .env com as credenciais

# 3. Rode o /setup (cria venv, instala deps, valida MongoDB)
# No Claude Code:
/setup
```

Ou manualmente:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

> **Nota:** `sentence-transformers` baixa ~480MB de modelo na primeira execução. Se não quiser embeddings (busca funciona só com dicionário + fuzzy), remova a linha de `requirements.txt`.

### Variáveis de ambiente (`.env`)

```
MONGO_PRD_STRING_CONNECTION=mongodb+srv://...
MONGO_PRD_DATABASE=CUSTOMER_SERVICE
MONGO_PRD_COLLECTION=HISTORIC_SERVICE
```

---

## Uso

### Via Claude Code (recomendado)

```
/buscar
```

E então pergunte naturalmente:

- _"quantas conversas tivemos em maio sobre Desenrola?"_
- _"trouxe conversas sobre programa do governo pra quitar dívidas no último mês"_
- _"PIX no WhatsApp últimos 30 dias com CSAT 1 ou 2"_

A IA extrai tópico, período, canal e CSAT, e roda o pipeline.

### Via linha de comando

```powershell
.venv\Scripts\python.exe .claude\scripts\search.py `
  --topic "Desenrola Brasil" `
  --start-date 2026-05-01 `
  --end-date 2026-05-31 `
  --channel all
```

Argumentos:

| Flag | Default | Exemplos |
|---|---|---|
| `--topic` | obrigatório | `"Desenrola"`, `"PIX"`, `"programa do governo para quitar dividas"` |
| `--start-date` / `--end-date` | obrigatório | `2026-05-01` |
| `--channel` | `all` | `WhatsApp`, `Chat`, `all` |
| `--csat` | `all` | `all`, `1,2,3` |
| `--max-docs` | `20000` | limite por canal |
| `--sample-messages` | `10` | nº de mensagens-amostra |
| `--no-plots` | off | desliga geração de PNG |
| `--output-dir` | `reports/<timestamp>/` | diretório alvo |

### Exemplo de saída

```
============================================================
  RESUMO  -  Desenrola Brasil
  Periodo: 2026-05-01 a 2026-05-07
  Canal:   all
============================================================

Total de conversas: 134

Por canal:
  WhatsApp          134  (100,0%)

Por CSAT:
  Nota 1              10  (7,5%)
  Nota 5               7  (5,2%)
  Nota sem_csat      117  (87,3%)

Termos mais frequentes (top 10):
  desenrola brasil                             78
  desenrola                                    35
  programa desenrola                           17
```

E em `reports/<timestamp>/`:

- `01_por_canal.png` — volume por canal
- `02_serie_temporal.png` — volume diário
- `03_csat.png` — distribuição CSAT
- `amostras.txt` — top N mensagens que casaram
- `resultado.json` — agregação completa (canal, CSAT, dia, top termos)

---

## Estrutura

```
configs/topics/        Dicionários YAML curados (sinônimos, variações, conceitos relacionados)
.claude/skills/        /buscar, /setup, /add-termo, /list-termos
.claude/scripts/       search.py (pipeline) + expand_terms.py (NLP)
data/                  resultados intermediários (gitignored)
reports/               resultados finais com PNGs (gitignored)
```

### Skills disponíveis

| Skill | O que faz |
|---|---|
| `/buscar` | Interface principal. Pergunta tópico, período, canal e roda o pipeline. |
| `/setup` | Cria venv, instala dependências, valida `.env` e conexão Mongo. |
| `/add-termo` | Adiciona um novo dicionário em `configs/topics/`. |
| `/list-termos` | Lista os tópicos curados disponíveis. |

---

## Quando ampliar o dicionário

Sempre que uma busca cair no fallback ad-hoc (método `fallback`) ou quando o método `embedding` tiver similaridade < 0,7, vale rodar `/add-termo` para curar as variações daquele assunto. Isso melhora precisão futura **sem custo de LLM**.

Hoje só tem `desenrola.yaml`. Próximos candidatos óbvios: PIX, cartão, conta digital, antecipação salarial, FGTS.

---

## Premissas dos dados

- `PARTNER_INTEGRATION_ORIGEM_NM = "AiAssistant"` (filtro fixo)
- `PARTNER_CHANNEL_DS`: `"WhatsApp"` | `"Chat"`
- `PARTNER_CSAT_CD`: `"1"` a `"5"` (string)
- `CREATED_AT_DT`: timestamp UTC (script converte de GMT-3)
- `SERVICE_HISTORY[].MESSAGE_TX`: texto da mensagem
- `SERVICE_HISTORY[].AUTHOR_TP`: `"Customer"` | `"GenAI"` | `"Agent"`

## Formato numérico (padrão brasileiro)

- Percentuais: `X,X%` (1 casa decimal, vírgula)
- Quantidades: inteiros com ponto de milhar (`1.234`)
- Datas: `DD/MM/YYYY`
- Timestamps: UTC no dataset, convertidos para GMT-3 ao apresentar

---

## Stack

`pymongo` · `pandas` · `matplotlib` · `pyyaml` · `python-dotenv` · `rapidfuzz` · `sentence-transformers` (embeddings multilíngues)
