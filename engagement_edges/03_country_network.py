"""
03_country_network.py
=====================
Country-pair network aggregation for §5.3.3 of the thesis.

Method (§4.5): aggregate the 1,864 engagement edges by ordered (source_country,
target_country) pair. Self-loops capture within-country engagement;
cross-country lanes capture inter-country engagement. Each lane is labelled
by the most common primary frame transmitted on it.

The thesis (§5.3.3) reports:
  - Within-country engagement dominates: 1,774 edges (95.2%)
  - Cross-country edges: 90
  - Top self-loops: ES 448, HU 388, IT 332, DE 256
  - Three countries with ZERO cross-country edges: Sweden, Greece, Slovakia
  - Hungary is a cross-country attractor: 28 incoming, 6 outgoing
  - Austria is the mirror: 23 outgoing, 0 incoming
  - Cross-country lanes are dominated by F15 (5/10), F07 (3/10), F05 (1/10)

Outputs: 03_country_network.csv, 03_country_network.png, finding appended.
"""
from __future__ import annotations
import csv
import math
from collections import Counter, defaultdict
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib import (phase_output_dir, db, FRAME_LABELS, EDGE_FRAME_QUERY,
                 append_finding, setup_matplotlib)
OUT_DIR = phase_output_dir(__file__)

plt = setup_matplotlib()



with db() as con:
    rows = con.execute(EDGE_FRAME_QUERY).fetchall()




lane_edges = defaultdict(int)
lane_frame_counts = defaultdict(Counter)
country_in_xc = Counter()    # cross-country incoming
country_out_xc = Counter()   # cross-country outgoing
country_self = Counter()     # self-loops

for r in rows:
    sc, tc = r[2], r[4]
    src_frame = r[8]
    if not sc or not tc:
        continue
    lane_edges[(sc, tc)] += 1
    lane_frame_counts[(sc, tc)][src_frame] += 1
    if sc == tc:
        country_self[sc] += 1
    else:
        country_out_xc[sc] += 1
        country_in_xc[tc] += 1

countries = sorted(set(country_self) | set(country_in_xc) | set(country_out_xc))

n_total = sum(lane_edges.values())
n_self = sum(v for (s, t), v in lane_edges.items() if s == t)
n_cross = n_total - n_self

print(f"Total edges: {n_total}")
print(f"Within-country (self-loops): {n_self} ({100*n_self/n_total:.1f}%)")
print(f"Cross-country: {n_cross}")


 
 
xc_lanes = sorted(
    [((s, t), n) for (s, t), n in lane_edges.items() if s != t],
    key=lambda kv: -kv[1],
)
top_xc_lanes = xc_lanes[:10]


 


with open(OUT_DIR / "03_country_network.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["source_country", "target_country", "lane_type", "n_edges",
                "dominant_frame", "dominant_frame_n"])
    for (s, t), n in sorted(lane_edges.items(), key=lambda kv: -kv[1]):
        dom = lane_frame_counts[(s, t)].most_common(1)[0]
        lane_type = "self" if s == t else "cross"
        w.writerow([s, t, lane_type, n, dom[0], dom[1]])

with open(OUT_DIR / "03_country_network_per_country.csv", "w", newline="",
          encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["country", "self_loops", "cross_country_out",
                "cross_country_in", "asymmetry"])
    for c in countries:
        n_self_c = country_self.get(c, 0)
        n_out = country_out_xc.get(c, 0)
        n_in = country_in_xc.get(c, 0)
        asym = "attractor" if (n_in - n_out) >= 5 else \
               ("mirror" if (n_out - n_in) >= 5 else "balanced")
        if n_in == 0 and n_out == 0:
            asym = "isolated"
        w.writerow([c, n_self_c, n_out, n_in, asym])



fig, axes = plt.subplots(1, 2, figsize=(13, 7))

# (a) Self-loops per country (volume of within-country engagement)
self_sorted = sorted(country_self.items(), key=lambda kv: -kv[1])
self_labels = [c for c, _ in self_sorted]
self_vals = [n for _, n in self_sorted]
ypos = list(range(len(self_labels)))[::-1]
axes[0].barh(ypos, self_vals, color="#3a5e8c")
axes[0].set_yticks(ypos)
axes[0].set_yticklabels(self_labels)
axes[0].set_xlabel("Number of within-country engagement edges (self-loops)")
axes[0].set_title("(a) Within-country engagement volume", fontsize=10)
for y, v in zip(ypos, self_vals):
    axes[0].text(v + max(self_vals) * 0.01, y, f"{v}",
                 va="center", fontsize=8)
