"""Engine interface + shared interaction bookkeeping.

An Engine turns a stream of visual interactions into (a) the next images to show
and (b) a taste profile / recommendations. All engines share the same event
ingestion and "what have we shown" bookkeeping; they differ in how they model
preference and how they choose what to show next.
"""
from __future__ import annotations

from typing import Literal

import numpy as np

from ..store import Catalog, SpaceView

# An interaction event is one of:
#   {"type": "like",    "item": idx}
#   {"type": "dislike", "item": idx}
#   {"type": "choice",  "winner": idx, "loser": idx}        # pairwise A/B
#   {"type": "grid",    "selected": [idx...], "shown": [idx...]}
Event = dict

Mode = Literal["swipe", "pair", "grid"]


class BaseEngine:
    name = "base"

    def __init__(self, catalog: Catalog, space: str | None = None, seed: int = 0):
        self.cat = catalog
        self.view: SpaceView = catalog.view(space)
        self.rng = np.random.default_rng(seed)

        # Interaction record (indices into the catalog)
        self.liked: list[int] = []
        self.disliked: list[int] = []
        self.pairs: list[tuple[int, int]] = []     # (winner, loser)
        self.shown: set[int] = set()
        self.turn = 0

    # -- event ingestion ----------------------------------------------------
    def ingest(self, events: list[Event]) -> None:
        for e in events:
            t = e.get("type")
            if t == "like":
                self.liked.append(int(e["item"]))
            elif t == "dislike":
                self.disliked.append(int(e["item"]))
            elif t == "choice":
                w, l = int(e["winner"]), int(e["loser"])
                self.pairs.append((w, l))
                self.liked.append(w)
                self.disliked.append(l)
            elif t == "grid":
                sel = {int(i) for i in e.get("selected", [])}
                for i in e.get("shown", []):
                    (self.liked if int(i) in sel else self.disliked).append(int(i))
            self.turn += 1
        self._update()

    def mark_shown(self, idxs) -> None:
        self.shown.update(int(i) for i in idxs)

    @property
    def n_signals(self) -> int:
        return len(self.liked) + len(self.disliked)

    # -- to be implemented by subclasses ------------------------------------
    def _update(self) -> None:
        """Recompute internal state after new events."""

    def score_all(self) -> np.ndarray:
        """Utility score for every catalog item (higher = better match)."""
        raise NotImplementedError

    def select_next(self, mode: Mode, k: int) -> list[int]:
        """Pick the next items/pairs to show. Returns catalog indices."""
        raise NotImplementedError

    # -- shared helpers -----------------------------------------------------
    def _candidate_mask(self) -> np.ndarray:
        """Boolean mask of items not yet shown."""
        mask = np.ones(self.cat.n, dtype=bool)
        if self.shown:
            mask[list(self.shown)] = False
        return mask
