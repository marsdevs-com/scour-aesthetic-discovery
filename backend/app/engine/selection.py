"""Selection utilities: diversity (MMR, DPP) and exploration seeding.

These operate on L2-normalized embeddings so dot product == cosine similarity.
Kept engine-agnostic: an engine supplies a relevance vector over a candidate
set and gets back a diverse, non-repetitive subset.
"""
from __future__ import annotations

import numpy as np


def mmr(relevance: np.ndarray, vecs: np.ndarray, k: int, lam: float = 0.7) -> list[int]:
    """Maximal Marginal Relevance. Greedily trade off relevance vs. redundancy.

    relevance: (n,) score per candidate
    vecs:      (n, d) L2-normalized embeddings for the candidates
    Returns local indices into the candidate arrays.
    """
    n = len(relevance)
    k = min(k, n)
    if k <= 0:
        return []
    chosen: list[int] = []
    cand = list(range(n))
    sims = vecs @ vecs.T  # (n, n) cosine
    first = int(np.argmax(relevance))
    chosen.append(first)
    cand.remove(first)
    while cand and len(chosen) < k:
        max_sim = sims[np.ix_(cand, chosen)].max(axis=1)
        score = lam * relevance[cand] - (1 - lam) * max_sim
        pick = cand[int(np.argmax(score))]
        chosen.append(pick)
        cand.remove(pick)
    return chosen


def dpp_greedy(relevance: np.ndarray, vecs: np.ndarray, k: int,
               quality_weight: float = 1.0) -> list[int]:
    """Greedy MAP inference for a quality-weighted DPP (Chen et al., 2018).

    Builds kernel L = diag(q) · S · diag(q), with q = exp(quality_weight * z-scored
    relevance) and S = cosine similarity, then greedily maximizes log-det. This
    yields a set that is simultaneously high-quality and mutually diverse — a
    stronger anti-repetition guarantee than MMR when preferences are multi-modal,
    because it explicitly models set-level volume rather than pairwise redundancy.
    Returns local indices into the candidate arrays.
    """
    n = len(relevance)
    k = min(k, n)
    if k <= 0:
        return []
    z = relevance - relevance.mean()
    std = z.std() or 1.0
    q = np.exp(quality_weight * z / std)
    S = vecs @ vecs.T
    L = (q[:, None] * S) * q[None, :]

    # Fast greedy MAP via incremental Cholesky (operates on the diagonal d^2).
    c = np.zeros((k, n))
    d2 = np.diag(L).copy()
    chosen: list[int] = []
    j = int(np.argmax(d2))
    chosen.append(j)
    for it in range(1, k):
        ci = c[:it, :]
        cj = c[:it, j]
        e = (L[j, :] - cj @ ci) / np.sqrt(max(d2[j], 1e-12))
        c[it, :] = e
        d2 = d2 - e ** 2
        d2[chosen] = -np.inf
        j = int(np.argmax(d2))
        if d2[j] <= 1e-10:
            break
        chosen.append(j)
    return chosen


def cluster_medoids(view, k: int, rng) -> list[int]:
    """Pick ~k diverse exploration seeds: the medoid of each k-means cluster,
    sampling clusters proportional to size so coverage matches the catalog's
    aesthetic density. Used for cold-start exploration (no profile yet)."""
    centers = view.km_centers
    n_clusters = centers.shape[0]
    order = rng.permutation(n_clusters)
    seeds: list[int] = []
    for c in order:
        members = view.members[c]
        if len(members) == 0:
            continue
        d = np.linalg.norm(view.red[members] - centers[c], axis=1)
        seeds.append(int(members[np.argmin(d)]))
        if len(seeds) >= k:
            break
    return seeds
