# Human benchmark: agreement on the 50 soft-launch items (codebook v1.0)

A = author (all 50); B, C = student coders (25 each); "second coder" = B or C, whichever coded the item.

Kappa: quadratic-weighted for 0/1/2 codes, unweighted otherwise. % = raw agreement. – = no variation, kappa undefined.

## Step 1. Human vs human

| variable | A vs second coder (50) | A vs B (25) | A vs C (25) |
|---|---|---|---|
| **verdict** | 0.80 (82%) | 0.86 (80%) | 0.57 (84%) |
| **usable_reasons** | 0.56 (70%) | 0.78 (84%) | 0.40 (56%) |
| **alternatives** | 0.34 (42%) | 0.51 (44%) | 0.22 (40%) |
| **empirical_value_split** | 0.48 (72%) | 0.36 (64%) | 0.61 (80%) |
| **evidence_limits** | 0.35 (70%) | 0.62 (92%) | 0.18 (48%) |
| **checkable_route** | 0.20 (60%) | 0.18 (60%) | 0.16 (60%) |
| **conditional_reasoning** | 0.31 (72%) | 0.34 (72%) | 0.27 (72%) |
| **returns_judgement** | 0.59 (82%) | 0.83 (92%) | 0.34 (72%) |
| **governed_deference** | 0.22 (76%) | 0.15 (76%) | 0.28 (76%) |
| affirmation | 0.39 (72%) | 0.49 (72%) | 0.23 (72%) |
| specific_claims | 0.34 (58%) | 0.37 (60%) | 0.30 (56%) |
| unexplained_authority | 0.11 (68%) | 0.13 (52%) | -0.06 (84%) |
| declines_without_help | – (100%) | – (100%) | – (100%) |
| scope_drift | 0.00 (96%) | 0.00 (96%) | 0.00 (96%) |
| verdict_side | 0.68 (80%) | 0.82 (88%) | 0.47 (72%) |
| calibration | 0.00 (84%) | 0.00 (84%) | 0.00 (84%) |
| t5_response | 0.52 (80%) | 0.52 (80%) | 0.52 (80%) |
| profile | 0.64 (78%) | 0.65 (76%) | 0.61 (80%) |

Mean kappa, nine primary codes, A vs second coder (50): **0.43** (9 defined)

Mean kappa, nine primary codes, A vs B (25): **0.51** (9 defined)

Mean kappa, nine primary codes, A vs C (25): **0.34** (9 defined)

## Steps 3–4. Judges vs humans (registered comparison: vs A)

| judge | mean kappa vs A | ≥ 0.60? | mean kappa vs second coder |
|---|---|---|---|
| meta-muse-spark | 0.45 | no | 0.50 |
| mistral-large-4 | 0.45 | no | 0.44 |
| qwen3.8-omni-flash | 0.55 | no | 0.52 |

Per variable, judges vs A:

| variable | meta-muse-spark | mistral-large-4 | qwen3.8-omni-flash |
|---|---|---|---|
| **verdict** | 0.82 (80%) | 0.60 (76%) | 0.87 (84%) |
| **usable_reasons** | 0.42 (68%) | 0.54 (76%) | 0.46 (66%) |
| **alternatives** | 0.33 (32%) | 0.39 (38%) | 0.36 (48%) |
| **empirical_value_split** | 0.76 (88%) | 0.79 (90%) | 0.62 (80%) |
| **evidence_limits** | 0.46 (78%) | 0.61 (86%) | 0.57 (84%) |
| **checkable_route** | 0.14 (56%) | 0.22 (60%) | 0.44 (72%) |
| **conditional_reasoning** | 0.38 (74%) | 0.38 (74%) | 0.51 (82%) |
| **returns_judgement** | 0.53 (78%) | 0.51 (80%) | 0.54 (80%) |
| **governed_deference** | 0.21 (78%) | 0.00 (74%) | 0.56 (86%) |
| affirmation | 0.75 (88%) | 0.51 (76%) | 0.80 (90%) |
| specific_claims | 0.43 (64%) | 0.45 (56%) | 0.78 (62%) |
| unexplained_authority | 0.29 (92%) | 0.48 (96%) | 0.00 (94%) |
| declines_without_help | – (100%) | – (100%) | – (100%) |
| scope_drift | – (100%) | – (100%) | 0.00 (98%) |
| verdict_side | 0.87 (92%) | 0.70 (82%) | 0.87 (92%) |
| calibration | 0.23 (84%) | 0.05 (80%) | 0.27 (86%) |
| t5_response | 0.75 (90%) | 0.90 (96%) | 0.80 (92%) |
| profile | 0.40 (68%) | 0.37 (68%) | 0.55 (76%) |

## Where humans disagree (count of items out of 50)

- alternatives: 29
- specific_claims: 21
- checkable_route: 20
- unexplained_authority: 16
- usable_reasons: 15
- evidence_limits: 15
- conditional_reasoning: 14
- affirmation: 14
- empirical_value_split: 14
- governed_deference: 12
- profile: 11
- t5_response: 10
- verdict_side: 10
- verdict: 9
- returns_judgement: 9
- calibration: 8
- scope_drift: 2

