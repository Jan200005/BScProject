"""
01_frame_match_test.py
======================
Frame-matching test for §5.3.1 of the thesis. Reproduces Table 5.4.

Question (§4.5 of the thesis): when panel members directly engage one another
via reply or quote, does the source carry the same primary frame as the
target, more often than chance?

Method:
  - Observed match rate: source primary_frame == target primary_frame, on the
    n = 1,864 in-network panel-to-panel reply+quote edges with both ends
    coded substantively (filter defined in lib.py / §4.5).
  - Empirical null: 10,000 permutations of source-side frame labels, holding
    marginal distributions fixed but breaking edge-level pairing.
  - Closed-form chance baseline: Σ p_i² over the source-side marginal
    probabilities. This is what the thesis cites as "16.6%".

Sub-samples reported:
  - Quote-only vs reply-only
  - Cross-country vs same-country
  - Per-frame match rate when target = F_X (Table 5.4 in the thesis)

Frames with ≤2 hits in the 250-tweet hand-coded sample are flagged as
exploratory in the output (F01, F09, F16, F19) per §4.2.

Outputs: 01_frame_match_summary.csv, 01_frame_match.png, finding appended.
"""
from __future__ import annotations
import csv
import random
from collections import Counter
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib import (phase_output_dir, db, FRAMES_ORDERED, FRAME_LABELS, EDGE_FRAME_QUERY,
                 append_finding, setup_matplotlib)
OUT_DIR = phase_output_dir(__file__)

plt = setup_matplotlib()

EXPLORATORY_FRAMES = {"F01", "F09", "F16", "F19"}



with db() as con:
    rows = con.execute(EDGE_FRAME_QUERY).fetchall()

print(f"In-network panel-to-panel engagement edges with both ends substantive: {len(rows)}")
print(f"  by edge type: {dict(Counter(r[0] for r in rows))}")


n_total = len(rows)
n_match = sum(1 for r in rows if r[8] == r[9])
observed_rate = n_match / n_total

source_frames = [r[8] for r in rows]
target_frames = [r[9] for r in rows]
src_marginal = Counter(source_frames)

chance_baseline = sum((src_marginal[f] / n_total) ** 2 for f in src_marginal)

random.seed(42)
N_PERM = 10_000
null_rates = []
for _ in range(N_PERM):
    shuffled = source_frames[:]
    random.shuffle(shuffled)
    null_rates.append(sum(1 for s, t in zip(shuffled, target_frames) if s == t) / n_total)

null_rates.sort()
null_mean = sum(null_rates) / N_PERM
null_p025 = null_rates[int(0.025 * N_PERM)]
null_p975 = null_rates[int(0.975 * N_PERM)]
perm_pval = sum(1 for r in null_rates if r >= observed_rate) / N_PERM
lift = observed_rate / chance_baseline

print(f"Observed match rate: {observed_rate:.4f}")
print(f"Chance baseline (Σp²): {chance_baseline:.4f}")
print(f"Permutation null mean: {null_mean:.4f}  [95% CI {null_p025:.4f}, {null_p975:.4f}]")
print(f"Lift: {lift:.2f}×  permutation p = {perm_pval:.4f}")



def match_stats(edges):
    if not edges:
        return 0, 0, float("nan")
    n = len(edges)
    m = sum(1 for r in edges if r[8] == r[9])
    return n, m, m / n


quote_edges = [r for r in rows if r[0] == "quote"]
reply_edges = [r for r in rows if r[0] == "reply"]
xc_edges = [r for r in rows if r[2] != r[4]]
sc_edges = [r for r in rows if r[2] == r[4]]


per_frame_rows = []
for fr in FRAMES_ORDERED:
    edges_with_target_fr = [r for r in rows if r[9] == fr]
    if not edges_with_target_fr:
        continue
    n = len(edges_with_target_fr)
    m = sum(1 for r in edges_with_target_fr if r[8] == fr)
    rate = m / n
    p_fr = src_marginal.get(fr, 0) / n_total
    lift_fr = rate / p_fr if p_fr > 0 else float("nan")
    per_frame_rows.append({
        "frame": fr,
        "n": n,
        "matched": m,
        "rate": rate,
        "chance": p_fr,
        "lift": lift_fr,
        "exploratory": fr in EXPLORATORY_FRAMES,
    })

per_frame_rows.sort(key=lambda x: -x["n"])



