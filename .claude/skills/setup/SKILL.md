---
name: setup
description: Cria venv, instala dependências e valida acesso ao MongoDB
disable-model-invocation: true
---

# /setup - Preparação do ambiente

Garante que o projeto está pronto para rodar buscas.

## ETAPA 1: Criar venv (se não existe)

Verifique se `.venv/` existe. Se não:

```bash
python -m venv .venv
```

## ETAPA 2: Instalar dependências

```bash
# Windows
.venv/Scripts/python.exe -m pip install --upgrade pip
.venv/Scripts/python.exe -m pip install -r requirements.txt

# Linux/Mac
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

⚠️ Aviso ao usuário: `sentence-transformers` baixa ~480MB de modelo na primeira execução. Pode levar alguns minutos. Se o usuário não quiser embeddings (busca vai funcionar só com dicionário + fuzzy), pode editar `requirements.txt` e remover a linha de `sentence-transformers`.

## ETAPA 3: Validar `.env`

Verifique se `.env` existe na raiz. Se não:

1. Pergunte se o usuário quer copiar do projeto irmão (`../analise_conversas_cx_claude_code/.env`).
2. Se sim, copie. Se não, mostre o `.env.example` e peça para preencher.

Variáveis obrigatórias:
- `MONGO_PRD_STRING_CONNECTION`
- `MONGO_PRD_DATABASE`
- `MONGO_PRD_COLLECTION`

## ETAPA 4: Smoke test de conexão

Rode um teste mínimo para validar que MongoDB está acessível:

```bash
.venv/Scripts/python.exe -c "
from dotenv import load_dotenv; load_dotenv()
import os
from pymongo import MongoClient
cs = os.getenv('MONGO_PRD_STRING_CONNECTION')
if 'authSource=&' in cs: cs = cs.replace('authSource=&', 'authSource=\$external&')
if 'tls=' not in cs: cs += ('&' if '?' in cs else '?') + 'tls=true&tlsAllowInvalidCertificates=true'
c = MongoClient(cs, serverSelectionTimeoutMS=15000)
print('OK:', c[os.getenv('MONGO_PRD_DATABASE')][os.getenv('MONGO_PRD_COLLECTION')].estimated_document_count())
"
```

Reporte o resultado. Se falhou, indique a causa provável (auth, rede, certificado).

## ETAPA 5: Pronto

Confirme que o ambiente está pronto. Mostre os tópicos curados disponíveis listando `configs/topics/*.yaml` e sugira `/buscar` como próximo passo.
