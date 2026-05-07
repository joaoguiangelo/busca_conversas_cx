# Projeto: Busca de Conversas CX por Tópico (NLP)

Ferramenta para contar e analisar conversas WhatsApp/Chat do Assistente CX GenAI por tópico, com expansão automática de variações via NLP. Pensado para responder perguntas como _"quantas conversas tivemos este mês sobre Desenrola Brasil?"_ — incluindo formulações ambíguas (sinônimos, paráfrases, nomes alternativos).

## Premissa principal

A IA (Claude Code) faz APENAS:
1. Entender a pergunta do usuário em linguagem natural
2. Extrair tópico, período, canal e demais filtros
3. Chamar o script Python com os parâmetros corretos
4. Apresentar o resultado

Toda a expansão de variações, busca, agregação e plotagem é **determinística em Python** (sem chamadas de LLM em runtime).

## Estrutura

```
configs/topics/        -> Dicionários YAML curados (sinônimos, variações, conceitos relacionados)
.claude/skills/        -> /buscar, /setup, /add-termo, /list-termos
.claude/scripts/       -> search.py (pipeline) + expand_terms.py (NLP)
data/                  -> resultados intermediários (gitignored)
reports/               -> resultados finais com gráficos PNG (gitignored)
```

## Como funciona a expansão de termos

Quando o usuário pede _"conversas sobre Desenrola"_ ou _"programa do governo para quitar dívidas"_:

1. **Match direto**: o input é normalizado (lowercase + sem acentos) e comparado contra `canonical`, `variations`, `related_concepts` e `keywords` de cada tópico em `configs/topics/*.yaml`.
2. **Match semântico**: se nenhum match direto, usa `sentence-transformers` (`paraphrase-multilingual-MiniLM-L12-v2`) para encontrar o tópico mais similar (cosine ≥ 0.55).
3. **Fallback ad-hoc**: se nada bater, trata o input como termo bruto e busca pelas tokens dele.

A saída é uma lista de regex case-insensitive aplicada via `$elemMatch` em `SERVICE_HISTORY.MESSAGE_TX` no MongoDB.

## Fluxo de uso

```
usuário: "quantas conversas tivemos em maio sobre Desenrola?"
   ↓
Claude (skill /buscar) extrai: topic="Desenrola", start=2026-05-01, end=2026-05-31, channel=all
   ↓
.claude/scripts/search.py é chamado com esses args
   ↓
expand_terms.py gera variações via dicionário + embeddings
   ↓
Pipeline: MongoDB → Pandas → Matplotlib
   ↓
Saída: tabela no terminal + PNGs + amostras + JSON em reports/<timestamp>/
```

## Premissas dos dados (mesmo MongoDB do projeto irmão)

- `PARTNER_INTEGRATION_ORIGEM_NM = "AiAssistant"` (filtro fixo)
- `PARTNER_CHANNEL_DS`: "WhatsApp" | "Chat"
- `PARTNER_CSAT_CD`: "1" a "5" (string)
- `CREATED_AT_DT`: timestamp UTC (script converte de GMT-3)
- `SERVICE_HISTORY[].MESSAGE_TX`: texto da mensagem
- `SERVICE_HISTORY[].AUTHOR_TP`: "Customer" | "GenAI" | "Agent"

## Variáveis de ambiente (.env)

Mesmas do projeto `analise_conversas_cx_claude_code`:
- `MONGO_PRD_STRING_CONNECTION`
- `MONGO_PRD_DATABASE`
- `MONGO_PRD_COLLECTION`

Para reaproveitar, copie o `.env` do projeto irmão ou use as mesmas credenciais.

## Formato numérico (padrão brasileiro)

- Percentuais: X,X% (1 casa decimal, vírgula)
- Quantidades: inteiros com ponto de milhar (1.234)
- Datas: DD/MM/YYYY
- Timestamps: UTC no dataset, converter para GMT-3 ao apresentar

## Skills disponíveis

- `/buscar` — interface principal. Pergunta tópico, período, canal e roda o pipeline.
- `/setup` — cria venv, instala dependências, valida `.env`.
- `/add-termo` — adiciona um novo dicionário em `configs/topics/`.
- `/list-termos` — lista os tópicos curados disponíveis.

## Quando ampliar o dicionário

Sempre que uma busca cair no fallback ad-hoc (método "fallback") ou quando o método "embedding" tiver similaridade < 0.7, considere rodar `/add-termo` para curar as variações daquele assunto. Isso melhora precisão futura sem custo de LLM.
