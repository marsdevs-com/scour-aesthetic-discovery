"""Hybrid engine (shipped default) — the staged experience the brief gestures at.

Rationale for combining rather than picking one:
  * Rocchio converges fast and models multiple tastes (facets), but is a point
    estimate -> poor at *choosing* the next image.
  * Bayesian logistic has calibrated uncertainty -> excellent active selection,
    but a single linear w is unimodal -> poor at representing conflicting tastes.

So we let each do what it is best at, across three stages keyed on how much
signal we have:

  Stage 1  EXPLORE  (cold start): cluster-medoid + DPP-diverse seeds to map the
           aesthetic space quickly. No profile assumed.
  Stage 2  REFINE  (active): Bayesian Thompson/UCB selection — and pairwise duels
           — to sharpen the taste boundary with the fewest interactions.
  Stage 3  EXPLOIT (results): rank by a blend of the Bayesian mean and Rocchio's
           best-facet score, then DPP-diversify so every facet is represented and
           output never gets repetitive.
"""
from __future__ import annotations

import numpy as np

from .base import BaseEngine
from .rocchio import RocchioEngine
from .bayesian import BayesianEngine
from . import selection


def _norm(x: np.ndarray) -> np.ndarray:
    lo, hi = np.min(x), np.max(x)
    return (x - lo) / (hi - lo + 1e-9)


class HybridEngine(BaseEngine):
    name = "hybrid"

    def __init__(self, *args, explore_until: int = 8, refine_until: int = 26,
                 blend: float = 0.5, **kw):
        super().__init__(*args, **kw)
        self.explore_until = explore_until
        self.refine_until = refine_until
        self.blend = blend  # weight on Bayesian vs Rocchio in the final score
        self.rocchio = RocchioEngine(self.cat, self.view.name, seed=int(self.rng.integers(1 << 30)))
        # UCB (mean + uncertainty) for the visible refine batches: keeps the
        # designer's actual preferences on top while still probing uncertain
        # regions — more legible than a wild Thompson draw on a diffuse posterior.
        self.bayes = BayesianEngine(self.cat, self.view.name, strategy="ucb", kappa=0.6,
                                    seed=int(self.rng.integers(1 << 30)))

    def ingest(self, events):
        super().ingest(events)
        self.rocchio.ingest(events)
        self.bayes.ingest(events)

    def mark_shown(self, idxs):
        super().mark_shown(idxs)
        self.rocchio.mark_shown(idxs)
        self.bayes.mark_shown(idxs)

    def stage(self) -> str:
        if self.n_signals < self.explore_until:
            return "explore"
        if self.n_signals < self.refine_until:
            return "refine"
        return "exploit"

    def score_all(self) -> np.ndarray:
        r = _norm(self.rocchio.score_all())
        b = _norm(self.bayes.score_all())
        return self.blend * b + (1 - self.blend) * r

    def select_next(self, mode, k: int) -> list[int]:
        st = self.stage()
        mask = self._candidate_mask()
        cand = np.where(mask)[0]
        if len(cand) == 0:
            cand = np.arange(self.cat.n)

        if st == "explore":
            seeds = selection.cluster_medoids(self.view, max(2 * k, 12), self.rng)
            seeds = [s for s in seeds if s not in self.shown] or seeds
            if mode == "pair":
                return seeds[:2]
            # DPP-diversify the seed pool down to k
            seeds = seeds[: max(k * 3, k)]
            rel = np.zeros(len(seeds))
            picks = selection.dpp_greedy(rel, self.view.full[seeds], k)
            return [int(seeds[i]) for i in picks]

        if st == "refine":
            return self.bayes.select_next(mode, k)

        # exploit
        scores = self.score_all()[cand]
        if mode == "pair":
            top = int(cand[int(np.argmax(scores))])
            second = int(cand[int(np.argsort(scores)[-2])]) if len(cand) > 1 else top
            return [top, second]
        top = np.argsort(scores)[::-1][: max(8 * k, 100)]
        picks = selection.dpp_greedy(scores[top], self.view.full[cand[top]], k, quality_weight=1.5)
        return [int(cand[top[i]]) for i in picks]
