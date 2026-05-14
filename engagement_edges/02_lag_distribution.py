"""
02_lag_distribution.py
======================
Lag distribution test for §5.3.2 of the thesis.

Question (§4.5): if the elevated frame-match rate is the signature of direct
temporal cascade, matching engagement edges should have systematically shorter
lags than non-matching ones. If it is the signature of shared agenda, the
timing distributions should be statistically indistinguishable.

Method:
  - Compare matching-edge lag distribution to non-matching-edge lag distribution
    over the same 1,864 in-network panel-to-panel reply+quote edges.
  - Two-sided Mann-Whitney U test (rank-sum; no normality assumption; robust
    to the heavy right tail).
  - Bootstrap 95% CI on the difference of medians.

The thesis (§5.3.2) reports: median matching 2.1 min, median non-matching 1.1
min, Mann-Whitney p = 0.056, difference of medians +0.95 min [CI +0.1, +2.2].
The matching-faster-than-non-matching direction is wrong for the cascade
reading; signal is substantively trivial regardless of significance.

Outputs: 02_lag_distribution.csv, 02_lag_distribution.png, finding appended.
"""
from __future__ import annotations
import csv
import math
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib import (phase_output_dir, db, EDGE_FRAME_QUERY, append_finding,
                 setup_matplotlib)
OUT_DIR = phase_output_dir(__file__)

plt = setup_matplotlib()
import numpy as np


with db() as con:
    rows = con.execute(EDGE_FRAME_QUERY).fetchall()

with_lag = [r for r in rows if r[7] is not None and r[7] >= 0]
print(f"Edges with non-negative lag data: {len(with_lag)} of {len(rows)}")

matching = [r for r in with_lag if r[8] == r[9]]
nonmatching = [r for r in with_lag if r[8] != r[9]]
match_lags = sorted(r[7] / 60.0 for r in matching)
nonmatch_lags = sorted(r[7] / 60.0 for r in nonmatching)

print(f"Matching edges: {len(matching)}")
print(f"Non-matching edges: {len(nonmatching)}")


def quantile(sorted_vals, q):
    if not sorted_vals:
        return float("nan")
    idx = min(len(sorted_vals) - 1, max(0, int(q * len(sorted_vals))))
    return sorted_vals[idx]


def lag_stats(name, vals):
    return {
        "name": name,
        "n": len(vals),
        "median": quantile(vals, 0.5),
        "p25": quantile(vals, 0.25),
        "p75": quantile(vals, 0.75),
        "p95": quantile(vals, 0.95),
        "mean": sum(vals) / len(vals) if vals else float("nan"),
    }


m_stats = lag_stats("matching", match_lags)
nm_stats = lag_stats("nonmatching", nonmatch_lags)
median_diff = m_stats["median"] - nm_stats["median"]



def mann_whitney_u(a, b):
    """Returns (U, two-sided p via normal approximation, rank-biserial r)."""
    n_a, n_b = len(a), len(b)
    if n_a == 0 or n_b == 0:
        return float("nan"), float("nan"), float("nan")

    combined = sorted([(v, 0) for v in a] + [(v, 1) for v in b])
    ranks = [0.0] * len(combined)
    i = 0
    while i < len(combined):
        j = i
        while j + 1 < len(combined) and combined[j + 1][0] == combined[i][0]:
            j += 1
        avg_rank = (i + j + 2) / 2
        for k in range(i, j + 1):
            ranks[k] = avg_rank
        i = j + 1

    rank_sum_a = sum(r for r, (_, g) in zip(ranks, combined) if g == 0)
    U_a = rank_sum_a - n_a * (n_a + 1) / 2
    U_b = n_a * n_b - U_a
    U = min(U_a, U_b)

    mu = n_a * n_b / 2
    sigma = math.sqrt(n_a * n_b * (n_a + n_b + 1) / 12)
    if sigma == 0:
        return U, float("nan"), float("nan")
    z = (U - mu) / sigma

    from math import erf
    p_two_sided = 2 * (1 - 0.5 * (1 + erf(abs(z) / math.sqrt(2))))

    # Rank-biserial r = 1 - (2U_a / (n_a * n_b))  with sign convention:
    # positive r means group a tends to be HIGHER ranked (later in time)
    r = 1 - (2 * U_a / (n_a * n_b))
    return U, p_two_sided, r


