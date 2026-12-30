"""Approach A — Rocchio relevance feedback, extended to be multi-modal.

Classic Rocchio keeps a single taste vector q = alpha*q + beta*mean(liked)
- gamma*mean(disliked) and ranks by cosine similarity. That collapses a designer
with several tastes ("warm mid-century" AND "industrial") into a muddy average
that matches neither.

We fix this by clustering the liked items into up to K *facets* and scoring each
item by its best-matching facet (max over facets), with a global negative push
from disliked items. This keeps Rocchio's O(d) speed and interpretability while
representing conflicting preferences explicitly.

Fast and training-free, but it is a point estimate with no notion of uncertainty,
so on its own it is weak at *choosing* which image to show next (see hybrid.py).
"""
from __future__ import annotations

import numpy as np
from sklearn.cluster import KMeans

from .base import BaseEngine
from . import selection


class RocchioEngine(BaseEngine):
    name = "rocchio"

    def __init__(self, *args, beta: float = 1.0, gamma: float = 0.5,
                 max_facets: int = 3, explore: float = 0.15, **kw):
        super().__init__(*args, **kw)
        self.beta = beta
        self.gamma = gamma
        self.max_facets = max_facets
        self.explore = explore
        self.facets: np.ndarray = np.zeros((0, self.view.full.shape[1]))
        self.facet_weight: np.ndarray = np.zeros(0)
        self.neg: np.ndarray | None = None

    def _update(self) -> None:
        full = self.view.full
        if self.liked:
            L = full[self.liked]
            n_facets = int(min(self.max_facets, max(1, len(set(self.liked)))))
            if len(L) >= 2 and n_facets >= 2:
                km = KMeans(n_clusters=n_facets, n_init=4, random_state=0).fit(L)
                cents = km.cluster_centers_
                counts = np.bincount(km.labels_, minlength=n_facets).astype(float)
            else:
                cents = L.mean(axis=0, keepdims=True)
                counts = np.array([float(len(L))])
            # L2-normalize facet centroids so cosine scoring is clean.
            cents = cents / (np.linalg.norm(cents, axis=1, keepdims=True) + 1e-9)
            self.facets = cents
            self.facet_weight = counts / counts.sum()
        else:
            self.facets = np.zeros((0, full.shape[1]))
            self.facet_weight = np.zeros(0)

        if self.disliked:
            d = full[self.disliked].mean(axis=0)
            self.neg = d / (np.linalg.norm(d) + 1e-9)
        else:
            self.neg = None

    def score_all(self) -> np.ndarray:
        full = self.view.full
        if self.facets.shape[0] == 0:
            score = np.zeros(self.cat.n)
        else:
            # best-matching facet per item (handles conflicting tastes)
            sims = full @ self.facets.T          # (N, F)
            score = self.beta * sims.max(axis=1)
        if self.neg is not None:
            score = score - self.gamma * (full @ self.neg)
        return score

    def select_next(self, mode, k: int) -> list[int]:
        mask = self._candidate_mask()
        cand = np.where(mask)[0]
        if len(cand) == 0:
            cand = np.arange(self.cat.n)

        # Cold start: no signal yet -> pure exploration via cluster medoids.
        if self.n_signals == 0:
            seeds = selection.cluster_medoids(self.view, k if mode != "pair" else 2, self.rng)
            return seeds[:k] if mode != "pair" else seeds[:2]

        scores = self.score_all()[cand]
        vecs = self.view.full[cand]

        if mode == "pair":
            # Show a strong candidate against an exploratory one to learn fast.
            top = cand[int(np.argmax(scores))]
            explore_pick = int(self.rng.choice(cand))
            return [int(top), explore_pick]

        # epsilon-greedy exploration floor so early clicks can't trap the profile
        n_explore = int(round(self.explore * k))
        picks = selection.mmr(scores, vecs, k - n_explore, lam=0.75)
        chosen = [int(cand[i]) for i in picks]
        pool = [int(c) for c in cand if int(c) not in set(chosen)]
        if pool and n_explore > 0:
            chosen += [int(x) for x in self.rng.choice(pool, size=min(n_explore, len(pool)), replace=False)]
        return chosen[:k]
