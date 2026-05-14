"""
compute_irr.py
==============
Computes intercoder reliability for the 250-tweet hand-coded sample described
in §4.2 of the thesis (Table 4.1) and, optionally, the LLM-vs-human comparison
in §4.4 (Table 4.2).

Implements Cohen's κ on each categorical field (primary_frame, issue, valence,
primary_antagonist) and mean per-tweet Jaccard on the multi-label fields
(secondary_frames, secondary_antagonists). Following Riff et al. (2019), κ ≥
0.80 is treated as confirmatory, 0.67–0.80 as exploratory, 0.40–0.67 as
borderline.

The primary_antagonist and secondary_antagonists fields were resolved by
consensus during the second hand-coding round (§4.1, §4.2), so independent
human-vs-human reliability is not reported on them. The LLM-vs-human
comparison reports them honestly.

USAGE
-----
    python compute_irr.py \
        --gold-me gold_coder_a.csv \
        --gold-co gold_coder_b.csv

    # Include LLM-vs-human comparison (requires frame_codes populated)
    python compute_irr.py \
        --gold-me gold_coder_a.csv \
        --gold-co gold_coder_b.csv \
        --db ../tweets.db --include-llm
"""
from __future__ import annotations
import argparse
import csv
import json
import math
import sqlite3
from collections import Counter
from pathlib import Path


# ---------------------------------------------------------------------------
# CSV loading
# ---------------------------------------------------------------------------
def parse_list_field(s):
    """Parse the multi-label list fields. Handles JSON arrays, Python-ish
    list strings, and bare empty strings."""
    if s is None:
        return set()
    s = (s or "").strip()
    if not s or s == "[]":
        return set()
    try:
        x = json.loads(s)
        if isinstance(x, list):
            return set(x)
    except json.JSONDecodeError:
        pass
    inner = s.strip("[]")
    return {p.strip().strip("'\"") for p in inner.split(",") if p.strip()}


def load_coding(path):
    """Read a coder's CSV file into {tweet_id: {field: value}}."""
    out = {}
    # utf-8-sig handles Excel-on-Windows CSV exports with a BOM.
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            tid = r["tweet_id"].strip()
            out[tid] = {
                "primary_frame": (r.get("primary_frame") or "").strip() or None,
                "secondary_frames": parse_list_field(r.get("secondary_frames")),
                "issue": (r.get("issue") or "").strip() or None,
                "primary_antagonist": (r.get("primary_antagonist") or "").strip() or "none",
                "secondary_antagonists": parse_list_field(r.get("secondary_antagonists")),
                "valence": (r.get("valence") or "").strip() or None,
                "confidence": int(r["confidence"]) if r.get("confidence", "").strip().isdigit() else None,
            }
    return out


def load_llm_coding(db_path, tweet_ids):
    """Pull LLM frame codes for the supplied tweet_ids from the database."""
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    placeholders = ",".join("?" * len(tweet_ids))
    out = {}
    rows = con.execute(f"""
        SELECT tweet_id, primary_frame, secondary_frames, issue,
               primary_antagonist, secondary_antagonists, valence, confidence
        FROM frame_codes
        WHERE tweet_id IN ({placeholders}) AND error IS NULL
    """, tweet_ids).fetchall()
    for r in rows:
        out[r[0]] = {
            "primary_frame": r[1],
            "secondary_frames": parse_list_field(r[2]),
            "issue": r[3],
            "primary_antagonist": r[4] or "none",
            "secondary_antagonists": parse_list_field(r[5]),
            "valence": r[6],
            "confidence": r[7],
        }
    con.close()
    return out


# ---------------------------------------------------------------------------
# Reliability statistics
# ---------------------------------------------------------------------------
def cohen_kappa(a, b):
    """Cohen's κ on two equal-length sequences of categorical labels."""
    n = len(a)
    if n == 0:
        return float("nan"), float("nan")
    agree = sum(1 for x, y in zip(a, b) if x == y)
    po = agree / n
    ca, cb = Counter(a), Counter(b)
    cats = set(a) | set(b)
    pe = sum((ca[c] / n) * (cb[c] / n) for c in cats)
    kappa = (po - pe) / (1 - pe) if pe < 1 else 1.0
    return po, kappa


def mean_jaccard(pairs):
    """Mean per-pair Jaccard similarity over a list of (set_a, set_b) pairs."""
    if not pairs:
        return float("nan")
    scores = []
    for sa, sb in pairs:
        if not sa and not sb:
            scores.append(1.0)       # both empty = perfect agreement
        else:
            scores.append(len(sa & sb) / len(sa | sb))
    return sum(scores) / len(scores)


