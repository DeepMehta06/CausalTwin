# V2 development protocol

Written before any V2 result was computed. V1 and its results are preserved at tag `v1.0-stable`.

## Evidence status

All V1 external results (the 900 DoTime episodes of `orig`, Tennessee Eastman, Ultra-Processed Food, CausalTime baselines) were inspected while diagnosing V1. They are **development evidence**, not untouched test data. V2 numbers on them are labelled **exploratory**.

## Splits

| Benchmark | Development | Final test |
|---|---|---|
| DoTime `dot-Identifiability-v1` 1.2.0 (each episode has its own SCM) | `dev`: episode indices 100 to 159 of each of the 9 structures (540 episodes), plus the already inspected `orig` indices 0 to 99 for diagnostics | `test`: indices 600 to 699 of each structure (900 episodes), **sealed**: run once, after the V2 configuration is frozen and hashed in `frozen_config_v2.json` |
| CIPCaD-Bench TE, UF | none available | no untouched data exists (one dataset each, one reference graph). Results are exploratory. V2 settings are **not** selected on them. |
| CausalTime | none | no untouched data exists. Results are exploratory. V2 settings are not selected on them. |

Hyperparameters are selected only on DoTime `dev`. TE, UF and CausalTime receive the preset chosen on that basis (or its documented scalable variant) exactly once.

## Selection rules

- Discovery settings (`pc_alpha`, `tau_max` mode, `max_conds_dim`, screening) and SCM library: chosen on `dev` by directed/lag-resolved F1 and intervention RMSE and effect-direction accuracy, with ties broken toward the simpler and cheaper option.
- The interval scale and abstention thresholds are fitted on `dev` (split-conformal style scalar) and applied unchanged to `test`.
- Staged search, not a Cartesian grid: stage 1 discovery with the V1 SCM; stage 2 SCM variants on the best discovery; stage 3 calibration of intervals and abstention.
- Nothing is selected on `test`, TE, UF or CausalTime scores.
- Which tuning ideas were prompted by looking at V1's UF and CausalTime results is disclosed in the report.

## Compute limits

One worker, BLAS/OpenMP/Numba threads pinned to 1, per-job hard limits, resumable runners (rows appended and skipped when present), CPU time and peak memory recorded. Jobs that have already shown identical timeout behaviour are not repeated.

## Reporting

Every evaluated configuration is reported, including those that did not help. Unfavourable episodes and datasets are not dropped. Abstention rate is reported next to any accuracy computed on non-abstained cases. Interval coverage is reported with interval width.