axes[0].set_xlim(0, max(self_vals) * 1.13)

all_countries_xc = sorted(
    set(country_in_xc) | set(country_out_xc),
    key=lambda c: -(country_in_xc.get(c, 0) + country_out_xc.get(c, 0)),
)
ins = [country_in_xc.get(c, 0) for c in all_countries_xc]
outs = [country_out_xc.get(c, 0) for c in all_countries_xc]
ypos2 = list(range(len(all_countries_xc)))[::-1]

axes[1].barh([y + 0.2 for y in ypos2], ins, height=0.4,
             color="#3a8c5e", label="Incoming (cross-country)")
axes[1].barh([y - 0.2 for y in ypos2], outs, height=0.4,
             color="#c44d4d", label="Outgoing (cross-country)")
axes[1].set_yticks(ypos2)
axes[1].set_yticklabels(all_countries_xc)
axes[1].set_xlabel("Cross-country engagement edges")
axes[1].set_title("(b) Cross-country in/out asymmetry\n"
                  "HU is an attractor (in ≫ out); AT is a mirror (out ≫ in)",
                  fontsize=10)
axes[1].legend(loc="lower right", framealpha=0.9, fontsize=8)

fig.suptitle("Country-pair engagement network — §5.3.3",
             fontsize=12, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.96))
fig.savefig(OUT_DIR / "03_country_network.png")
plt.close(fig)


#
top_self = ", ".join(f"{c} ({n})" for c, n in self_sorted[:5])

isolated = [c for c in countries
            if country_in_xc.get(c, 0) == 0 and country_out_xc.get(c, 0) == 0]

attractors = sorted(
    [(c, country_in_xc.get(c, 0), country_out_xc.get(c, 0)) for c in countries
     if country_in_xc.get(c, 0) - country_out_xc.get(c, 0) >= 5],
    key=lambda x: -(x[1] - x[2]),
)
mirrors = sorted(
    [(c, country_in_xc.get(c, 0), country_out_xc.get(c, 0)) for c in countries
     if country_out_xc.get(c, 0) - country_in_xc.get(c, 0) >= 5],
    key=lambda x: -(x[2] - x[1]),
)

top_lane_frames = Counter()
for (s, t), n in top_xc_lanes:
    dom = lane_frame_counts[(s, t)].most_common(1)[0]
    top_lane_frames[dom[0]] += 1

lane_md = []
for (s, t), n in top_xc_lanes:
    dom = lane_frame_counts[(s, t)].most_common(1)[0]
    lane_md.append(f"  - {s} → {t}: {n} edges; dominant frame "
                   f"{FRAME_LABELS.get(dom[0], dom[0])} ({dom[1]}/{n})")

body = f"""**Sample:** {n_total:,} in-network panel-to-panel quote+reply engagement edges with \
both ends substantively coded.

### §5.3.3 — country-level engagement geography

**Within-country dominates.** {n_self:,} of {n_total:,} edges ({100*n_self/n_total:.1f}%) are \
within-country engagement (source and target in the same country). Cross-country edges: \
{n_cross}.

**Top self-loops:** {top_self}.

**Isolated countries (zero cross-country engagement in either direction):** \
{', '.join(isolated) if isolated else "(none)"}.

**Asymmetric profiles.**

  - Attractors (more incoming than outgoing): \
{', '.join(f"{c} (in={i}, out={o})" for c, i, o in attractors) if attractors else "(none)"}.
  - Mirrors (more outgoing than incoming): \
{', '.join(f"{c} (out={o}, in={i})" for c, i, o in mirrors) if mirrors else "(none)"}.

The Austrian asymmetry is one Austrian actor (Vilimsky, FPÖ) tagging German-speaking and \
Hungarian counterparts without reciprocation; per §5.3.3 it is best read as an actor-level \
pattern rather than a country-level sociological observation.

**Top 10 cross-country lanes (ordered by edge count, dominant frame in parentheses):**

{chr(10).join(lane_md)}

**Cross-country lane frame distribution (top 10 lanes):** \
{', '.join(f"{FRAME_LABELS.get(f, f).split(' ', 1)[1] if ' ' in FRAME_LABELS.get(f, f) else f} ({n} lanes)" for f, n in top_lane_frames.most_common())}. \
The country-pair network is principally an instrument of mutual recognition (F15 — Trump-aligned \
solidarity, F07 — shared anti-elite), not of substantive framing transmission."""
append_finding(__file__, "06 — Engagement-edge findings (§5.3)", "03 — Country-pair network (§5.3.3)", body)
print("\ndone: 03_country_network")