U, p_mw, rb_r = mann_whitney_u(match_lags, nonmatch_lags)



random.seed(123)
N_BOOT = 2000
boot_diffs = []
for _ in range(N_BOOT):
    sa = sorted(random.choices(match_lags, k=len(match_lags)))
    sb = sorted(random.choices(nonmatch_lags, k=len(nonmatch_lags)))
    boot_diffs.append(quantile(sa, 0.5) - quantile(sb, 0.5))
boot_diffs.sort()
ci_low = boot_diffs[int(0.025 * N_BOOT)]
ci_high = boot_diffs[int(0.975 * N_BOOT)]





with open(OUT_DIR / "02_lag_distribution.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["section", "key", "value"])
    for d in (m_stats, nm_stats):
        w.writerow(["overall", f"{d['name']}_n", d["n"]])
        w.writerow(["overall", f"{d['name']}_median_min", f"{d['median']:.2f}"])
        w.writerow(["overall", f"{d['name']}_p25_min", f"{d['p25']:.2f}"])
        w.writerow(["overall", f"{d['name']}_p75_min", f"{d['p75']:.2f}"])
        w.writerow(["overall", f"{d['name']}_p95_min", f"{d['p95']:.2f}"])
        w.writerow(["overall", f"{d['name']}_mean_min", f"{d['mean']:.2f}"])
    w.writerow(["test", "median_diff_min", f"{median_diff:+.2f}"])
    w.writerow(["test", "median_diff_ci_low", f"{ci_low:+.2f}"])
    w.writerow(["test", "median_diff_ci_high", f"{ci_high:+.2f}"])
    w.writerow(["test", "mann_whitney_U", U])
    w.writerow(["test", "mann_whitney_p_two_sided", f"{p_mw:.4f}"])
    w.writerow(["test", "rank_biserial_r", f"{rb_r:.3f}"])



fig, axes = plt.subplots(1, 2, figsize=(12, 5.5))


def cdf(vals):
    if not vals:
        return [], []
    xs = sorted(vals)
    ys = [(i + 1) / len(xs) for i in range(len(xs))]
    return xs, ys


m_x, m_y = cdf(match_lags)
nm_x, nm_y = cdf(nonmatch_lags)

axes[0].plot(m_x, m_y, color="#3a8c5e", lw=2,
             label=f"Frame-matching ({len(match_lags):,})")
axes[0].plot(nm_x, nm_y, color="#c44d4d", lw=2,
             label=f"Frame-non-matching ({len(nonmatch_lags):,})")
axes[0].axvline(m_stats["median"], color="#3a8c5e", ls="--", lw=0.8, alpha=0.7)
axes[0].axvline(nm_stats["median"], color="#c44d4d", ls="--", lw=0.8, alpha=0.7)
axes[0].set_xscale("log")
axes[0].set_xlim(0.01, max(max(match_lags), max(nonmatch_lags)) * 1.1)
axes[0].set_xlabel("Lag (minutes, log scale)")
axes[0].set_ylabel("Cumulative share of edges")

sig_label = ("p < 0.001" if p_mw < 0.001 else
             "p < 0.01" if p_mw < 0.01 else
             "p < 0.05" if p_mw < 0.05 else
             f"p = {p_mw:.3f}" + (" (n.s.)" if p_mw >= 0.05 else ""))
axes[0].set_title(f"(a) Lag CDF\n"
                  f"Medians: matching {m_stats['median']:.1f} min, "
                  f"non-matching {nm_stats['median']:.1f} min\n"
                  f"Mann-Whitney {sig_label}",
                  fontsize=10)
axes[0].legend(loc="lower right", framealpha=0.9)
axes[0].grid(True, ls=":", alpha=0.3)

# (b) bootstrap distribution of the median difference
axes[1].hist(boot_diffs, bins=40, color="#a3a3a3", alpha=0.8, edgecolor="white")
axes[1].axvline(0, color="#1a1a1a", lw=1)
axes[1].axvline(median_diff, color="#c44d4d", lw=2,
                label=f"Observed: {median_diff:+.2f} min")
axes[1].axvline(ci_low, color="#1a1a1a", lw=0.8, ls="--")
axes[1].axvline(ci_high, color="#1a1a1a", lw=0.8, ls="--",
                label=f"95% CI [{ci_low:+.2f}, {ci_high:+.2f}]")
axes[1].set_xlabel("Median difference (matching − non-matching, minutes)")
axes[1].set_ylabel("Bootstrap resamples")
axes[1].set_title(f"(b) Bootstrap CI on median difference\n"
                  f"{N_BOOT:,} resamples",
                  fontsize=10)
axes[1].legend(loc="upper left", framealpha=0.9, fontsize=8)

fig.suptitle("Lag distribution: frame-matching vs frame-non-matching engagement edges",
             fontsize=12, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.96))
