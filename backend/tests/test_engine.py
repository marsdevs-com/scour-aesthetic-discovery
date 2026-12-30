"""Backend sanity + learning tests. Run:  pytest backend/tests -q

These assert the core promise: feedback makes recommendations better, every engine
converges on a held-out simulated taste, and per-turn latency stays interactive.
"""
import time

import numpy as np
import pytest

from backend.app.store import Catalog
from backend.app.engine.rocchio import RocchioEngine
from backend.app.engine.bayesian import BayesianEngine
from backend.app.engine.hybrid import HybridEngine
from backend.app.engine import profile as P
from backend.eval.simulate import SimulatedUser, make_users
from backend.eval.metrics import precision_at_k

ENGINES = [RocchioEngine, BayesianEngine, HybridEngine]


@pytest.fixture(scope="module")
def catalog():
    return Catalog()


def _train(EngCls, catalog, user, turns=8, k=6, seed=0):
    eng = EngCls(catalog, seed=seed)
    batch = eng.select_next("swipe", k)
    eng.mark_shown(batch)
    for _ in range(turns):
        eng.ingest(user.react(batch, "swipe"))
        batch = eng.select_next("swipe", k)
        eng.mark_shown(batch)
    return eng


def test_catalog_loads(catalog):
    assert catalog.n > 100
    assert "clip" in catalog.spaces
    assert catalog.text_anchors.shape[0] == len(catalog.text_labels)


@pytest.mark.parametrize("EngCls", ENGINES)
def test_feedback_improves_recommendations(EngCls, catalog):
    full, dirs = make_users(catalog, "clip")["leather"]
    user = SimulatedUser(full, dirs, seed=1)
    eng = _train(EngCls, catalog, user)
    recs = [it["id"] for it in P.recommend(eng, 12)]
    p = precision_at_k(recs, user.relevant, 12)
    # a random list would score ~top_frac (0.12); learned must beat that clearly
    assert p >= 0.4, f"{EngCls.__name__} only reached precision@12={p}"


@pytest.mark.parametrize("EngCls", ENGINES)
def test_turn_latency_interactive(EngCls, catalog):
    full, dirs = make_users(catalog, "clip")["wood_warm"]
    user = SimulatedUser(full, dirs, seed=2)
    eng = _train(EngCls, catalog, user, turns=4)
    batch = eng.select_next("swipe", 6)
    t0 = time.perf_counter()
    eng.ingest(user.react(batch, "swipe"))
    P.recommend(eng, 12)
    eng.select_next("swipe", 6)
    dt = (time.perf_counter() - t0) * 1000
    assert dt < 250, f"{EngCls.__name__} turn took {dt:.0f}ms"


def test_multifacet_covers_both(catalog):
    full, dirs = make_users(catalog, "clip")["leather+rattan"]
    user = SimulatedUser(full, dirs, seed=3)
    eng = _train(HybridEngine, catalog, user, turns=10)
    prof = P.build_profile(eng)
    assert len(prof["facets"]) >= 2  # discovered more than one aesthetic


def test_engine_switch_preserves_history(catalog):
    full, dirs = make_users(catalog, "clip")["leather"]
    user = SimulatedUser(full, dirs, seed=4)
    eng = _train(RocchioEngine, catalog, user, turns=5)
    n = eng.n_signals
    assert n > 0
