# Scour — Visual Furniture Aesthetic Discovery

A working prototype that learns a designer's **aesthetic** from pure visual
interaction — swiping, side-by-side comparisons, and grid picks — with **no style
quizzes and no rigid style categories**. As you react, it builds a multi-faceted
taste profile in real time and turns it into recommendations.

- **Frontend:** React + TypeScript + Vite + Tailwind + Framer Motion (swipe / compare / grid + a live taste dashboard).
- **Backend:** FastAPI, **pure-numpy** recommendation engine (no torch at serving time).
- **Vision:** CLIP + DINOv2 embeddings, precomputed offline.
- **Engines:** three interchangeable approaches — **Rocchio** relevance feedback, **Bayesian** preference learning (Laplace logistic + UCB/Thompson active selection), and a **Hybrid** that stages them. Switchable live in the UI.

> Full reasoning — what was evaluated, chosen, and rejected, with benchmarks — is in
> **[docs/DECISIONS.md](docs/DECISIONS.md)**. Measured results are in **[backend/eval/report.md](backend/eval/report.md)**.

---

## Run it (one command)

```bash
docker compose up --build
# then open http://localhost:5173
```

The backend port is not published to the host (the frontend nginx proxies to it on
the internal network), so it won't collide with anything already running locally.
The precomputed catalog (~4,000 images + embeddings, ~110 MB) is bundled in `data/`,
so there is nothing to download or train — it's clone-and-run.

### Run locally without Docker (dev)

```bash
# backend
python3 -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements.txt
DATA_DIR=$PWD/data uvicorn backend.app.main:app --port 8077

# frontend (separate shell)
cd frontend && npm install
VITE_API_PROXY=http://localhost:8077 npm run dev   # http://localhost:5173
```

---

## What to try in the demo

1. **Begin** → pick the pieces you're drawn to in the grid (cold-start exploration).
2. Switch to **Swipe** / **Compare** — the system moves from exploring to actively
   choosing the most informative images (watch the progress hint and *show internals*).
3. **Reveal my aesthetic** → the taste dashboard:
   - a one-line aesthetic summary + descriptive chips (zero-shot CLIP labels, not fixed categories),
   - a **taste map** (UMAP) with your loves, passes, and discovered facet rings,
   - **aesthetic facets** — if you like more than one direction (e.g. *warm organic* **and** *industrial*), both are surfaced with exemplars and **weight sliders you can edit**,
   - **recommendations** that update live as you re-weight facets or **switch the engine** (hybrid / rocchio / bayesian) on the same history.

---

## How it works (one screen)

```
 OFFLINE (scripts/build_catalog.py, torch)         SERVING (pure numpy, <~50ms/turn)
 ┌───────────────────────────────────┐             ┌─────────────────────────────────┐
 │ furniture images                  │             │ FastAPI session                 │
 │   → CLIP + DINOv2 embeddings      │   artifacts │   interactions → engine update  │
 │   → PCA(64) · UMAP(2) · k-means   │ ─────────►  │   engine.select_next(mode)      │
 │   → CLIP text anchors (vocab)     │   data/*.npy│   profile() · recommend()       │
 └───────────────────────────────────┘             └─────────────────────────────────┘
        heavy ML happens once                       React UI: swipe / compare / grid / dashboard
```

**Representation.** Each image → a CLIP vector (vision-language; also enables
zero-shot text labels like *"warm, sculptural"*) and a DINOv2 vector (self-supervised,
pure form/texture). Learners run in a **PCA-64** space (fast, regularized against
overfitting the first few clicks); retrieval and diversity use the full vectors.

**Selection.** Cold start = k-means medoids + DPP for broad coverage. Then active
learning (Bayesian UCB / Thompson, plus informative A/B duels) chooses what to show.
Results are **DPP-diversified** so output never gets repetitive.

**Profile → recommendations.** Liked items are clustered into **facets** (multi-modal,
so conflicting tastes don't average into mush); recommendations allocate slots across
facets so every taste is represented, then rank by the engine's utility.

See **[docs/DECISIONS.md](docs/DECISIONS.md)** for the algorithms evaluated and why.

---

## Repo layout

```
backend/
  app/engine/   base · rocchio · bayesian · hybrid · selection (MMR/DPP) · profile
  app/main.py   FastAPI (session, feedback, next, profile, recommendations, engine switch, edit)
  scripts/build_catalog.py   offline: download → embed → PCA/UMAP/k-means → artifacts
  eval/         simulated users · metrics · run_experiments → report.md
  tests/        pytest: learning, latency, multi-facet, session
frontend/src/   SwipeDeck · Compare · Grid · Dashboard · TasteMap · App · api
data/           precomputed catalog + embeddings (bundled)
docs/           DECISIONS.md · VIDEO_SCRIPT.md
```

## Tests & experiments

```bash
DATA_DIR=$PWD/data pytest backend/tests -q
DATA_DIR=$PWD/data python -m backend.eval.run_experiments   # writes backend/eval/report.md
```

## Notes / scope

- Dataset is a labeled Hugging Face furniture set (`filnow/furniture-synthetic-dataset-30k`);
  the pipeline is dataset-agnostic — swap `load_rows` in `build_catalog.py` to point at
  Scour's real catalog. Labels are used **only** for offline evaluation ground truth.
- At this catalog size an in-memory numpy store is faster than a vector DB; `DECISIONS.md`
  covers the pgvector/Qdrant path for production scale.
