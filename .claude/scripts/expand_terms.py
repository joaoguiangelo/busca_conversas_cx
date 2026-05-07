#!/usr/bin/env python3
"""
Expansao de termos via NLP: dicionario curado + embeddings multilingues.

Recebe um topico em linguagem natural (ex: "Desenrola Brasil", "programa do
governo para quitar dividas") e retorna uma lista de regex case-insensitive
para buscar variacoes no MongoDB.

Estrategia em camadas:
  1. Match direto: input normalizado bate com canonical/variations/related_concepts/keywords
  2. Match semantico: similaridade via sentence-transformers (>= 0.55)
  3. Match fuzzy: rapidfuzz token_set_ratio (>= 80) sobre canonical+variations
  4. Fallback ad-hoc: trata input como termo bruto

Uso direto:
    python expand_terms.py "Desenrola"
    python expand_terms.py "programa do governo para quitar dividas"
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TOPICS_DIR = PROJECT_ROOT / "configs" / "topics"

EMBEDDING_THRESHOLD = 0.55
FUZZY_THRESHOLD = 80


def remove_accents(s: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", s)
        if unicodedata.category(c) != "Mn"
    )


def normalize(s: str) -> str:
    return remove_accents(s.lower().strip())


def load_topics():
    if not TOPICS_DIR.exists():
        return []
    topics = []
    for path in sorted(TOPICS_DIR.glob("*.yaml")):
        with open(path, encoding="utf-8") as f:
            t = yaml.safe_load(f) or {}
        t["_file"] = path.name
        topics.append(t)
    return topics


def all_phrases(topic):
    out = []
    if topic.get("canonical"):
        out.append(topic["canonical"])
    out.extend(topic.get("variations", []) or [])
    out.extend(topic.get("related_concepts", []) or [])
    out.extend(topic.get("keywords", []) or [])
    return [p for p in out if p]


def find_topic_direct(user_input, topics):
    norm = normalize(user_input)
    for t in topics:
        for c in all_phrases(t):
            cn = normalize(c)
            if not cn:
                continue
            if cn == norm or cn in norm or norm in cn:
                return t
    return None


def find_topic_fuzzy(user_input, topics):
    try:
        from rapidfuzz import fuzz
    except ImportError:
        return None
    norm = normalize(user_input)
    best = (0, None)
    for t in topics:
        for c in all_phrases(t):
            score = fuzz.token_set_ratio(norm, normalize(c))
            if score > best[0]:
                best = (score, t)
    if best[0] >= FUZZY_THRESHOLD:
        return best[1], best[0] / 100.0
    return None


_MODEL = None


def _load_model():
    global _MODEL
    if _MODEL is not None:
        return _MODEL or None
    try:
        from sentence_transformers import SentenceTransformer
        _MODEL = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
    except Exception as e:
        print(f"  [aviso] embeddings indisponiveis: {e}", file=sys.stderr)
        _MODEL = False
    return _MODEL or None


def find_topic_embedding(user_input, topics, threshold=EMBEDDING_THRESHOLD):
    model = _load_model()
    if model is None:
        return None
    try:
        from sentence_transformers import util
    except ImportError:
        return None

    user_emb = model.encode(user_input, convert_to_tensor=True)
    best_score = 0.0
    best_topic = None
    for t in topics:
        cands = all_phrases(t)
        if not cands:
            continue
        cand_emb = model.encode(cands, convert_to_tensor=True)
        scores = util.cos_sim(user_emb, cand_emb)[0]
        m = float(scores.max())
        if m > best_score:
            best_score = m
            best_topic = t
    if best_score >= threshold:
        return best_topic, best_score
    return None


def build_regex_patterns(topic, user_input):
    """Constroi lista de regex (case-insensitive). Word boundary onde faz sentido."""
    patterns = []

    if topic.get("canonical"):
        patterns.append(r"\b" + re.escape(topic["canonical"]) + r"\b")

    for v in topic.get("variations", []) or []:
        patterns.append(r"\b" + re.escape(v) + r"\b")

    # Conceitos relacionados sao frases - sem word boundary estrito
    for r in topic.get("related_concepts", []) or []:
        patterns.append(re.escape(r))

    # Palavras-chave - permite sufixos (renegoci -> renegociacao, renegociar)
    for k in topic.get("keywords", []) or []:
        patterns.append(r"\b" + re.escape(k) + r"\w*")

    # Input do usuario sempre incluso
    patterns.append(re.escape(user_input))

    # Dedup case-insensitive
    seen = set()
    out = []
    for p in patterns:
        key = p.lower()
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def expand(user_input):
    """Pipeline principal. Retorna dict com topico identificado e padroes regex."""
    topics = load_topics()
    method = "fallback"
    similarity = None

    topic = find_topic_direct(user_input, topics)
    if topic is not None:
        method = "direct"
    else:
        emb = find_topic_embedding(user_input, topics)
        if emb is not None:
            topic, similarity = emb
            method = "embedding"
        else:
            fz = find_topic_fuzzy(user_input, topics)
            if fz is not None:
                topic, similarity = fz
                method = "fuzzy"

    if topic is None:
        topic = {
            "name": "__adhoc__",
            "canonical": user_input,
            "variations": [user_input],
            "keywords": [t for t in re.findall(r"\w{4,}", user_input)],
            "related_concepts": [],
        }

    patterns = build_regex_patterns(topic, user_input)

    return {
        "user_input": user_input,
        "topic_name": topic.get("name"),
        "topic_file": topic.get("_file"),
        "canonical": topic.get("canonical"),
        "method": method,
        "similarity": similarity,
        "patterns": patterns,
        "all_variations": (topic.get("variations") or []) + (topic.get("related_concepts") or []),
    }


def main():
    if len(sys.argv) < 2:
        print('Uso: expand_terms.py "topico"')
        sys.exit(1)
    user_input = " ".join(sys.argv[1:])
    result = expand(user_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
