"""
Text-similarity diffusion experiment.

Computes multilingual sentence-embedding cosine similarity between source and
target tweets of in-network panel-to-panel reply+quote engagement edges
(n = 1,864 in the project corpus), stratified by match status x country
scope, and runs a within-scope permutation null test.

Outputs to ./outputs/:
  - 16_text_similarity_strata.csv     (per-stratum statistics)
  - 16_text_similarity_permtest.csv   (within-scope permutation results)
  - 16_text_similarity_raw.csv        (per-edge raw similarities)
  - 16_text_similarity.png            (two-panel figure)

Configuration via environment variables:
  TWEETS_DB_PATH      path to the SQLite database (default: ./tweets.db)
  LOCAL_MODEL_PATH    path to a pre-downloaded sentence-transformers model
                      (default: download paraphrase-multilingual-MiniLM-L12-v2
                      from HuggingFace on first run)
"""
from __future__ import annotations

import csv
import os
import sys

import numpy as np

from common import db, OUT_DIR, setup_matplotlib, ENGAGEMENT_BOTH_FRAMED_WHERE


N_PERM = 1_000
SEED = 42
MODEL_ID = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def main() -> None:
    rng = np.random.default_rng(SEED)
    plt = setup_matplotlib()

  
    with db() as con:
        rows = con.execute(f"""
            SELECT e.source_tweet_id, e.target_tweet_id,
                   t1.text AS src_text, t2.text AS tgt_text,
                   fc1.primary_frame AS src_frame, fc2.primary_frame AS tgt_frame,
                   a1.panel_country AS src_country, a2.panel_country AS tgt_country
            FROM edges e
            JOIN authors a1 ON e.source_user_id = a1.user_id
            JOIN authors a2 ON e.target_user_id = a2.user_id
            JOIN frame_codes fc1 ON e.source_tweet_id = fc1.tweet_id
            JOIN frame_codes fc2 ON e.target_tweet_id = fc2.tweet_id
            JOIN tweets t1 ON e.source_tweet_id = t1.tweet_id
            JOIN tweets t2 ON e.target_tweet_id = t2.tweet_id
            WHERE {ENGAGEMENT_BOTH_FRAMED_WHERE}
              AND t1.text != '' AND t2.text != ''
        """).fetchall()

    if not rows:
        print("No edges returned. Check TWEETS_DB_PATH and the v3.1 panel flag.",
              file=sys.stderr)
        sys.exit(2)

    src_text = [r[2] for r in rows]
    tgt_text = [r[3] for r in rows]
    src_frame = np.array([r[4] for r in rows])
    tgt_frame = np.array([r[5] for r in rows])
    src_country = np.array([r[6] for r in rows])
    tgt_country = np.array([r[7] for r in rows])
    n = len(rows)
    print(f"Edges: n = {n:,}")

    match = src_frame == tgt_frame
    xc = src_country != tgt_country
    print(f"  matching same-country: {((match) & (~xc)).sum()}")
    print(f"  matching cross-country: {((match) & (xc)).sum()}")
    print(f"  non-matching same-country: {((~match) & (~xc)).sum()}")
    print(f"  non-matching cross-country: {((~match) & (xc)).sum()}")

    from sentence_transformers import SentenceTransformer

    local_path = os.environ.get("LOCAL_MODEL_PATH")
    if local_path and os.path.isdir(local_path):
        print(f"\nLoading model from local path: {local_path}")
        model = SentenceTransformer(local_path)
    else:
        print(f"\nLoading model: {MODEL_ID} (will download on first run)")
        model = SentenceTransformer(MODEL_ID)

    print("Encoding source texts...")
    src_emb = model.encode(src_text, convert_to_numpy=True, show_progress_bar=False,
                           batch_size=32, normalize_embeddings=True)
    print(f"  src_emb shape: {src_emb.shape}")

    print("Encoding target texts...")
    tgt_emb = model.encode(tgt_text, convert_to_numpy=True, show_progress_bar=False,
                           batch_size=32, normalize_embeddings=True)
    print(f"  tgt_emb shape: {tgt_emb.shape}")

    sim = (src_emb * tgt_emb).sum(axis=1)
    print(f"\nCosine similarity stats: min {sim.min():.3f}, max {sim.max():.3f}, "
          f"mean {sim.mean():.3f}, median {np.median(sim):.3f}")


    strata = {
        "match_same":     match  & ~xc,
        "match_cross":    match  &  xc,
        "nomatch_same":  ~match  & ~xc,
        "nomatch_cross": ~match  &  xc,
    }

    def describe(name, mask):
        s = sim[mask]
        return {
            "stratum": name,
            "n": int(mask.sum()),
            "mean": float(s.mean()) if len(s) else float("nan"),
            "median": float(np.median(s)) if len(s) else float("nan"),
            "std": float(s.std(ddof=1)) if len(s) > 1 else float("nan"),
            "p25": float(np.percentile(s, 25)) if len(s) else float("nan"),
            "p75": float(np.percentile(s, 75)) if len(s) else float("nan"),
        }

    stats = [describe(k, v) for k, v in strata.items()]
    print(f"\n{'Stratum':<18} {'n':>5} {'mean':>7} {'median':>7} {'sd':>6}")
    for s in stats:
        print(f"  {s['stratum']:<16} {s['n']:>5d} {s['mean']:>7.4f} "
              f"{s['median']:>7.4f} {s['std']:>6.3f}")

    print(f"\nWithin-scope permutation null ({N_PERM} shuffles)")

    def perm_test(scope_name, scope_src_e, scope_tgt_e, match_mask, n_perm=N_PERM):
        n_scope = len(scope_src_e)
        if n_scope == 0 or match_mask.sum() == 0:
            return None
        observed = (scope_src_e * scope_tgt_e).sum(axis=1)
        obs_match = observed[match_mask].mean()
        obs_nomatch = observed[~match_mask].mean() if (~match_mask).sum() > 0 else float("nan")
        obs_diff = obs_match - (obs_nomatch if not np.isnan(obs_nomatch) else 0)

        null_diffs = np.empty(n_perm)
        idx = np.arange(n_scope)
        for i in range(n_perm):
            perm_idx = rng.permutation(idx)
            sim_p = (scope_src_e * scope_tgt_e[perm_idx]).sum(axis=1)
            m = sim_p[match_mask].mean()
            if (~match_mask).sum() > 0:
                null_diffs[i] = m - sim_p[~match_mask].mean()
            else:
                null_diffs[i] = m

        p_diff = (null_diffs >= obs_diff).mean()
        return {
            "scope": scope_name,
            "observed_match_mean": obs_match,
            "observed_nomatch_mean": obs_nomatch,
            "observed_diff": obs_diff,
            "null_diff_mean": float(null_diffs.mean()),
            "null_diff_sd": float(null_diffs.std()),
            "p_diff": float(p_diff),
        }

    scopes = [("same_country", ~xc), ("cross_country", xc)]
    perm_results = []
    for scope_name, scope_mask in scopes:
        scope_src = src_emb[scope_mask]
        scope_tgt = tgt_emb[scope_mask]
        scope_match = match[scope_mask]
        print(f"\n  scope: {scope_name} (n={int(scope_mask.sum())})")
        res = perm_test(scope_name, scope_src, scope_tgt, scope_match)
        if res is None:
            continue
        perm_results.append(res)
        print(f"    observed mean sim, matching:    {res['observed_match_mean']:.4f}")
        print(f"    observed mean sim, non-matching: {res['observed_nomatch_mean']:.4f}")
        print(f"    observed diff (match - nomatch): {res['observed_diff']:+.4f}")
        print(f"    null diff mean: {res['null_diff_mean']:+.4f} "
              f"(SD {res['null_diff_sd']:.4f})")
        print(f"    p_diff: {res['p_diff']:.4f}")

    print("\nPooled stratum permutation (mean similarity per stratum vs shuffled null):")
    null_means = {k: [] for k in strata}
    idx = np.arange(n)
    for _ in range(N_PERM):
        perm_idx = rng.permutation(idx)
        sim_p = (src_emb * tgt_emb[perm_idx]).sum(axis=1)
        for k, mask in strata.items():
            if mask.sum() > 0:
                null_means[k].append(sim_p[mask].mean())

    pool_stats = []
    for s in stats:
        k = s["stratum"]
        nulls = np.array(null_means[k])
        obs = s["mean"]
        p = float((nulls >= obs).mean())
        z = float((obs - nulls.mean()) / nulls.std()) if nulls.std() > 0 else float("nan")
        pool_stats.append({
            **s, "null_mean": float(nulls.mean()),
            "null_sd": float(nulls.std()), "p": p, "z": z,
        })
        print(f"  {k:<16} obs={obs:.4f}  null={nulls.mean():.4f} (SD {nulls.std():.4f})  "
              f"z={z:+.2f}  p={p:.4f}")

    
    with open(OUT_DIR / "16_text_similarity_strata.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(pool_stats[0].keys()))
        w.writeheader()
        for r in pool_stats:
            w.writerow({k: (f"{v:.6f}" if isinstance(v, float) else v)
                        for k, v in r.items()})

    with open(OUT_DIR / "16_text_similarity_permtest.csv", "w", newline="") as f:
        if perm_results:
            keys = list(perm_results[0].keys())
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            for r in perm_results:
                w.writerow({k: (f"{v:.6f}" if isinstance(v, float) else v)
                            for k, v in r.items()})

    with open(OUT_DIR / "16_text_similarity_raw.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["src_frame", "tgt_frame", "src_country", "tgt_country",
                    "match", "cross_country", "cosine_similarity"])
        for i in range(n):
            w.writerow([src_frame[i], tgt_frame[i],
                        src_country[i], tgt_country[i],
                        int(match[i]), int(xc[i]),
                        f"{sim[i]:.6f}"])

    print(f"\nWrote 3 CSV files to {OUT_DIR}")

    
    fig, (ax_left, ax_right) = plt.subplots(1, 2, figsize=(13, 5.5))

    colors = {"match_same": "#c4382b", "match_cross": "#e87a3a",
              "nomatch_same": "#2864c2", "nomatch_cross": "#8aa3c4"}
    labels_pretty = {
        "match_same":    f"matching same-country (n={int(strata['match_same'].sum())})",
        "match_cross":   f"matching cross-country (n={int(strata['match_cross'].sum())})",
        "nomatch_same":  f"non-matching same-country (n={int(strata['nomatch_same'].sum())})",
        "nomatch_cross": f"non-matching cross-country (n={int(strata['nomatch_cross'].sum())})",
    }
    bins = np.linspace(min(sim.min(), 0), 1.0, 35)
    for k, mask in strata.items():
        if mask.sum() < 3:
            continue
        ax_left.hist(sim[mask], bins=bins, alpha=0.55, color=colors[k],
                     label=labels_pretty[k], density=True)
    ax_left.set_xlabel("Cosine similarity (multilingual MiniLM-L12)")
    ax_left.set_ylabel("Density")
    ax_left.set_title("(a) Source-target text similarity by match status and country scope")
    ax_left.legend(loc="upper left", fontsize=8)
    ax_left.set_xlim(min(sim.min(), 0), 1.0)

    labels = ["match\nsame", "match\ncross", "nomatch\nsame", "nomatch\ncross"]
    order = ["match_same", "match_cross", "nomatch_same", "nomatch_cross"]
    obs_means = [pool_stats[i]["mean"] for i in range(4)]
    null_means_x = [pool_stats[i]["null_mean"] for i in range(4)]
    null_sds = [pool_stats[i]["null_sd"] for i in range(4)]

    xpos = np.arange(4)
    ax_right.bar(xpos - 0.18, obs_means, 0.35, color=[colors[k] for k in order],
                 label="observed", edgecolor="black", linewidth=0.5)
    ax_right.bar(xpos + 0.18, null_means_x, 0.35, color="#bbbbbb",
                 yerr=null_sds, label="null (1,000 perm)", capsize=3,
                 edgecolor="black", linewidth=0.5)
    ax_right.set_xticks(xpos)
    ax_right.set_xticklabels(labels)
    ax_right.set_ylabel("Mean cosine similarity")
    ax_right.set_title("(b) Observed mean vs permutation null per stratum")
    ax_right.legend(loc="upper right", fontsize=9)
    ax_right.set_ylim(0, max(max(obs_means), max(null_means_x)) * 1.15)

    for i, k in enumerate(order):
        z = pool_stats[i]["z"]
        ax_right.text(i, obs_means[i] + 0.02, f"z = {z:+.1f}",
                      ha="center", fontsize=8, fontweight="bold")

    fig.suptitle("Text-similarity diffusion analysis: do matching engagements "
                 "share vocabulary above chance?", fontsize=11, y=1.00)
    fig.tight_layout()
    png_path = OUT_DIR / "16_text_similarity.png"
    fig.savefig(png_path)
    plt.close(fig)
    print(f"\nWrote {png_path}")

   
    print("\n=== HEADLINE ===")
    ms = next(s for s in pool_stats if s["stratum"] == "match_same")
    mc = next(s for s in pool_stats if s["stratum"] == "match_cross")
    ns = next(s for s in pool_stats if s["stratum"] == "nomatch_same")
    nc = next(s for s in pool_stats if s["stratum"] == "nomatch_cross")
    print(f"  Matching same-country mean sim:   {ms['mean']:.4f}  "
          f"(z = {ms['z']:+.2f}, p = {ms['p']:.4f})")
    print(f"  Matching cross-country mean sim:  {mc['mean']:.4f}  "
          f"(z = {mc['z']:+.2f}, p = {mc['p']:.4f})")
    print(f"  Non-matching same-country mean:   {ns['mean']:.4f}  "
          f"(z = {ns['z']:+.2f}, p = {ns['p']:.4f})")
    print(f"  Non-matching cross-country mean:  {nc['mean']:.4f}  "
          f"(z = {nc['z']:+.2f}, p = {nc['p']:.4f})")
    print(f"\n  Match vs non-match diff (same-country):  {ms['mean'] - ns['mean']:+.4f}")
    print(f"  Match vs non-match diff (cross-country): {mc['mean'] - nc['mean']:+.4f}")


if __name__ == "__main__":
    main()
