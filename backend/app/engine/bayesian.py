"""Approach B — Bayesian preference learning with active selection.

We model P(like | x) = sigma(wx) as logistic regression in the PCA-reduced
embedding space, with a Gaussian prior N(0, (1/lambda) I). Pairwise choices are
folded in with the Bradley-Terry likelihood P(a > b) = sigma(w(x_a - x_b)).

Each update refits the MAP w by Newton/IRLS over the full (small) history and
takes the Laplace posterior covariance S = H^{-1} at the mode. Operating in ~64-D
PCA space keeps this well-conditioned and fast (<~10 ms), and the Gaussian prior
regularizes against overfitting the first few clicks.

The posterior is what makes this *active*: we can quantify uncertainty and pick
images that are maximally informative. Exploration/exploitation falls out of
Thompson sampling (sample w ~ posterior, act greedily) and auto-anneals as the
posterior contracts with more data.

Limitation: a single linear w is unimodal — it cannot by itself represent "likes
two opposite aesthetics." The hybrid engine pairs this active selector with
Rocchio's multi-facet model for the final recommendations.
"""
from __future__ import annotations

import numpy as np

from .base import BaseEngine
from . import selection


class BayesianEngine(BaseEngine):
    name = "bayesian"

    def __init__(self, *args, lam: float = 1.0, kappa: float = 0.6,
                 strategy: str = "ucb", explore: float = 0.1, **kw):
        super().__init__(*args, **kw)
        self.lam = lam
        self.kappa = kappa              # LinUCB exploration bonus
        self.strategy = strategy        # "thompson" | "ucb" | "greedy"
        self.explore = explore
        self.R = self.view.red.shape[1]
        self.m = np.zeros(self.R)       # posterior mean
        self.S = np.eye(self.R) / lam   # posterior covariance

    # -- posterior fit ------------------------------------------------------
    def _design(self):
        red = self.view.red
        rows, ys = [], []
        for i in self.liked:
            rows.append(red[i]); ys.append(1.0)
        for i in self.disliked:
            rows.append(red[i]); ys.append(0.0)
        for w, l in self.pairs:
            rows.append(red[w] - red[l]); ys.append(1.0)  # Bradley-Terry
        if not rows:
            return None, None
        return np.asarray(rows), np.asarray(ys)

    def _update(self) -> None:
        X, y = self._design()
        if X is None:
            self.m = np.zeros(self.R)
            self.S = np.eye(self.R) / self.lam
            return
        w = self.m.copy()
        I = np.eye(self.R)
        for _ in range(30):
            p = 1.0 / (1.0 + np.exp(-(X @ w)))
            grad = X.T @ (p - y) + self.lam * w
            Wd = np.clip(p * (1 - p), 1e-6, None)
            H = (X * Wd[:, None]).T @ X + self.lam * I
            try:
                step = np.linalg.solve(H, grad)
            except np.linalg.LinAlgError:
                step = np.linalg.lstsq(H, grad, rcond=None)[0]
            w -= step
            if np.linalg.norm(step) < 1e-6:
                break
        self.m = w
        self.S = np.linalg.inv(H)

    # -- scoring ------------------------------------------------------------
    def score_all(self) -> np.ndarray:
        return self.view.red @ self.m

    def _uncertainty(self, idxs) -> np.ndarray:
        X = self.view.red[idxs]
        return np.einsum("ij,jk,ik->i", X, self.S, X)  # x^T S x

    def select_next(self, mode, k: int) -> list[int]:
        mask = self._candidate_mask()
        cand = np.where(mask)[0]
        if len(cand) == 0:
            cand = np.arange(self.cat.n)

        if self.n_signals == 0:
            seeds = selection.cluster_medoids(self.view, max(k, 2), self.rng)
            return seeds[:2] if mode == "pair" else seeds[:k]

        red_c = self.view.red[cand]
        if self.strategy == "thompson":
            w_s = self.rng.multivariate_normal(self.m, self.S)
            rel = red_c @ w_s
        elif self.strategy == "ucb":
            rel = red_c @ self.m + self.kappa * np.sqrt(np.clip(self._uncertainty(cand), 0, None))
        else:
            rel = red_c @ self.m

        if mode == "pair":
            # Dueling: two independent posterior samples -> an informative duel
            # between two plausible "best" items the model can't yet separate.
            w1 = self.rng.multivariate_normal(self.m, self.S)
            w2 = self.rng.multivariate_normal(self.m, self.S)
            a = int(cand[int(np.argmax(red_c @ w1))])
            b = int(cand[int(np.argmax(red_c @ w2))])
            if a == b:
                b = int(cand[int(np.argmax(self._uncertainty(cand)))])
            return [a, b]

        # Prefilter to the top-relevance candidates, then DPP-diversify among them:
        # keeps a visible batch varied (avoids "9 identical chairs") while bounding
        # cost to O(M^2) with M<<N instead of the full catalog.
        top = np.argsort(rel)[::-1][: max(8 * k, 100)]
        picks = selection.dpp_greedy(rel[top], self.view.full[cand[top]], k, quality_weight=1.2)
        return [int(cand[top[i]]) for i in picks]
