---
name: buscar
description: Conta e analisa conversas WhatsApp/Chat por tópico em linguagem natural (com expansão NLP de variações)
disable-model-invocation: true
---

# /buscar - Busca de conversas por tópico

Responde perguntas como _"quantas conversas tivemos este mês sobre Desenrola?"_, _"trouxe conversas sobre programa do governo para quitar dívidas em maio"_, etc. Lida com ambiguidade lexical (sinônimos, paráfrases, variações de nome) via dicionário curado + embeddings multilíngues.

## ETAPA 0: Setup automático

Se for a primeira execução (pasta `.venv/` não existe), rode `/setup` antes. Caso contrário, prossiga.

## ETAPA 1: Extrair parâmetros da pergunta do usuário

A partir da mensagem do usuário, identifique:

- **Tópico** (`--topic`): o assunto que ele quer buscar. Aceita qualquer formulação. Exemplos:
  - "Desenrola" → topic="Desenrola"
  - "Desenrola Brasil" → topic="Desenrola Brasil"
  - "programa do governo para quitar dívidas" → topic="programa do governo para quitar dívidas"
  - "PIX" → topic="PIX"
- **Período** (`--start-date`, `--end-date`): formato YYYY-MM-DD.
  - "este mês" → primeiro dia do mês corrente até hoje
  - "mês passado" → todo o mês anterior
  - "últimos 30 dias" → hoje-30 até hoje
  - "em maio" → 2026-05-01 a 2026-05-31 (assumir ano corrente se não dito)
  - "em 2026-05-15" → start=end=2026-05-15
  - Se ambíguo, **pergunte ao usuário**.
- **Canal** (`--channel`): `all` (default), `WhatsApp` ou `Chat`. Se não mencionado, use `all`.
- **CSAT** (`--csat`): `all` (default) ou lista como `1,2,3`. Só aplique se o usuário pedir.

Se algum parâmetro essencial for ambíguo (ex: usuário disse "esse mês" mas a data atual passou da metade — pode estar pedindo o anterior), pergunte uma única vez antes de rodar.

## ETAPA 2: Rodar o pipeline

Execute o script Python:

```bash
.venv/Scripts/python.exe .claude/scripts/search.py \
  --topic "<topic>" \
  --start-date <YYYY-MM-DD> \
  --end-date <YYYY-MM-DD> \
  --channel <all|WhatsApp|Chat>
```

(No Linux/Mac, `.venv/bin/python` em vez de `.venv/Scripts/python.exe`.)

Adicione `--csat 1,2` se o usuário pediu filtro de CSAT.

## ETAPA 3: Apresentar o resultado

Leia o stdout do script — ele já imprime resumo formatado. Adicione comentários sobre:

- **Método de match NLP**: se foi `direct` (achado por dicionário curado), `embedding` (achado por similaridade semântica), `fuzzy` (match aproximado de strings) ou `fallback` (não achou tópico curado, usou só o input).
  - Se foi `embedding` ou `fuzzy` com similaridade < 0.7 ou se foi `fallback`, sugira ao usuário rodar `/add-termo` para curar variações daquele tópico e melhorar precisão futura.
- **Volume**: total e quebra por canal.
- **CSAT**: se houver dados, comente sobre distribuição (ex: "70% das conversas sobre X tiveram CSAT 1-2, sugerindo fricção").
- **Arquivos gerados**: cite os PNGs e o `amostras.txt` com seus paths.

Use formatação numérica brasileira: `1.234`, `12,3%`, `DD/MM/YYYY`.

## ETAPA 4: Próximos passos sugeridos

Após apresentar resultados, ofereça:

- "Quer que eu segmente por outra dimensão?" (canal, CSAT, semana)
- "Quer ver as mensagens completas que casaram?" (mostrar `amostras.txt`)
- "Quer comparar com outro tópico ou outro período?"
- Se método foi fraco: "Quer curar este tópico no dicionário? Rode `/add-termo`"

## Tratamento de erros

- Se script falhar em conectar ao MongoDB: sugira validar `.env` ou rodar `/setup`.
- Se 0 conversas: pode ser período sem dados, regex muito restrita, ou termo realmente ausente. Sugira:
  - Verificar se o tópico existe em `configs/topics/` via `/list-termos`
  - Tentar termo mais amplo (ex: "Desenrola" em vez de "Desenrola Brasil")
  - Confirmar período — talvez não há dados ainda nessa janela
- Se a primeira execução demora muito (3-5 min): é o download do modelo de embeddings (~480MB). Avise o usuário.
