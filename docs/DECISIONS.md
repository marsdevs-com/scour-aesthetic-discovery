# Algorithms & architecture: what I evaluated, chose, and rejected

This document is the reasoning behind the prototype. It maps to the questions in the
brief: how furniture is represented, how images are selected, how feedback updates the
profile, exploration vs exploitation, conflicting tastes, turning the profile into
recommendations, and latency/accuracy/convergence. Numbers cited are from
[`backend/eval/report.md`](../backend/eval/report.md) (10 trials/user, up to 54 signals).

---

## 1. Representing furniture images

**Chosen: CLIP (primary) + DINOv2 (compared), precomputed; learners run in PCA-64.**

| Option | Why considered | Verdict |
|---|---|---|
| **CLIP (ViT-B/32, LAION)** | Vision-language → image *and* text in one space; enables zero-shot taste labels ("warm, sculptural") with no taxonomy | **Primary.** Best precision in eval (E2: P@12 0.93 vs 0.89) and gives free human-readable labels |
| **DINOv2 (ViT-S/14)** | Self-supervised, strong pure form/texture, no text bias | **Kept & benchmarked.** Competitive (0.89); no text axis, so worse for labeling. Good fallback / ensemble candidate |
| SigLIP | Often > CLIP on retrieval | **Deferred.** Drop-in swap in `build_catalog.py`; not worth the extra download for the POC |
| Raw CNN / color histograms | Cheap | **Rejected.** Captures texture/color but not *aesthetic*; no semantic axis |

Two design decisions that mattered more than the model choice:

- **PCA-64 as the learner space.** Full embeddings are 512/384-D; fitting a preference
  model on ~10 clicks in 512-D overfits. Projecting to 64-D (fit offline) regularizes the
  learner, speeds it up, and barely dents retrieval (full vectors are still used for
  similarity and diversity). This is the single biggest guard against "overfitting a few
  interactions."
- **All heavy compute is offline.** CLIP/DINOv2 inference, PCA, UMAP, k-means, and the CLIP
  text anchors are computed once by `build_catalog.py`. **The serving container has no
  torch** — just numpy — so a turn is a few matrix multiplies.

---

## 2 & 3. Selecting images, and how feedback updates the profile

