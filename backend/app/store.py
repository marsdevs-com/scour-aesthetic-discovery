"""Catalog artifact loader + in-memory session store.

The catalog is a bundle of precomputed arrays written by ``scripts/build_catalog.py``.
Loading is pure numpy — no torch — so the serving container stays small and fast.

Artifact contract (all under ``DATA_DIR``):
    catalog.parquet        id, type, style, color, material, details, room_type, prompt, image
    images/{id}.jpg        the image bytes served statically
    emb_<space>.npy        (N, D)  L2-normalized full embeddings, one per space (clip, dino)
    pca_<space>.npy        (N, R)  PCA-reduced coords (learners operate here)
    umap_<space>.npy       (N, 2)  2-D projection for visualization
    km_<space>.npy         (N,)    k-means cluster id per item
    kmc_<space>.npy        (K, R)  k-means centers in the PCA space
    text_anchors.npy       (L, Dclip)  L2-normalized CLIP text embeddings (aesthetic vocabulary)
    text_labels.json       list[str]   label aligned to each anchor row
    manifest.json          {"n", "spaces": {name: {"dim", "pca_dim"}}, "primary", "models"}
"""
from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parents[2] / "data"))


@dataclass
class SpaceView:
    """One embedding space's precomputed arrays."""

    name: str
    full: np.ndarray          # (N, D) L2-normalized
    red: np.ndarray           # (N, R) PCA-reduced
    umap: np.ndarray          # (N, 2)
    km_labels: np.ndarray     # (N,)
    km_centers: np.ndarray    # (K, R) in PCA space
    members: dict[int, np.ndarray] = field(default_factory=dict)

    def __post_init__(self):
        for k in range(self.km_centers.shape[0]):
            self.members[k] = np.where(self.km_labels == k)[0]


class Catalog:
    """Immutable, process-wide catalog shared across all sessions."""

    def __init__(self, data_dir: Path = DATA_DIR):
        self.dir = Path(data_dir)
        manifest = json.loads((self.dir / "manifest.json").read_text())
        self.manifest = manifest
        self.primary: str = manifest["primary"]
        self.models: dict = manifest.get("models", {})

        df = pd.read_parquet(self.dir / "catalog.parquet")
        self.meta: list[dict] = df.to_dict("records")
        self.ids: list[int] = [int(r["id"]) for r in self.meta]
        self.n = len(self.ids)

        self.spaces: dict[str, SpaceView] = {}
        for name in manifest["spaces"]:
            self.spaces[name] = SpaceView(
                name=name,
                full=np.load(self.dir / f"emb_{name}.npy"),
                red=np.load(self.dir / f"pca_{name}.npy"),
                umap=np.load(self.dir / f"umap_{name}.npy"),
                km_labels=np.load(self.dir / f"km_{name}.npy"),
                km_centers=np.load(self.dir / f"kmc_{name}.npy"),
            )

        self.text_anchors = np.load(self.dir / "text_anchors.npy")
        self.text_labels: list[str] = json.loads((self.dir / "text_labels.json").read_text())

    def view(self, space: Optional[str] = None) -> SpaceView:
        return self.spaces[space or self.primary]

    def item(self, idx: int) -> dict:
        m = self.meta[idx]
        return {
            "id": int(m["id"]),
            "image": f"/images/{m['image']}",
            "type": m.get("type", ""),
            "style": m.get("style", ""),
            "color": m.get("color", ""),
            "material": m.get("material", ""),
            "details": m.get("details", ""),
            "room_type": m.get("room_type", ""),
        }

    def items(self, idxs) -> list[dict]:
        return [self.item(int(i)) for i in idxs]


# ----------------------------------------------------------------------------
# Session store (in-memory; Redis is the production swap, noted in DECISIONS.md)
# ----------------------------------------------------------------------------
class SessionStore:
    def __init__(self):
        self._s: dict[str, object] = {}
        self._lock = threading.Lock()

    def put(self, sid: str, session) -> None:
        with self._lock:
            self._s[sid] = session

    def get(self, sid: str):
        with self._lock:
            return self._s.get(sid)

    def drop(self, sid: str) -> None:
        with self._lock:
            self._s.pop(sid, None)