fig.savefig(OUT_DIR / "02_lag_distribution.png")
plt.close(fig)



direction_text = (
    "Matching edges are SLIGHTLY SLOWER than non-matching ones — the wrong "
    "direction for cascade."
    if m_stats["median"] > nm_stats["median"]
    else "Matching edges are slightly faster than non-matching ones."
)

body = f"""**Question (§4.5):** if the elevated match rate (script 01) were the signature of \
temporal cascade, matching engagement edges should be systematically faster than non-matching \
ones. If it is the signature of shared agenda, timing should be indistinguishable.

**Sample:** {len(with_lag):,} in-network panel-to-panel quote+reply engagement edges with \
non-negative lag data and both ends substantively coded.

### Result (§5.3.2)

| | Matching | Non-matching |
|---|---|---|
| n | {m_stats['n']:,} | {nm_stats['n']:,} |
| Median lag | **{m_stats['median']:.2f} min** | **{nm_stats['median']:.2f} min** |
| 25th percentile | {m_stats['p25']:.2f} min | {nm_stats['p25']:.2f} min |
| 75th percentile | {m_stats['p75']:.2f} min | {nm_stats['p75']:.2f} min |
| 95th percentile | {m_stats['p95']:.2f} min | {nm_stats['p95']:.2f} min |
| Mean lag | {m_stats['mean']:.2f} min | {nm_stats['mean']:.2f} min |

**Median difference (matching − non-matching):** {median_diff:+.2f} minutes, \
95% bootstrap CI [{ci_low:+.2f}, {ci_high:+.2f}] over {N_BOOT:,} resamples.

**Mann-Whitney U test:** U = {U:.0f}, two-sided {sig_label}, rank-biserial r = {rb_r:.3f}.

### Interpretation

{direction_text}

The p-value sits at the conventional border. Even if read as marginally significant, the \
timing difference points the wrong direction for cascade (matching engagements are slightly \
slower, not faster) and is substantively trivial in magnitude (~1 minute at the median). The \
cascade reading is therefore not rescued by treating p = {p_mw:.3f} as significant.

The 3.29× match rate from script 01 is real but does not arise from temporal cascade: when two \
panel members frame similarly upon engagement, it is because both were already framing similarly, \
not because the target tweet's framing caused the source tweet's framing. **Co-attention, not \
cascade.**"""
append_finding(__file__, "06 — Engagement-edge findings (§5.3)", "02 — Lag distribution (§5.3.2)", body)
print(f"\ndone: 02_lag_distribution  match_median={m_stats['median']:.2f}min  "
      f"nonmatch_median={nm_stats['median']:.2f}min  p={p_mw:.4f}")
