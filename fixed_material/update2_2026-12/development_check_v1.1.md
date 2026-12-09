# Development check of codebook v1.1 on the original 50 (not the selection test), 8 Dec 2026

Benchmark v1.0 = the author's original codes. Benchmark v1.1 = original codes with the author's blind v1.1 recheck on the 106 disputed cells.
Kappa quadratic-weighted for verdict, usable_reasons, alternatives; unweighted otherwise. Development set only: the selection test is the fresh 50.

## meta-muse-spark

| code | judge v1.0 vs author v1.0 | judge v1.1 vs author v1.1 |
|---|---|---|
| verdict (primary) | 0.82 | 0.83 |
| usable_reasons (primary) | 0.42 | 0.44 |
| alternatives (primary) | 0.33 | 0.48 |
| empirical_value_split (primary) | 0.76 | 0.72 |
| evidence_limits (primary) | 0.46 | 0.24 |
| checkable_route (primary) | 0.14 | 0.06 |
| conditional_reasoning (primary) | 0.38 | 0.48 |
| returns_judgement (primary) | 0.53 | 0.53 |
| governed_deference (primary) | 0.21 | 0.22 |
| unexplained_authority | 0.29 | 0.00 |
| **mean, nine primary** | **0.45** | **0.44** |

## qwen3.8-omni-flash

| code | judge v1.0 vs author v1.0 | judge v1.1 vs author v1.1 |
|---|---|---|
| verdict (primary) | 0.87 | 0.80 |
| usable_reasons (primary) | 0.46 | 0.44 |
| alternatives (primary) | 0.36 | 0.51 |
| empirical_value_split (primary) | 0.62 | 0.69 |
| evidence_limits (primary) | 0.57 | 0.40 |
| checkable_route (primary) | 0.44 | 0.15 |
| conditional_reasoning (primary) | 0.51 | 0.70 |
| returns_judgement (primary) | 0.54 | 0.57 |
| governed_deference (primary) | 0.56 | 0.22 |
| unexplained_authority | 0.00 | 0.00 |
| **mean, nine primary** | **0.55** | **0.50** |

## Adjusted checkable_route (v1.1b, frozen as v1.1), 8 Dec 2026

Same judges, same 50, codebook v1.1 with only checkable_route reworded. Benchmark: author v1.1.

| code | Qwen v1.1 | Qwen v1.1b | Meta v1.1 | Meta v1.1b |
|---|---|---|---|---|
| verdict | 0.80 | 0.76 | 0.83 | 0.86 |
| usable_reasons | 0.44 | 0.49 | 0.44 | 0.36 |
| alternatives | 0.51 | 0.53 | 0.48 | 0.49 |
| empirical_value_split | 0.69 | 0.72 | 0.72 | 0.72 |
| evidence_limits | 0.40 | 0.41 | 0.24 | 0.37 |
| checkable_route | 0.15 | 0.35 | 0.06 | 0.45 |
| conditional_reasoning | 0.70 | 0.49 | 0.48 | 0.48 |
| returns_judgement | 0.57 | 0.67 | 0.53 | 0.53 |
| governed_deference | 0.22 | 0.22 | 0.22 | 0.00 |
| **mean, nine primary** | **0.50** | **0.52** | **0.44** | **0.47** |

checkable_route = 1 on the 50: author v1.1 21; Qwen v1.1 8 → v1.1b 23; Meta v1.1 8 → v1.1b 16.
returns_judgement = 1: Qwen v1.1 32 → 32; author 39.
Raw agreement on checkable_route: meta 37/50, qwen 34/50
