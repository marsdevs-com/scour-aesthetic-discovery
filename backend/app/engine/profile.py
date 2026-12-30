"""Turn engine state into a useful, inspectable taste profile + recommendations.

Two outputs the product needs:
  * profile(): human-readable facets with zero-shot CLIP text labels (no rigid
    style taxonomy), dominant materials/colors, exemplar images, and UMAP coords
    for the 2-D "taste map". This is what the designer inspects and edits, and it
    maps straight onto Scour's existing style/material search filters.
  * recommend(): diversity-reranked catalog picks from the engine's utility.

Facets and labels are always computed in CLIP space (even when the engine's
working space is DINOv2) because the zero-shot text anchors live in CLIP space.
"""
from __future__ import annotations

import collections

import numpy as np
from sklearn.cluster import KMeans

from .base import BaseEngine
from . import selection


def _unit(v: np.ndarray) -> np.ndarray:
    return v / (np.linalg.norm(v) + 1e-9)


def _top_counts(values, k=3):
    c = collections.Counter(v for v in values if v)
    return [{"name": name, "count": n} for name, n in c.most_common(k)]


def _label_vector(clip_vec: np.ndarray, cat, k=4, weights=None):
    """Zero-shot: cosine between a CLIP centroid and the aesthetic vocabulary."""
    sims = cat.text_anchors @ _unit(clip_vec)
    order = np.argsort(sims)[::-1][:k]
    return [{"label": cat.text_labels[i], "score": round(float(sims[i]), 3)} for i in order]


def build_profile(engine: BaseEngine, max_facets: int = 3) -> dict:
    cat = engine.cat
    clip = cat.spaces["clip"].full
    umap = cat.spaces["clip"].umap
    liked = list(dict.fromkeys(engine.liked))   # dedupe, keep order

    facets = []
    if liked:
        L = clip[liked]
        n_f = int(min(max_facets, max(1, len(liked))))
        if len(L) >= 2 and n_f >= 2:
            km = KMeans(n_clusters=n_f, n_init=4, random_state=0).fit(L)
            labels, cents = km.labels_, km.cluster_centers_
        else:
            labels, cents = np.zeros(len(L), dtype=int), L.mean(0, keepdims=True)
        counts = np.bincount(labels, minlength=cents.shape[0])
        for f in range(cents.shape[0]):
            members = [liked[i] for i in range(len(liked)) if labels[i] == f]
            if not members:
                continue
            c = _unit(cents[f])
            # exemplars: liked items closest to this facet centroid
            d = clip[members] @ c
            exemplars = [int(members[i]) for i in np.argsort(d)[::-1][:4]]
            facets.append({
                "id": f,
                "weight": round(float(counts[f] / counts.sum()), 3),
                "labels": _label_vector(cents[f], cat),
                "materials": _top_counts([cat.meta[i].get("material") for i in members]),
                "colors": _top_counts([cat.meta[i].get("color") for i in members]),
                "types": _top_counts([cat.meta[i].get("type") for i in members]),
                "umap": [round(float(umap[members].mean(0)[0]), 3),
                         round(float(umap[members].mean(0)[1]), 3)],
                "exemplars": cat.items(exemplars),
            })
        facets.sort(key=lambda x: -x["weight"])

    overall_labels = _label_vector(clip[liked].mean(0), cat, k=6) if liked else []

    return {
        "n_signals": engine.n_signals,
        "n_liked": len(engine.liked),
        "n_disliked": len(engine.disliked),
        "stage": engine.stage() if hasattr(engine, "stage") else engine.name,
        "engine": engine.name,
        "summary_labels": overall_labels,
        "materials": _top_counts([cat.meta[i].get("material") for i in liked], k=5),
        "colors": _top_counts([cat.meta[i].get("color") for i in liked], k=5),
        "types": _top_counts([cat.meta[i].get("type") for i in liked], k=5),
        "facets": facets,
        "map": _taste_map(engine),
    }


def _taste_map(engine: BaseEngine, n_bg: int = 400) -> dict:
    """Lightweight 2-D map payload: a background sample plus liked/disliked points."""
    cat = engine.cat
    umap = cat.spaces["clip"].umap
    rng = engine.rng
    bg_idx = rng.choice(cat.n, size=min(n_bg, cat.n), replace=False)
    liked = list(dict.fromkeys(engine.liked))
    disliked = list(dict.fromkeys(engine.disliked))
    pt = lambda i: [round(float(umap[i, 0]), 3), round(float(umap[i, 1]), 3)]
    return {
        "background": [pt(i) for i in bg_idx],
        "liked": [{"id": int(cat.meta[i]["id"]), "xy": pt(i)} for i in liked],
        "disliked": [{"id": int(cat.meta[i]["id"]), "xy": pt(i)} for i in disliked],
    }


def _clip_facets(engine: BaseEngine, max_facets: int = 3):
    """Facet centroids + weights in CLIP space from liked items (engine-agnostic)."""
    clip = engine.cat.spaces["clip"].full
    liked = list(dict.fromkeys(engine.liked))
    if len(liked) < 2:
        return None
    L = clip[liked]
    n_f = int(min(max_facets, len(liked)))
    if n_f < 2:
        return None
    km = KMeans(n_clusters=n_f, n_init=4, random_state=0).fit(L)
    cents = km.cluster_centers_
    cents = cents / (np.linalg.norm(cents, axis=1, keepdims=True) + 1e-9)
    weights = np.bincount(km.labels_, minlength=n_f).astype(float)
    return cents, weights / weights.sum()


def recommend(engine: BaseEngine, k: int = 12) -> list[dict]:
    """Top-k recommendations from the engine's utility.

    When the designer has multiple aesthetic facets, we allocate rec slots across
    facets (>=1 each, otherwise by weight) and rank within each facet by the
    engine's utility, then DPP-diversify. This guarantees conflicting tastes are
    *both* represented instead of the stronger one crowding out the other.
    """
    cat = engine.cat
    clip = cat.spaces["clip"].full
    scores = engine.score_all()
    disliked = set(engine.disliked)
    facets = _clip_facets(engine)

    def finish(idxs):
        out = []
        for idx in idxs:
            it = cat.item(int(idx)); it["score"] = round(float(scores[idx]), 4); out.append(it)
        return out

    if facets is None:
        order = [i for i in np.argsort(scores)[::-1] if i not in disliked][: max(k * 6, 60)]
        picks = selection.dpp_greedy(scores[order], clip[order], k, quality_weight=1.5)
        return finish([order[i] for i in picks])

    cents, weights = facets
    assign = np.argmax(clip @ cents.T, axis=1)      # nearest facet per catalog item
    # slot allocation: >=1 per facet, remainder by weight
    base = np.ones(len(cents), dtype=int)
    rem = k - base.sum()
    extra = np.floor(weights * rem).astype(int)
    alloc = base + extra
    while alloc.sum() < k:
        alloc[int(np.argmax(weights))] += 1

    chosen: list[int] = []
    for f in range(len(cents)):
        pool = [i for i in np.argsort(scores)[::-1]
                if assign[i] == f and i not in disliked][: 40]
        if not pool:
            continue
        picks = selection.dpp_greedy(scores[pool], clip[pool], int(alloc[f]), quality_weight=1.5)
        chosen += [int(pool[i]) for i in picks]
    # top up if a facet was short
    if len(chosen) < k:
        taken = set(chosen)
        for i in np.argsort(scores)[::-1]:
            if i not in taken and i not in disliked:
                chosen.append(int(i))
                if len(chosen) >= k:
                    break
    chosen.sort(key=lambda i: -scores[i])
    return finish(chosen[:k])
