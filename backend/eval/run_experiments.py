"""Offline experiments: does the system learn a designer's aesthetic, how fast,
and which design choices matter? Writes backend/eval/report.md.

Experiments
  E1  Engine comparison (CLIP, swipe): random-selection baseline vs Rocchio vs
      Bayesian(UCB) vs Hybrid — precision@12, interactions-to-converge, latency.
  E2  Embedding comparison: Hybrid on CLIP vs DINOv2.
  E3  Conflicting tastes: multi-facet user — facet coverage per engine.

Run:  python -m backend.eval.run_experiments
"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from ..app.store import Catalog
from ..app.engine.rocchio import RocchioEngine
from ..app.engine.bayesian import BayesianEngine
from ..app.engine.hybrid import HybridEngine
from ..app.engine import profile as P
from . import simulate as S
from . import metrics as M

K = 12               # recommendation list size
BATCH = 6            # swipe batch
MAX_TURNS = 9        # -> up to 54 signals
TRIALS = 10


class RandomSelectRocchio(RocchioEngine):
    """Baseline: Rocchio taste model, but shows RANDOM images (no active learning).
    Isolates the value of intelligent image selection."""
    name = "random→rocchio"

    def select_next(self, mode, k):
        cand = np.where(self._candidate_mask())[0]
        if len(cand) == 0:
            cand = np.arange(self.cat.n)
        return [int(x) for x in self.rng.choice(cand, size=min(k, len(cand)), replace=False)]


ENGINES = {
    "random→rocchio": RandomSelectRocchio,
    "rocchio": RocchioEngine,
    "bayesian": BayesianEngine,
    "hybrid": HybridEngine,
}


def run_session(EngCls, catalog, space, user: S.SimulatedUser, mode="swipe", seed=0):
    eng = EngCls(catalog, space, seed=seed)
    curve, latencies = [], []
    batch = eng.select_next(mode, BATCH if mode != "pair" else 2)
    eng.mark_shown(batch)
    for _ in range(MAX_TURNS):
        events = user.react(batch, mode)
        t0 = time.perf_counter()
        eng.ingest(events)
        recs = [it["id"] for it in P.recommend(eng, K)]  # ids == idx (catalog ids are 0..n-1)
        batch = eng.select_next(mode, BATCH if mode != "pair" else 2)
        latencies.append((time.perf_counter() - t0) * 1000)
        eng.mark_shown(batch)
        curve.append(M.precision_at_k(recs, user.relevant, K))
    final_recs = [it["id"] for it in P.recommend(eng, K)]
    return {
        "curve": curve,
        "p_at_k": M.precision_at_k(final_recs, user.relevant, K),
        "ndcg": M.ndcg_at_k(final_recs, user.relevant, K),
        "util_pct": M.utility_percentile(final_recs, user.utility),
        "diversity": M.intra_list_diversity(final_recs, catalog.spaces[space].full),
        "facet_cov": M.facet_coverage(final_recs, user.dirs, catalog.spaces[space].full),
        "latency_ms": float(np.mean(latencies)),
        "recs": final_recs,
        "engine": eng,
    }


def aggregate(catalog, space, user_names, engines, seed0=0):
    """Return {engine: {metric: mean}} averaged over users x trials."""
    users_spec = S.make_users(catalog, space)
    out = {e: {"curve": [], "p_at_k": [], "ndcg": [], "util_pct": [],
               "diversity": [], "facet_cov": [], "latency_ms": [], "conv": []} for e in engines}
    for uname in user_names:
        full, dirs = users_spec[uname]
        for t in range(TRIALS):
            user = S.SimulatedUser(full, dirs, seed=seed0 + t)
            for ename in engines:
                r = run_session(ENGINES[ename], catalog, space, user, seed=seed0 + t)
                o = out[ename]
                o["curve"].append(r["curve"])
                for m in ["p_at_k", "ndcg", "util_pct", "diversity", "facet_cov", "latency_ms"]:
                    o[m].append(r[m])
                # interactions-to-converge: first signal count where p@k >= 0.5
                conv = next((i + 1 for i, v in enumerate(r["curve"]) if v >= 0.5), None)
                o["conv"].append(conv * BATCH if conv else np.nan)
    agg = {}
    for e, o in out.items():
        agg[e] = {
            "p_at_k": np.mean(o["p_at_k"]),
            "ndcg": np.mean(o["ndcg"]),
            "util_pct": np.mean(o["util_pct"]),
            "diversity": np.mean(o["diversity"]),
            "facet_cov": np.mean(o["facet_cov"]),
            "latency_ms": np.mean(o["latency_ms"]),
            "conv": np.nanmean(o["conv"]),
            "curve": np.nanmean(np.array(o["curve"]), axis=0),
        }
    return agg


def md_table(headers, rows):
    out = "| " + " | ".join(headers) + " |\n"
    out += "| " + " | ".join("---" for _ in headers) + " |\n"
    for r in rows:
        out += "| " + " | ".join(str(c) for c in r) + " |\n"
    return out


def main():
    cat = Catalog()
    spaces = list(cat.spaces.keys())
    single = ["leather", "wood_warm", "dark_sofa"]
    lines = ["# Evaluation report\n",
             f"Catalog: **{cat.n}** items · embeddings: **{', '.join(spaces)}** · "
             f"recommendation list K={K} · swipe batch={BATCH} · {TRIALS} trials/user · "
             f"up to {MAX_TURNS*BATCH} signals.\n",
             "Simulated designers have a hidden aesthetic; the engine sees only noisy "
             "like/dislike reactions. We measure how well its recommendations recover the "
             "user's true favorites (precision@12), the hidden-utility percentile of recs, "
             "interactions to reach precision@12≥0.5, recommendation diversity, and per-turn latency.\n"]

    # E1 — engine comparison on CLIP, single-facet users
    print("E1: engine comparison (CLIP)...")
    e1 = aggregate(cat, "clip", single, list(ENGINES.keys()))
    rows = []
    for e in ENGINES:
        a = e1[e]
        conv = f"{a['conv']:.0f}" if not np.isnan(a["conv"]) else "—"
        rows.append([e, f"{a['p_at_k']:.2f}", f"{a['ndcg']:.2f}", f"{a['util_pct']:.2f}",
                     conv, f"{a['diversity']:.2f}", f"{a['latency_ms']:.1f}"])
    lines += ["\n## E1 — Engine comparison (CLIP, single-facet designers)\n",
              md_table(["engine", "P@12", "NDCG@12", "util %ile", "signals→P50",
                        "diversity", "latency ms"], rows),
              "\n_Precision@12 vs. number of signals (convergence curve):_\n"]
    for e in ENGINES:
        curve = e1[e]["curve"]
        pts = " ".join(f"{v:.2f}" for v in curve)
        lines.append(f"- **{e}**: {pts}")

    # E2 — embedding comparison (Hybrid)
    print("E2: embedding comparison...")
    rows2 = []
    for sp in spaces:
        a = aggregate(cat, sp, single, ["hybrid"])["hybrid"]
        rows2.append([sp, f"{a['p_at_k']:.2f}", f"{a['ndcg']:.2f}", f"{a['util_pct']:.2f}",
                      f"{a['diversity']:.2f}"])
    lines += ["\n\n## E2 — Embedding space (Hybrid engine)\n",
              md_table(["embedding", "P@12", "NDCG@12", "util %ile", "diversity"], rows2)]

    # E3 — conflicting tastes
    print("E3: conflicting tastes...")
    e3 = aggregate(cat, "clip", ["leather+rattan"], list(ENGINES.keys()))
    rows3 = [[e, f"{e3[e]['p_at_k']:.2f}", f"{e3[e]['facet_cov']:.2f}",
              f"{e3[e]['diversity']:.2f}"] for e in ENGINES]
    lines += ["\n\n## E3 — Conflicting tastes (two-facet designer: leather ∪ rattan)\n",
              md_table(["engine", "P@12", "facet coverage", "diversity"], rows3),
              "\n_Facet coverage = fraction of the two tastes with ≥1 strong match in the "
              "recommendations. 1.0 means both conflicting aesthetics are represented._\n"]

    report = Path(__file__).resolve().parent / "report.md"
    report.write_text("\n".join(lines))
    print(f"\nwrote {report}\n")
    print("\n".join(lines[:2]))
    print("E1 summary:")
    for e in ENGINES:
        a = e1[e]
        print(f"  {e:16s} P@12={a['p_at_k']:.2f} util%={a['util_pct']:.2f} "
              f"signals→P50={a['conv'] if not np.isnan(a['conv']) else float('nan'):.0f} "
              f"lat={a['latency_ms']:.1f}ms")


if __name__ == "__main__":
    main()