I built **three interchangeable engines** behind one interface and benchmarked them
head-to-head (they're switchable live in the UI on the *same* history).

### A. Rocchio relevance feedback (geometric)
Taste vector `q ← β·mean(liked) − γ·mean(disliked)`; rank by cosine. Extended to be
**multi-modal**: liked items are k-means-clustered into *facets*, and an item scores by
its **best-matching facet** (not the average). O(d), training-free, interpretable.
- **Result:** high precision (E1: **0.90**) but a point estimate with no uncertainty, so
  it's a poor *selector* of what to show next; and k-means-per-update makes it the slowest
  (~50 ms).

### B. Bayesian preference learning (probabilistic + active)
`P(like|x)=σ(wᵀx)` as **Laplace logistic regression** in PCA space, prior `N(0, I/λ)`;
pairwise choices fold in via the **Bradley–Terry** likelihood `σ(wᵀ(x_a−x_b))`. Each
update refits the MAP by Newton/IRLS and keeps the posterior covariance.
- **Selection is the point:** the posterior enables active learning — **Thompson sampling**
  (sample `w`, act greedily) or **LinUCB** (`μᵀx + κ·√(xᵀΣx)`). Exploration/exploitation
  falls out and **auto-anneals** as the posterior contracts.
- **Result:** a weaker *ranker* on its own (E1: **0.76**; a single linear `w` is unimodal)
  but a strong, cheap *selector*. I switched the default from Thompson → **UCB** because
  Thompson's per-step randomness gave high variance on small data (some seeds collapsed);
  UCB keeps true preferences on top while probing uncertainty.

### C. Hybrid (shipped default) — stage each where it's strongest
```
EXPLORE  (cold start) : k-means medoids + DPP  → map the space fast, no profile assumed
REFINE   (active)     : Bayesian UCB + A/B duels → sharpen with the fewest interactions
EXPLOIT  (results)    : rank by Bayesian mean ⊕ Rocchio best-facet, DPP-diversified
```
- **Result:** best of both — top accuracy (E1: **0.89–0.93**) **and fastest convergence
  (~12 signals to P@12≥0.5 vs 14–16 for the others)**.

**Why hybrid, not one algorithm:** the eval makes the trade-off concrete. Rocchio ranks
well but can't choose informative images; Bayesian chooses well but ranks worse alone. The
hybrid uses Bayesian uncertainty to *drive selection* and Rocchio facets to *shape the
final recommendations*. That division of labor is the core architectural bet.

**Active learning is worth it.** Holding the taste model fixed and only changing *selection*
from random → intelligent lifts precision **0.65 → 0.89–0.90** (E1, `random→rocchio` row).

---

## 4. Exploration vs exploitation

- **Within a turn:** UCB's `κ·√(xᵀΣx)` (or a Thompson draw) adds an uncertainty bonus;
  **annealing is automatic** because the posterior variance shrinks with data.
- **Across the session:** explicit stages (explore → refine → exploit) keyed on signal count,
  plus an **ε exploration floor** so early clicks can't trap the profile.
- **Anti-repetition:** every visible batch and the final recs are **DPP**-diversified
  (greedy MAP, Chen et al. 2018) — stronger than MMR for multi-modal tastes because it models
  set-level volume, not just pairwise redundancy. A fix I made mid-build: a single Thompson
  draw produced "9 near-identical chairs," so visible batches now prefilter by relevance then
  DPP-diversify.

---

## 5. Conflicting / multi-dimensional tastes

A designer who likes **warm organic wood** *and* **industrial metal** must not be averaged
into a muddy middle. Handled at three levels:
1. **Facets:** liked items are clustered; both Rocchio scoring and the profile use the
   **best-matching facet**, so distinct tastes coexist.
2. **Facet-balanced recommendations:** rec slots are allocated across facets (≥1 each) so the
   stronger taste can't crowd out the weaker one.
3. **Visible in the product:** the dashboard shows each facet with exemplars + an editable
   weight slider, and the UMAP "taste map" draws a ring per facet.

**Measured (E3, a two-facet *leather ∪ rattan* designer):** facet-aware recs raised the
hybrid's **facet coverage 0.55 → 0.75** while keeping **P@12 = 0.97**. Honest caveat: a
minority taste that is rare in the catalog (rattan) still isn't *always* surfaced in 12 slots
— the clearest "with more time" item (see below).

---

## 6. Profile → useful recommendations

The profile is designed to plug into Scour's existing product, not to be a black box:
- **Zero-shot CLIP labels** against an aesthetic vocabulary → a readable summary
  ("Refined · Organic Modern · Contemporary") with **no fixed style taxonomy**.
- **Dominant materials/colors/types** from liked-item metadata → maps directly onto Scour's
  material/period/style search filters.
- **Editable:** per-facet weight sliders re-rank live (`/profile/edit`); engine switch re-ranks
  on the same history. The profile is a *vector* (and a set of facet centroids), so it drops
  straight into pgvector/Qdrant ANN search over the real catalog.

---

## 7. Latency, accuracy, convergence

- **Latency:** offline precompute + numpy serving → **~26 ms/turn for the hybrid** (measured;
  Rocchio's k-means-per-update is the only ~50 ms outlier). Verified interactive in-browser.
- **Convergence:** hybrid reaches useful recommendations in **~12 signals (≈2 short screens)**.
- **Accuracy:** P@12 ≈ 0.89–0.93, utility-percentile ≈ 0.91 — recommendations sit in the top
  ~9% of the catalog by the user's hidden preference.
- **How we know it's *learning*, not guessing:** an offline harness
  ([`backend/eval`](../backend/eval)) with **simulated designers** whose aesthetic is hidden
  from the engine; it only sees noisy reactions, and we score whether its recommendations
  recover the held-out favorites. This is what makes the claims falsifiable.

---

## Storage & scale (what production needs that the POC skips)

| Concern | POC | Production |
|---|---|---|
| Vector store | in-memory numpy (4k × 512 → a single matmul) | **pgvector / Qdrant** ANN; profile vector + facet centroids as the query |
| Sessions | in-process dict | **Redis** (engines are already replayable from an event log) |
| Embeddings | batch script, MPS/CPU | GPU batch + incremental embedding of new catalog items |
| Facet k-means | recomputed per request | cache/incremental per session |

---

## What I'd do with more time (and what surprised me)

- **Surprised:** (1) the pure Bayesian model is a better *selector* than *ranker* — the
  opposite of my prior, and the reason the hybrid splits those roles. (2) A single Thompson
  draw looks broken in a grid (near-duplicates) even though it's "correct" exploration —
  **diversity is a UX requirement, not just a metric.** (3) Dataset label noise barely
  mattered once I defined ground truth in embedding space.
- **Improve:** guarantee rare-facet coverage (reserve a slot + relax the ANN radius for the
  minority facet); add real pairwise-only sessions to the eval; try SigLIP and a CLIP+DINO
  ensemble; a thin learned head on top of PCA instead of a linear model; and instrument real
  interaction logs to replace simulated users with replayed human sessions.
- **Different next time:** start the diversity (DPP) layer on day one rather than bolting it on
  after seeing repetitive batches.
