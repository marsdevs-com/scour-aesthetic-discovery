# Walkthrough video script (~7–8 min)

A storyboard for the 5–10 min walkthrough. Goal: show the working experience **and**
the critical thinking (trade-offs, surprises, what I'd improve). Keep the screen on the
app and the dashboard; cut to the code/report only where noted.

> Setup before recording: `docker compose up --build`, open `http://localhost:5173`,
> and have `docs/DECISIONS.md` + `backend/eval/report.md` in tabs.

---

### 0:00 — The problem (30s, on the start screen)
"When a designer starts a project, the hardest thing to communicate is their aesthetic.
Words like *warm* or *sculptural* are subjective. Scour wants to learn taste from
*reactions to images* — no quizzes, no fixed style categories. That's what this does."

### 0:30 — Cold start / exploration (1 min, Grid)
- Click **Begin**. "No profile yet, so it explores: these nine are k-means medoids across
  the whole catalog, DPP-diversified — maximum coverage of the aesthetic space."
- Pick a coherent taste (e.g. warm wood / organic / rattan). Continue.
- "One grid tap is nine signals — three loves, six passes. We already crossed into the
  *refine* stage." (point at the progress hint).

### 1:30 — Active learning (1.5 min, Swipe + Compare + internals)
- Toggle **show internals**. "Engine: hybrid. Stage: refine. Now each image is *chosen*,
  not random — Bayesian UCB picks what's most informative."
- Swipe a few. Note how picks track the warm-wood taste but still probe nearby regions.
- Switch to **Compare**. "Pairwise A/B is a cleaner signal than a like — it's a
  Bradley–Terry comparison; the duel is between two items the model can't yet separate."

### 3:00 — The taste profile (2 min, Dashboard) — the centerpiece
- Click **Reveal my aesthetic**.
- **Summary + chips:** "These labels are *zero-shot* — cosine between my taste and a CLIP
  text vocabulary. No style taxonomy anywhere; the words are discovered."
- **Taste map:** "UMAP of the catalog. Green = loved, clay = passed, rings = the facets it
  found."
- **Facets:** "It discovered I gravitate to more than one direction — organic modern,
  refined rattan, warm scandinavian. A naive single-vector profile would average these into
  mush. I cluster likes into facets and recommend across all of them."
- **Edit:** drag a facet weight to 0 → recs re-rank live. "The profile is inspectable and
  editable — a design tool, not a black box."
- **Engine switch:** flip Hybrid → Rocchio → Bayesian. "Same interaction history, three
  different models, re-ranked instantly."

### 5:00 — Under the hood (1.5 min, cut to code/diagram)
- README diagram: "Heavy ML — CLIP + DINOv2, PCA, UMAP, k-means — runs **once** offline.
  The serving engine is **pure numpy**, so a turn is ~25 ms."
- `engine/` tour: "Three engines behind one interface — Rocchio, Bayesian, Hybrid — plus a
  DPP/MMR diversity layer."

### 6:30 — Does it actually learn? (1 min, report.md)
- "I don't want to *assert* it works — I measure it. Simulated designers with a hidden
  aesthetic; the engine only sees noisy reactions."
- Point at E1: "Active selection lifts precision 0.65 → 0.89. Hybrid converges fastest —
  ~12 signals. E3: conflicting tastes, facet coverage 0.75 with precision 0.97."

### 7:30 — Trade-offs & what I'd improve (30–60s)
- "Three things surprised me: the Bayesian model is a better *selector* than *ranker* —
  that's why the hybrid splits those roles. A single Thompson draw looks broken in a grid,
  so diversity is a UX requirement, not just a metric. And label noise barely mattered once
  I grounded truth in embedding space."
- "With more time: guarantee rare-facet coverage, try SigLIP and a CLIP+DINO ensemble, and
  replace simulated users with replayed real sessions. Everything here is production-shaped —
  swap the numpy store for pgvector and the in-memory sessions for Redis."

---

**Recording tips:** 1280×800+, cursor highlight on. Pre-run one session so images are warm
in cache. If demoing conflicting tastes, deliberately pick two different aesthetics in the
first grid so multiple facets appear.
