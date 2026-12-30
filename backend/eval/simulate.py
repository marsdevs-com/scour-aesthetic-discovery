"""Simulated designers with a hidden aesthetic, for measuring whether the system
actually learns taste (and how fast).

A simulated user has a hidden utility over the catalog. We never show the engine
this utility — only noisy like/dislike/choice reactions — and then measure how
well the engine's recommendations recover the user's true favorites.

Targets are built from the catalog itself so they are *meaningful* aesthetics,
not random noise:
  * single-facet: items matching a predicate (e.g. material == "leather")
  * multi-facet:  union of two predicates (e.g. leather sofas OR rattan chairs)
                  with utility = max over facets — this is the conflicting-taste case.
"""
from __future__ import annotations

import numpy as np


def _unit(v):
    return v / (np.linalg.norm(v) + 1e-9)


class SimulatedUser:
    def __init__(self, full: np.ndarray, directions: list[np.ndarray],
                 top_frac: float = 0.12, noise: float = 0.05, beta: float = 12.0,
                 seed: int = 0):
        self.full = full
        self.dirs = [_unit(d) for d in directions]
        self.rng = np.random.default_rng(seed)
        self.noise = noise
        self.beta = beta
        # hidden utility = best match across facets (handles conflicting tastes)
        self.utility = np.max(np.stack([full @ d for d in self.dirs]), axis=0)
        thresh = np.quantile(self.utility, 1 - top_frac)
        self.relevant = set(np.where(self.utility >= thresh)[0].tolist())

    def react(self, item_idxs: list[int], mode: str) -> list[dict]:
        if mode == "pair" and len(item_idxs) >= 2:
            a, b = item_idxs[0], item_idxs[1]
            p = 1.0 / (1.0 + np.exp(-self.beta * (self.utility[a] - self.utility[b])))
            winner, loser = (a, b) if self.rng.random() < p else (b, a)
            return [{"type": "choice", "winner": int(winner), "loser": int(loser)}]

        events = []
        for i in item_idxs:
            like = i in self.relevant
            if self.rng.random() < self.noise:   # label noise
                like = not like
            events.append({"type": "like" if like else "dislike", "item": int(i)})
        if mode == "grid":
            sel = [e["item"] for e in events if e["type"] == "like"]
            return [{"type": "grid", "selected": sel, "shown": [int(i) for i in item_idxs]}]
        return events


def attribute_direction(full, meta, predicate) -> np.ndarray:
    idx = [i for i, m in enumerate(meta) if predicate(m)]
    if not idx:
        raise ValueError("predicate matched nothing")
    return _unit(full[idx].mean(axis=0))


def make_users(catalog, space: str, seed: int = 0):
    """A small battery of hidden aesthetics used across experiments."""
    full = catalog.spaces[space].full
    meta = catalog.meta
    D = lambda pred: attribute_direction(full, meta, pred)
    users = {
        "leather": [D(lambda m: "leather" in (m.get("material") or "").lower())],
        "wood_warm": [D(lambda m: any(w in (m.get("material") or "").lower()
                                      for w in ["wood", "oak", "walnut", "rattan"]))],
        "dark_sofa": [D(lambda m: m.get("type") == "sofa"
                        and (m.get("color") or "") in ("black", "dark brown", "dark gray", "gray"))],
        # conflicting two-facet taste
        "leather+rattan": [
            D(lambda m: "leather" in (m.get("material") or "").lower()),
            D(lambda m: "rattan" in (m.get("material") or "").lower()
              or "wicker" in (m.get("material") or "").lower()),
        ],
    }
    return {k: (full, v) for k, v in users.items()}
