---
name: list-termos
description: Lista os tópicos curados disponíveis no dicionário NLP
disable-model-invocation: true
---

# /list-termos - Listar tópicos curados

Mostra ao usuário todos os tópicos atualmente em `configs/topics/*.yaml` para que ele saiba quais buscas terão expansão de alta precisão.

## ETAPA 1: Listar arquivos

Use Glob para listar `configs/topics/*.yaml`.

## ETAPA 2: Para cada tópico, ler e resumir

Para cada arquivo, leia o YAML e apresente uma linha em tabela:

| Slug | Canonical | Descrição | # Variações | # Conceitos relacionados |
|------|-----------|-----------|-------------|--------------------------|

Onde:
- `# Variações` = `len(variations)`
- `# Conceitos relacionados` = `len(related_concepts)`

## ETAPA 3: Sugerir ações

Ao final:
- "Quer adicionar um novo tópico? `/add-termo`"
- "Quer rodar uma busca? `/buscar`"
- Se a lista estiver vazia, oriente o usuário a criar o primeiro com `/add-termo` (mas note que o projeto já vem com `desenrola.yaml` como seed).
