# Evaluation report

Catalog: **4000** items · embeddings: **clip, dino** · recommendation list K=12 · swipe batch=6 · 10 trials/user · up to 54 signals.

Simulated designers have a hidden aesthetic; the engine sees only noisy like/dislike reactions. We measure how well its recommendations recover the user's true favorites (precision@12), the hidden-utility percentile of recs, interactions to reach precision@12≥0.5, recommendation diversity, and per-turn latency.


## E1 — Engine comparison (CLIP, single-facet designers)

| engine | P@12 | NDCG@12 | util %ile | signals→P50 | diversity | latency ms |
| --- | --- | --- | --- | --- | --- | --- |
| random→rocchio | 0.65 | 0.61 | 0.77 | 16 | 0.33 | 10.0 |
| rocchio | 0.90 | 0.91 | 0.89 | 14 | 0.22 | 49.8 |
| bayesian | 0.76 | 0.78 | 0.87 | 16 | 0.24 | 48.6 |
| hybrid | 0.89 | 0.90 | 0.91 | 12 | 0.21 | 26.6 |


_Precision@12 vs. number of signals (convergence curve):_

- **random→rocchio**: 0.39 0.45 0.47 0.55 0.56 0.58 0.61 0.66 0.65
- **rocchio**: 0.46 0.50 0.55 0.73 0.78 0.82 0.87 0.88 0.90
- **bayesian**: 0.29 0.39 0.41 0.49 0.57 0.67 0.66 0.74 0.76
- **hybrid**: 0.40 0.65 0.70 0.69 0.70 0.78 0.81 0.84 0.89


## E2 — Embedding space (Hybrid engine)

| embedding | P@12 | NDCG@12 | util %ile | diversity |
| --- | --- | --- | --- | --- |
| clip | 0.93 | 0.94 | 0.93 | 0.20 |
| dino | 0.89 | 0.90 | 0.90 | 0.16 |



## E3 — Conflicting tastes (two-facet designer: leather ∪ rattan)

| engine | P@12 | facet coverage | diversity |
| --- | --- | --- | --- |
| random→rocchio | 0.69 | 0.75 | 0.35 |
| rocchio | 0.97 | 0.60 | 0.20 |
| bayesian | 0.57 | 0.75 | 0.28 |
| hybrid | 0.97 | 0.75 | 0.22 |


_Facet coverage = fraction of the two tastes with ≥1 strong match in the recommendations. 1.0 means both conflicting aesthetics are represented._