def norm_label(v):
    """Normalize None / empty to a single sentinel so κ treats them uniformly."""
    return v if v else "NULL"


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------
def interpret_kappa(k):
    if math.isnan(k):
        return "n/a"
    if k >= 0.80:
        return "confirmatory"
    if k >= 0.67:
        return "exploratory"
    if k >= 0.40:
        return "borderline"
    return "below threshold"


def compute_pairwise(coder1, coder2, label1, label2, ids):
    """Compute and print reliability for two coders on the shared tweet_ids."""
    print(f"\n=== {label1} vs {label2}   (n = {len(ids)}) ===")
    print(f"{'Field':<28}{'Raw agreement':>16}{'κ / Jaccard':>14}{'Interpretation':>18}")
    print("-" * 76)

    for field in ["primary_frame", "issue", "primary_antagonist", "valence"]:
        a = [norm_label(coder1[i][field]) for i in ids]
        b = [norm_label(coder2[i][field]) for i in ids]
        po, k = cohen_kappa(a, b)
        print(f"{field:<28}{po:>16.3f}{k:>14.3f}{interpret_kappa(k):>18}")

    for field in ["secondary_frames", "secondary_antagonists"]:
        pairs = [(coder1[i][field], coder2[i][field]) for i in ids]
        j = mean_jaccard(pairs)
        interp = "acceptable" if j >= 0.60 else "weak"
        print(f"{field+' (Jaccard)':<28}{'—':>16}{j:>14.3f}{interp:>18}")

    # Confidence correlation (Pearson r), informational only
    pairs_conf = [(coder1[i]["confidence"], coder2[i]["confidence"]) for i in ids
                  if coder1[i]["confidence"] is not None
                  and coder2[i]["confidence"] is not None]
    if pairs_conf:
        xs = [p[0] for p in pairs_conf]
        ys = [p[1] for p in pairs_conf]
        mx, my = sum(xs)/len(xs), sum(ys)/len(ys)
        num = sum((x-mx)*(y-my) for x, y in pairs_conf)
        den = (sum((x-mx)**2 for x in xs)**0.5) * (sum((y-my)**2 for y in ys)**0.5)
        r = num / den if den else 0.0
        print(f"{'confidence (Pearson r)':<28}{'—':>16}{r:>14.3f}{'descriptive':>18}")


def confusion_top(coder_gold, coder_candidate, ids, label_gold="gold", label_cand="cand"):
    """Report the most common (gold_label, candidate_label) disagreements."""
    print(f"\nTop primary_frame disagreements: {label_gold} → {label_cand}")
    c = Counter()
    for i in ids:
        a = norm_label(coder_gold[i]["primary_frame"])
        b = norm_label(coder_candidate[i]["primary_frame"])
        if a != b:
            c[(a, b)] += 1
    print(f"  {label_gold:>6s} → {label_cand:<6s}  n")
    for (g, k), n in c.most_common(10):
        print(f"  {g:>6s} → {k:<6s}  {n}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gold-me", required=True, help="Path to coder A's CSV")
    parser.add_argument("--gold-co", required=True, help="Path to coder B's CSV")
    parser.add_argument("--db", help="Path to tweets.db (only required with --include-llm)")
    parser.add_argument("--include-llm", action="store_true",
                        help="Also compute LLM-vs-human reliability (Table 4.2)")
    args = parser.parse_args()

    me = load_coding(args.gold_me)
    co = load_coding(args.gold_co)
    shared = sorted(set(me) & set(co))
    print(f"Loaded {len(me)} rows from coder A, {len(co)} from coder B.")
    print(f"Shared tweet_ids: {len(shared)}.")

    # Table 4.1 — human-vs-human
    compute_pairwise(me, co, "Coder A", "Coder B", shared)

    if args.include_llm:
        if not args.db:
            raise SystemExit("--include-llm requires --db")
        llm = load_llm_coding(args.db, shared)
        ids_llm = [i for i in shared if i in llm]
        n_dropped = len(shared) - len(ids_llm)
        print(f"\nLLM successfully coded {len(ids_llm)} of {len(shared)} gold tweets "
              f"({n_dropped} failed and are excluded).")

        # Table 4.2 — LLM-vs-human (against both coders)
        compute_pairwise(llm, me, "LLM", "Coder A", ids_llm)
        compute_pairwise(llm, co, "LLM", "Coder B", ids_llm)

        # Confusion: where the LLM disagrees with Coder A
        confusion_top(me, llm, ids_llm, label_gold="A", label_cand="LLM")


if __name__ == "__main__":
    main()
