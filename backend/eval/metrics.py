"""Evaluation metrics for preference discovery."""
from __future__ import annotations

import numpy as np


def precision_at_k(rec_idxs: list[int], relevant: set[int], k: int) -> float:
    if not rec_idxs:
        return 0.0
    top = rec_idxs[:k]
    return sum(1 for i in top if i in relevant) / len(top)


def ndcg_at_k(rec_idxs: list[int], relevant: set[int], k: int) -> float:
    dcg = 0.0
    for r, i in enumerate(rec_idxs[:k]):
        if i in relevant:
            dcg += 1.0 / np.log2(r + 2)
    ideal = sum(1.0 / np.log2(r + 2) for r in range(min(k, len(relevant))))
    return dcg / ideal if ideal > 0 else 0.0


def utility_percentile(rec_idxs: list[int], utility: np.ndarray) -> float:
    """Mean percentile rank (0..1) of recommended items under the hidden utility.
    1.0 = recommending the globally most-preferred items."""
    if not rec_idxs:
        return 0.0
    order = np.argsort(np.argsort(utility))  # rank of each item
    n = len(utility)
    return float(np.mean([order[i] / (n - 1) for i in rec_idxs]))


def intra_list_diversity(rec_idxs: list[int], full: np.ndarray) -> float:
    """Mean pairwise cosine distance within the recommendation list (higher=more diverse)."""
    if len(rec_idxs) < 2:
        return 0.0
    V = full[rec_idxs]
    S = V @ V.T
    iu = np.triu_indices(len(rec_idxs), k=1)
    return float(1.0 - S[iu].mean())


def facet_coverage(rec_idxs: list[int], directions: list[np.ndarray], full: np.ndarray) -> float:
    """For multi-facet users: fraction of facets that have >=1 strongly-matching rec.
    Measures whether conflicting tastes are both represented (anti-collapse)."""
    if not rec_idxs:
        return 0.0
    V = full[rec_idxs]
    covered = 0
    for d in directions:
        d = d / (np.linalg.norm(d) + 1e-9)
        sims = V @ d
        thr = np.quantile(full @ d, 0.85)
        if np.any(sims >= thr):
            covered += 1
    return covered / len(directions)
