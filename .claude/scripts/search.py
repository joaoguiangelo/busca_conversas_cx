#!/usr/bin/env python3
"""
Busca conversas no MongoDB por topico (linguagem natural) e gera insights.

Pipeline:
  1. Expande variacoes do topico via expand_terms.py (NLP)
  2. Consulta MongoDB com regex agregado em SERVICE_HISTORY.MESSAGE_TX
  3. Agrega com Pandas (canal, CSAT, dia)
  4. Gera graficos com Matplotlib + amostras de mensagens

Exemplos:
    python search.py --topic "Desenrola" --start-date 2026-05-01 --end-date 2026-05-31
    python search.py --topic "programa do governo para quitar dividas" \\
                     --start-date 2026-04-01 --end-date 2026-04-30 --channel WhatsApp
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from expand_terms import expand  # noqa: E402

PROJECT_ROOT = SCRIPT_DIR.parents[1]
load_dotenv(PROJECT_ROOT / ".env")

CHANNELS = ["WhatsApp", "Chat"]
FIXED_INTEGRATION = "AiAssistant"
UTC_OFFSET_HOURS = 3


def parse_args():
    p = argparse.ArgumentParser(description="Busca conversas por topico")
    p.add_argument("--topic", required=True, help="Topico em linguagem natural")
    p.add_argument("--start-date", required=True, help="YYYY-MM-DD")
    p.add_argument("--end-date", required=True, help="YYYY-MM-DD")
    p.add_argument("--channel", default="all", choices=["all", "WhatsApp", "Chat"])
    p.add_argument("--csat", default="all", help="CSAT: 'all' ou '1,2,3'")
    p.add_argument("--sample-messages", type=int, default=10)
    p.add_argument("--no-plots", action="store_true")
    p.add_argument("--output-dir", default=None)
    p.add_argument("--max-docs", type=int, default=20000, help="Limite de docs por canal")
    return p.parse_args()


def get_collection():
    cs = os.getenv("MONGO_PRD_STRING_CONNECTION")
    db = os.getenv("MONGO_PRD_DATABASE")
    coll = os.getenv("MONGO_PRD_COLLECTION")
    if not all([cs, db, coll]):
        print("ERRO: faltam variaveis de ambiente MONGO_PRD_STRING_CONNECTION / MONGO_PRD_DATABASE / MONGO_PRD_COLLECTION")
        sys.exit(1)
    if "authSource=&" in cs:
        cs = cs.replace("authSource=&", "authSource=$external&")
    if "tls=" not in cs:
        if "?" not in cs:
            sep = "?"
        elif cs.endswith("?") or cs.endswith("&"):
            sep = ""
        else:
            sep = "&"
        cs += sep + "tls=true&tlsAllowInvalidCertificates=true"
    client = MongoClient(cs, serverSelectionTimeoutMS=60000)
    return client, client[db][coll]


def parse_csat_filter(arg):
    if not arg or str(arg).lower() == "all":
        return None
    return [s.strip() for s in str(arg).split(",")]


def build_query(channel, start, end, big_regex, csat_values):
    q = {
        "PARTNER_INTEGRATION_ORIGEM_NM": FIXED_INTEGRATION,
        "PARTNER_CHANNEL_DS": channel,
        "CREATED_AT_DT": {"$gte": start, "$lte": end},
        "SERVICE_HISTORY": {
            "$elemMatch": {
                "MESSAGE_TX": {"$regex": big_regex, "$options": "i"},
            }
        },
    }
    if csat_values:
        q["PARTNER_CSAT_CD"] = {"$in": csat_values}
    return q


def fetch(channel, start, end, big_regex, csat_values, max_docs):
    client, coll = get_collection()
    q = build_query(channel, start, end, big_regex, csat_values)
    proj = {
        "_id": 1,
        "PARTNER_CHANNEL_DS": 1,
        "PARTNER_CSAT_CD": 1,
        "CREATED_AT_DT": 1,
        "SERVICE_HISTORY": 1,
    }
    docs = list(coll.find(q, proj).limit(max_docs))
    client.close()
    return docs


def to_dataframe(docs, big_regex):
    pat = re.compile(big_regex, re.I)
    rows = []
    for d in docs:
        match_msg, match_term = None, None
        for m in d.get("SERVICE_HISTORY", []) or []:
            txt = m.get("MESSAGE_TX") or ""
            mm = pat.search(txt)
            if mm:
                match_msg = txt
                match_term = mm.group(0)
                break
        created = d.get("CREATED_AT_DT")
        rows.append({
            "id": str(d.get("_id")),
            "canal": d.get("PARTNER_CHANNEL_DS"),
            "csat": d.get("PARTNER_CSAT_CD"),
            "data": created.date() if created else None,
            "msg_match": match_msg,
            "termo": match_term,
        })
    return pd.DataFrame(rows)


def aggregate(df):
    out = {"total": len(df)}
    if df.empty:
        return out
    out["por_canal"] = df["canal"].value_counts().to_dict()
    out["por_csat"] = (
        df["csat"].fillna("sem_csat").value_counts().sort_index().to_dict()
    )
    out["por_dia"] = df.groupby("data").size().to_dict()
    canal_csat = df.groupby(["canal", df["csat"].fillna("sem_csat")]).size().unstack(fill_value=0)
    out["por_canal_csat"] = {k: v.to_dict() for k, v in canal_csat.iterrows()}
    out["termos_encontrados"] = (
        df["termo"].dropna().str.lower().value_counts().head(20).to_dict()
    )
    return out


def fmt_int(n):
    return f"{int(n):,}".replace(",", ".")


def fmt_pct(p):
    return f"{p:.1f}%".replace(".", ",")


def print_summary(agg, expansion, args):
    print()
    print("=" * 60)
    print(f"  RESUMO  -  {expansion['canonical']}")
    print(f"  Periodo: {args.start_date} a {args.end_date}")
    print(f"  Canal:   {args.channel}")
    print("=" * 60)
    print(f"\nTotal de conversas: {fmt_int(agg['total'])}")
    if agg["total"] == 0:
        return

    print("\nPor canal:")
    for ch, n in sorted(agg["por_canal"].items(), key=lambda x: -x[1]):
        pct = (n / agg["total"]) * 100
        print(f"  {ch:<12} {fmt_int(n):>8}  ({fmt_pct(pct)})")

    print("\nPor CSAT:")
    for nota, n in agg["por_csat"].items():
        pct = (n / agg["total"]) * 100
        print(f"  Nota {nota!s:<8} {fmt_int(n):>8}  ({fmt_pct(pct)})")

    if agg.get("termos_encontrados"):
        print("\nTermos mais frequentes (top 10):")
        for term, n in list(agg["termos_encontrados"].items())[:10]:
            print(f"  {term[:40]:<40} {fmt_int(n):>6}")


def plot_all(df, output_dir, topic_name):
    if df.empty:
        return []
    paths = []
    plt.rcParams.update({"font.size": 10})

    # 1. Por canal
    fig, ax = plt.subplots(figsize=(8, 5))
    counts = df["canal"].value_counts()
    bars = ax.bar(counts.index.astype(str), counts.values, color=["#1f77b4", "#ff7f0e"])
    ax.set_title(f'Conversas sobre "{topic_name}" por canal')
    ax.set_ylabel("Quantidade")
    for b, v in zip(bars, counts.values):
        ax.text(b.get_x() + b.get_width() / 2, v, fmt_int(v), ha="center", va="bottom")
    plt.tight_layout()
    p = output_dir / "01_por_canal.png"
    fig.savefig(p, dpi=120)
    plt.close(fig)
    paths.append(p)

    # 2. Serie temporal por dia
    if df["data"].notna().any():
        fig, ax = plt.subplots(figsize=(11, 5))
        ts = df.groupby(["data", "canal"]).size().unstack(fill_value=0)
        ts.plot(ax=ax, marker="o")
        ax.set_title(f'Volume diario - "{topic_name}"')
        ax.set_xlabel("Data")
        ax.set_ylabel("Conversas")
        ax.grid(alpha=0.3)
        plt.xticks(rotation=30, ha="right")
        plt.tight_layout()
        p = output_dir / "02_serie_temporal.png"
        fig.savefig(p, dpi=120)
        plt.close(fig)
        paths.append(p)

    # 3. CSAT por canal
    if df["csat"].notna().any():
        fig, ax = plt.subplots(figsize=(8, 5))
        cs = df.dropna(subset=["csat"]).groupby(["csat", "canal"]).size().unstack(fill_value=0)
        cs.plot(kind="bar", ax=ax)
        ax.set_title(f'Distribuicao CSAT - "{topic_name}"')
        ax.set_xlabel("Nota CSAT")
        ax.set_ylabel("Conversas")
        plt.xticks(rotation=0)
        plt.tight_layout()
        p = output_dir / "03_csat.png"
        fig.savefig(p, dpi=120)
        plt.close(fig)
        paths.append(p)

    return paths


def write_samples(df, output_dir, args, n=10):
    samples = df.dropna(subset=["msg_match"]).head(n)
    p = output_dir / "amostras.txt"
    with open(p, "w", encoding="utf-8") as f:
        f.write(f'Top {len(samples)} mensagens que casaram com "{args.topic}"\n')
        f.write(f"Periodo: {args.start_date} a {args.end_date} | Canal: {args.channel}\n\n")
        for _, r in samples.iterrows():
            f.write(
                f'[{r["canal"]} | CSAT={r["csat"] or "?"} | data={r["data"]} | termo="{r["termo"]}"]\n'
            )
            f.write((r["msg_match"] or "")[:600])
            f.write("\n\n---\n\n")
    return p


def write_result_json(agg, expansion, args, output_dir):
    p = output_dir / "resultado.json"
    payload = {
        "busca": {
            "topico_input": args.topic,
            "topico_canonico": expansion["canonical"],
            "topico_arquivo": expansion["topic_file"],
            "metodo_nlp": expansion["method"],
            "similaridade": expansion["similarity"],
            "padroes_gerados": expansion["patterns"],
            "variacoes_consideradas": expansion["all_variations"],
            "periodo": f"{args.start_date} a {args.end_date}",
            "canal": args.channel,
            "csat_filtro": args.csat,
        },
        "agregacao": {
            **agg,
            "por_dia": {str(k): v for k, v in agg.get("por_dia", {}).items()},
        },
    }
    with open(p, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, default=str)
    return p


def main():
    args = parse_args()

    print(f'\n[1/4] Expandindo termo "{args.topic}" via NLP...')
    expansion = expand(args.topic)
    sim_str = (
        f" (similaridade {expansion['similarity']:.2f})"
        if expansion["similarity"] is not None
        else ""
    )
    print(f"  Topico identificado: {expansion['canonical']}")
    print(f"  Metodo: {expansion['method']}{sim_str}")
    print(f"  {len(expansion['patterns'])} padroes regex gerados:")
    for pat in expansion["patterns"][:5]:
        print(f"    - {pat}")
    if len(expansion["patterns"]) > 5:
        print(f"    ... +{len(expansion['patterns']) - 5} outros")

    big_regex = "|".join(f"(?:{p})" for p in expansion["patterns"])
    csat_values = parse_csat_filter(args.csat)

    print("\n[2/4] Consultando MongoDB...")
    start = datetime.strptime(args.start_date, "%Y-%m-%d") + timedelta(hours=UTC_OFFSET_HOURS)
    end = (
        datetime.strptime(args.end_date, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
        + timedelta(hours=UTC_OFFSET_HOURS)
    )
    channels = CHANNELS if args.channel == "all" else [args.channel]

    all_docs = []
    for ch in channels:
        docs = fetch(ch, start, end, big_regex, csat_values, args.max_docs)
        print(f"  [{ch}] {fmt_int(len(docs))} conversas")
        all_docs.extend(docs)
    print(f"  Total: {fmt_int(len(all_docs))} conversas")

    print("\n[3/4] Agregando com Pandas...")
    df = to_dataframe(all_docs, big_regex)
    agg = aggregate(df)
    print_summary(agg, expansion, args)

    print("\n[4/4] Salvando saidas...")
    out_dir = Path(args.output_dir) if args.output_dir else (
        PROJECT_ROOT / "reports" / datetime.now().strftime("%Y%m%d_%H%M%S")
    )
    out_dir.mkdir(parents=True, exist_ok=True)

    if not args.no_plots and not df.empty:
        for p in plot_all(df, out_dir, expansion["canonical"]):
            print(f"  grafico: {p}")
    if not df.empty:
        p = write_samples(df, out_dir, args, args.sample_messages)
        print(f"  amostras: {p}")
    p = write_result_json(agg, expansion, args, out_dir)
    print(f"  resultado: {p}")

    print(f"\nDiretorio: {out_dir}\n")


if __name__ == "__main__":
    main()
