---
name: add-termo
description: Adiciona um novo tópico curado ao dicionário NLP (configs/topics/*.yaml)
disable-model-invocation: true
---

# /add-termo - Adicionar tópico ao dicionário curado

Cria ou atualiza um arquivo em `configs/topics/<nome>.yaml`. Quanto mais rico o dicionário, melhor a precisão das buscas (sem precisar de LLM em runtime).

## Quando usar

- Após uma busca cair em método `fallback` (não achou tópico curado).
- Após uma busca via `embedding`/`fuzzy` com similaridade baixa (<0.7).
- Quando você antecipa um tema recorrente que merece curadoria (ex: novo produto, novo programa).

## ETAPA 1: Identificar o tópico

Pergunte ao usuário:
1. **Nome canônico** (uma única forma "oficial" — ex: "Desenrola Brasil", "PIX", "Cartão de Crédito Neon")
2. **Slug** (sem acentos, snake_case — vira o nome do arquivo. Ex: `desenrola`, `pix`, `cartao_credito_neon`)
3. **Variações diretas do nome** (sinônimos exatos, abreviações, erros comuns de escrita)
4. **Conceitos relacionados** (paráfrases, descrições — frases que pessoas usam sem saber o nome oficial)
5. **Palavras-chave** (raízes/lemas para fuzzy match — opcional)

## ETAPA 2: Gerar o YAML

Crie `configs/topics/<slug>.yaml` no formato:

```yaml
name: <slug>
description: <descrição curta para humanos>
canonical: "<Nome canônico oficial>"

# Variações exatas do nome - usadas com word boundary
variations:
  - "variacao 1 sem acento"
  - "variacao 2"
  - ...

# Conceitos relacionados - frases que descrevem o assunto sem nomeá-lo
related_concepts:
  - "frase descritiva 1"
  - "frase descritiva 2"
  - ...

# Palavras-chave para fuzzy/regex (raízes que pegam sufixos)
keywords:
  - palavra_raiz
  - ...
```

**Boas práticas**:
- **Sem acentos** nas variations e related_concepts (matching é normalizado para sem acentos).
- **Lowercase** em todas as entradas.
- **Variations**: nomes próprios e termos exatos. Use word boundary, então "pix" só casa "pix" inteiro, não "pixel".
- **Related concepts**: frases descritivas. Sem word boundary, podem aparecer no meio de mensagens longas.
- **Keywords**: raízes que aceitam sufixos (ex: `negoci` casa "negociar", "negociação", "negociado"). Use com parcimônia para evitar falsos positivos.

## ETAPA 3: Testar a expansão

Rode o expander direto e mostre ao usuário quais padrões serão gerados:

```bash
.venv/Scripts/python.exe .claude/scripts/expand_terms.py "<termo de teste>"
```

Confira se:
- O `topic_name` retornado bate com o slug criado.
- O `method` é `direct`.
- A lista de `patterns` cobre as variações esperadas.

## ETAPA 4: Sugerir próxima ação

Após adicionar, sugira ao usuário rodar `/buscar` com aquele tópico para validar a curadoria contra dados reais.

## Exemplo completo

Para o tópico "Desenrola Brasil", o YAML resultante (já presente em `configs/topics/desenrola.yaml`):

```yaml
name: desenrola
description: Programa do governo federal para renegociacao de dividas
canonical: "Desenrola Brasil"

variations:
  - "desenrola brasil"
  - "desenrola familias"
  - "programa desenrola"
  - "desenrola"

related_concepts:
  - "programa do governo para quitar"
  - "renegociacao do governo"
  - "limpar nome programa governo"

keywords:
  - desenrola
```
