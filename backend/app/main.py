"""FastAPI service for visual furniture-aesthetic discovery.

The catalog loads once at startup (shared, read-only). Each session owns a
stateful engine plus a replayable event log so we can hot-swap engines
(rocchio / bayesian / hybrid) on the *same* interaction history — this powers
the live A/B comparison in the UI and keeps per-turn work to small numpy ops.
"""
from __future__ import annotations

import threading
import uuid

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sklearn.cluster import KMeans

from .store import Catalog, SessionStore, DATA_DIR
from .engine.base import BaseEngine
from .engine.rocchio import RocchioEngine
from .engine.bayesian import BayesianEngine
from .engine.hybrid import HybridEngine
from .engine import profile as profile_mod
from .engine import selection

ENGINES = {"rocchio": RocchioEngine, "bayesian": BayesianEngine, "hybrid": HybridEngine}

app = FastAPI(title="Scour — Visual Aesthetic Discovery")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

CATALOG: Catalog | None = None
SESSIONS = SessionStore()


@app.on_event("startup")
def _load():
    global CATALOG
    CATALOG = Catalog()
    app.mount("/images", StaticFiles(directory=str(DATA_DIR / "images")), name="images")


def make_engine(name: str, space: str | None, seed: int) -> BaseEngine:
    if name not in ENGINES:
        raise HTTPException(400, f"unknown engine '{name}'")
    return ENGINES[name](CATALOG, space, seed=seed)


class Session:
    def __init__(self, engine_name: str, space: str | None, seed: int):
        self.lock = threading.Lock()
        self.engine_name = engine_name
        self.space = space
        self.seed = seed
        self.events: list[dict] = []
        self.engine = make_engine(engine_name, space, seed)

    def switch(self, engine_name: str):
        self.engine_name = engine_name
        eng = make_engine(engine_name, self.space, self.seed)
        if self.events:
            eng.ingest(self.events)
        eng.mark_shown(list(self.engine.shown))
        self.engine = eng


# -------------------------------------------------------------------- models
class CreateReq(BaseModel):
    engine: str = "hybrid"
    space: str | None = None
    k: int = 9
    mode: str = "grid"


class FeedbackReq(BaseModel):
    events: list[dict]
    mode: str = "swipe"
    k: int = 6


class EditReq(BaseModel):
    weights: list[float]


class SwitchReq(BaseModel):
    engine: str


def _batch(sess: Session, mode: str, k: int) -> dict:
    idxs = sess.engine.select_next(mode, k)
    sess.engine.mark_shown(idxs)
    return {"mode": mode, "items": CATALOG.items(idxs)}


def _stats(sess: Session) -> dict:
    eng = sess.engine
    return {
        "engine": eng.name,
        "stage": eng.stage() if hasattr(eng, "stage") else eng.name,
        "n_signals": eng.n_signals,
        "n_liked": len(eng.liked),
        "n_disliked": len(eng.disliked),
        "turn": eng.turn,
    }


# -------------------------------------------------------------------- routes
@app.get("/api/config")
def config():
    return {
        "n": CATALOG.n,
        "spaces": list(CATALOG.spaces.keys()),
        "primary": CATALOG.primary,
        "engines": list(ENGINES.keys()),
        "models": CATALOG.models,
    }


@app.post("/api/session")
def create(req: CreateReq):
    sid = uuid.uuid4().hex[:12]
    seed = int.from_bytes(uuid.uuid4().bytes[:4], "big")
    sess = Session(req.engine, req.space, seed)
    SESSIONS.put(sid, sess)
    with sess.lock:
        batch = _batch(sess, req.mode, req.k)
    return {"session_id": sid, **_stats(sess), "batch": batch}


def _get(sid: str) -> Session:
    sess = SESSIONS.get(sid)
    if sess is None:
        raise HTTPException(404, "session not found")
    return sess


@app.post("/api/session/{sid}/feedback")
def feedback(sid: str, req: FeedbackReq):
    sess = _get(sid)
    with sess.lock:
        sess.events.extend(req.events)
        sess.engine.ingest(req.events)
        batch = _batch(sess, req.mode, req.k)
        return {**_stats(sess), "batch": batch}


@app.get("/api/session/{sid}/next")
def next_batch(sid: str, mode: str = "swipe", k: int = 6):
    sess = _get(sid)
    with sess.lock:
        return {**_stats(sess), "batch": _batch(sess, mode, k)}


@app.get("/api/session/{sid}/profile")
def get_profile(sid: str):
    sess = _get(sid)
    with sess.lock:
        return profile_mod.build_profile(sess.engine)


@app.get("/api/session/{sid}/recommendations")
def get_recs(sid: str, k: int = 12):
    sess = _get(sid)
    with sess.lock:
        return {"items": profile_mod.recommend(sess.engine, k)}


@app.post("/api/session/{sid}/engine")
def switch_engine(sid: str, req: SwitchReq):
    sess = _get(sid)
    with sess.lock:
        sess.switch(req.engine)
        return _stats(sess)


@app.post("/api/session/{sid}/profile/edit")
def edit_profile(sid: str, req: EditReq):
    """Re-rank recommendations under user-adjusted facet weights (inspect & edit).
    Recomputes CLIP-space facets from liked items (stable seed) and scores by the
    weighted best-facet match."""
    sess = _get(sid)
    with sess.lock:
        eng = sess.engine
        clip = CATALOG.spaces["clip"].full
        liked = list(dict.fromkeys(eng.liked))
        if not liked:
            return {"items": []}
        L = clip[liked]
        n_f = min(len(req.weights) or 3, max(1, len(liked)))
        if len(L) >= 2 and n_f >= 2:
            km = KMeans(n_clusters=n_f, n_init=4, random_state=0).fit(L)
            cents = km.cluster_centers_
        else:
            cents = L.mean(0, keepdims=True)
        cents = cents / (np.linalg.norm(cents, axis=1, keepdims=True) + 1e-9)
        w = np.array((req.weights + [1.0] * cents.shape[0])[: cents.shape[0]])
        sims = clip @ cents.T * w[None, :]
        scores = sims.max(axis=1)
        disliked = set(eng.disliked)
        order = [i for i in np.argsort(scores)[::-1] if i not in disliked][:60]
        picks = selection.dpp_greedy(scores[order], clip[order], 12, quality_weight=1.5)
        items = []
        for i in picks:
            idx = int(order[i]); it = CATALOG.item(idx)
            it["score"] = round(float(scores[idx]), 4); items.append(it)
        return {"items": items}


@app.get("/api/health")
def health():
    return {"ok": True, "n": CATALOG.n if CATALOG else 0}