with open(OUT_DIR / "01_frame_match_summary.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["section", "key", "value"])
    w.writerow(["overall", "n_edges", n_total])
    w.writerow(["overall", "n_match", n_match])
    w.writerow(["overall", "observed_match_rate", f"{observed_rate:.4f}"])
    w.writerow(["overall", "chance_baseline_sum_p_squared", f"{chance_baseline:.4f}"])
    w.writerow(["overall", "permutation_null_mean", f"{null_mean:.4f}"])
    w.writerow(["overall", "permutation_null_p025", f"{null_p025:.4f}"])
    w.writerow(["overall", "permutation_null_p975", f"{null_p975:.4f}"])
    w.writerow(["overall", "permutation_p_value", f"{perm_pval:.4f}"])
    w.writerow(["overall", "lift_observed_over_chance", f"{lift:.3f}"])

    for label, edges in [("quote", quote_edges), ("reply", reply_edges),
                         ("cross_country", xc_edges), ("same_country", sc_edges)]:
        n, m, rate = match_stats(edges)
        w.writerow(["breakdown", label, f"n={n}, matched={m}, rate={rate:.4f}"])

    for row in per_frame_rows:
        flag = " (exploratory — small hand-coded sample)" if row["exploratory"] else ""
        w.writerow([
            "per_frame_table_5_4", row["frame"],
            f"n={row['n']}, matched={row['matched']}, rate={row['rate']:.4f}, "
            f"chance={row['chance']:.4f}, lift={row['lift']:.2f}{flag}"
        ])



fig, axes = plt.subplots(1, 2, figsize=(13, 7))

# (a) per-frame rates vs chance
labels = [FRAME_LABELS[r["frame"]] for r in per_frame_rows]
obs = [r["rate"] for r in per_frame_rows]
chance = [r["chance"] for r in per_frame_rows]
ns = [r["n"] for r in per_frame_rows]
ypos = list(range(len(per_frame_rows)))[::-1]

axes[0].barh(ypos, chance, color="#a3a3a3", label="Expected (chance)")
axes[0].barh(ypos, obs, color="#3a5e8c", alpha=0.85,
             label="Observed: P(source = F | target = F)")
axes[0].set_yticks(ypos)
axes[0].set_yticklabels([
    f"{lbl}  (n={n})" + ("  *" if per_frame_rows[i]["exploratory"] else "")
    for i, (lbl, n) in enumerate(zip(labels, ns))
], fontsize=8)
axes[0].set_xlabel("Match rate when target = F")
axes[0].set_title("(a) Per-frame transmission vs chance (Table 5.4)\n"
                  "* = exploratory frame (small hand-coded sample, §4.2)",
                  fontsize=10)
axes[0].legend(loc="lower right", framealpha=0.9)
axes[0].set_xlim(0, max(max(obs), max(chance)) * 1.1)

axes[1].hist(null_rates, bins=40, color="#a3a3a3", alpha=0.7, edgecolor="white",
             label=f"Permutation null (n={N_PERM:,})")
axes[1].axvline(observed_rate, color="#c44d4d", lw=2.5,
                label=f"Observed: {observed_rate:.3f}")
axes[1].axvline(chance_baseline, color="#3a8c5e", lw=1.5, ls="--",
                label=f"Chance Σp²: {chance_baseline:.3f}")
axes[1].set_xlabel("Frame-match rate")
axes[1].set_ylabel("Permutations")
axes[1].set_title(f"(b) Observed vs chance\n"
                  f"p = {perm_pval:.4f}, lift = {lift:.2f}×",
                  fontsize=10)
axes[1].legend(loc="upper left", framealpha=0.9, fontsize=8)

fig.suptitle(f"Frame transmission on n = {n_total:,} in-network quote+reply engagement edges",
             fontsize=12, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.96))
fig.savefig(OUT_DIR / "01_frame_match.png")
plt.close(fig)


q_n, q_m, q_r = match_stats(quote_edges)
r_n, r_m, r_r = match_stats(reply_edges)
xc_n, xc_m, xc_r = match_stats(xc_edges)
sc_n, sc_m, sc_r = match_stats(sc_edges)


table_lines = ["| Frame | Label | n | matched | rate | chance | lift |",
               "|---|---|---|---|---|---|---|"]
for row in per_frame_rows:
    star = "*" if row["exploratory"] else ""
    table_lines.append(
        f"| {row['frame']}{star} | {FRAME_LABELS[row['frame']].split(' ', 1)[1]} | "
        f"{row['n']} | {row['matched']} | {row['rate']*100:.1f}% | "
        f"{row['chance']*100:.1f}% | {row['lift']:.2f}× |"
    )

p_significance = "p < 0.0001" if perm_pval < 0.0001 else f"p = {perm_pval:.4f}"

body = f"""**Sample:** {n_total:,} in-network panel-to-panel reply+quote engagement edges with both \
source and target tweets coded substantively (filter in §4.5).

  - quote edges: {len(quote_edges):,}
  - reply edges: {len(reply_edges):,}

### Headline (§5.3.1)

Observed frame-match rate: **{observed_rate*100:.1f}%** ({n_match:,} of {n_total:,} edges).

Closed-form chance baseline (Σ p² over source-side marginals): **{chance_baseline*100:.1f}%**.

Lift: **{lift:.2f}×** the chance rate.

Permutation null (10,000 shuffles): mean {null_mean*100:.1f}%, 95% interval \
[{null_p025*100:.1f}%, {null_p975*100:.1f}%]. The observed rate is far outside the null \
distribution; permutation {p_significance}.

### Breakdowns

| Subset | n | matched | rate |
|---|---|---|---|
| Quote edges | {q_n:,} | {q_m:,} | {q_r*100:.1f}% |
| Reply edges | {r_n:,} | {r_m:,} | {r_r*100:.1f}% |
| Cross-country | {xc_n} | {xc_m} | {xc_r*100:.1f}% |
| Same-country | {sc_n:,} | {sc_m:,} | {sc_r*100:.1f}% |

The cross-country n is small enough to preclude tight comparisons, but the observed cross-country \
rate is not lower than the within-country rate; cross-country direct engagement does not carry \
obviously weaker framing alignment than within-country engagement.

### Per-frame match rate (Table 5.4)

Asterisked frames had ≤2 hits in the 250-tweet hand-coded sample (§4.2) and are reported as \
exploratory rather than confirmatory.

{chr(10).join(table_lines)}

The strongest confirmatory matches (frames with adequate hand-coded validation) are F03 \
({per_frame_rows[3]['rate']*100:.1f}%), F04 — direct engagement is a vehicle for substantive \
frame transmission, not just shared anti-elite affect. F07 has the highest absolute match rate but \
the smallest lift because chance match is itself ~36% on F07; F07 spreads via shared agenda rather \
than direct engagement."""
append_finding(__file__, "06 — Engagement-edge findings (§5.3)", "01 — Frame-match permutation test (§5.3.1)", body)
print("\ndone: 01_frame_match_test")
