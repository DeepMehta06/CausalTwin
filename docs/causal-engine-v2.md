# Causal Engine V2: external generalization study

> **Branch note.** The V2 source modules (`backend/causaltwin/discovery_v2.py`, `scm_v2.py`, `effects_v2.py`) and `backend/tests/test_engine_v2.py` are on branch `feature/causal-engine-v2` and are deliberately not on `main`. The results, configurations, runners and raw artifacts are here; to rerun V2 check out that branch. Links below to those source files resolve there.

Status: **experimental, opt-in, not wired into production.** V1 (tag `v1.0-stable`) remains the production engine. V2 lives in new modules and in `external_validation/v2/`; no V1 file, API contract, frontend component, seed file or Docker setting was changed.

Contents: [evidence status](#evidence-status) · [root-cause audit](#root-cause-audit) · [what V2 changes](#what-v2-changes) · [results](#results) · [ablations](#ablations) · [original simulator regression](#original-simulator-regression) · [runtime and memory](#runtime-and-memory) · [targets versus outcome](#targets-versus-outcome) · [integration decision](#integration-decision) · [limitations](#limitations) · [reproduction](#reproduction)

## Evidence status

Everything V1 was measured on (900 DoTime episodes `orig`, CIPCaD TE and UF, CausalTime) had already been inspected while diagnosing V1, so it is development evidence. Protocol, written before any V2 result: [`external_validation/v2/PROTOCOL_V2.md`](../external_validation/v2/PROTOCOL_V2.md).

| Benchmark | Role | Notes |
|---|---|---|
| DoTime `dev` (episodes 100–159 of each of 9 structures, 540 episodes) | all V2 selection | discovery settings, SCM library, interval scale, abstention thresholds chosen here only |
| DoTime sealed test (episodes 600–699, 900 episodes) | **final evaluation** | not read before the freeze; configuration and hashes in `external_validation/v2/frozen_config_v2.json` |
| CIPCaD TE, UF | exploratory | one dataset each; no untouched data exists; V2 settings were not selected on them |
| CausalTime | exploratory | same; hard 600 s per job |
| Original simulator | regression check | production training protocol; used to decide integration, not to tune V2 |

`frozen_config_v2.json` holds the pre-test hashes plus a `post_test_edits` record: after the sealed test, `max_contemp` was added to `discovery_v2.py` and the presets were set to the dev-selected values. The sealed DoTime run used `configs_v2.py` with `max_contemp=None` and never read the presets, so the sealed result is unaffected.

## Root-cause audit

Per-episode and per-structure diagnostics: `external_validation/results/v2/audit_cipcad.json`, `external_validation/results/audit_dotime.json`.

DoTime (V1):

- 74% of true edges are contemporaneous (lag 0) and 89% of queries have offset 0, yet V1 only built SCM parents from lagged edges and dropped every lag-0 edge. Ground truth had effects V1 could not represent.
- PCMCI+ leaves many lag-0 edges unoriented. V1 discarded them instead of keeping the uncertainty.
- `alpha=0.01` is conservative at T=200: precision 0.80, recall 0.24.
- Maximum true lag is 1, but V1 used `tau_max=3`, adding spurious high-lag edges.
- Intervals were too narrow (coverage 0.836 at nominal 0.90).
- The linear SCM was not the bottleneck: on dev, linear, ridge, elastic net, spline-additive and boosted mechanisms were within noise of each other.

CIPCaD:

- UF's apparent gains by density are artifacts: the complete-graph skeleton F1 is 0.76 (UFIMD 0.89), so any dense estimator scores high on skeleton and directed F1.
- TE directed recovery is low for all methods, and PCMCI+ is not worse than Granger there. Sampling interval, nonstationarity and hidden confounding are not separable with one dataset, so no cause is claimed.

CausalTime:

- Unrestricted PCMCI+ is intractable because of conditioning-set size, not because of `max_conds_dim`: contemporaneous candidate screening kept 615 of 780 pairs, and lagged parent sets grew large (`external_validation/v2/profile_pcmci.py`, `results/v2/profile_pcmci.jsonl`).

## What V2 changes

| Component | File | Change |
|---|---|---|
| Discovery | `backend/causaltwin/discovery_v2.py` | modes `v1`, `bounded` PCMCI+ (`max_conds_dim`), `hybrid` (Lasso screening to PCMCI+), `sparse_var`, `granger` (multivariate Wald/F), optional `lpcmci` (≤8 variables); adaptive `tau_max` by pooled VAR BIC; `max_parents` and `max_contemp` degree budgets; stacked masked segments (~2.5× faster than multi-dataset mode); presets `precision`, `balanced`, `scalable`. Screening never touches ground truth. |
| SCM | `backend/causaltwin/scm_v2.py` | `SCMv2(SCM)`: per-node linear, ridge, elastic net, quadratic (GAM and boosting available, opt-in), chosen by expanding-window blocked validation with a one-standard-error rule; row-wise residual resampling. |
| Effects | `backend/causaltwin/effects_v2.py` | ensemble over acyclic orientations of unoriented lag-0 edges with no new collider (max 6 graphs); block-bootstrap refits; abduction-action-prediction counterfactuals; **abstains** when the sign disagrees across graphs/refits or the effect is small against residual scale. |
| Calibration | `external_validation/v2/calibrate_v2.py` | scalar interval scale (κ=1.1735) and counterfactual half-width fitted on dev only. |

Ambiguous contemporaneous edges are never forced into one DAG.

## Results

### DoTime sealed test (900 episodes, 95% bootstrap intervals in `results/v2/summary_dotime_test_cal_v1_v1_tauauto_n11.json`)

| Method | Lag P | Lag R | Lag F1 | Int. RMSE | Direction acc. | 90% coverage | Median width | CF RMSE |
|---|---|---|---|---|---|---|---|---|
| V1 | 0.801 | 0.242 | 0.372 | 0.484 | 0.593 | 0.836 | 1.04 | 0.361 |
| V2 (candidate) | 0.656 | 0.376 | 0.478 | 0.427 | 0.703 | 0.908 | 1.24 | 0.320 |
| NaiveOLS | – | – | – | 0.532 | 0.770 | – | – | – |
| VAR-OLS | – | – | – | 0.652 | 0.565 | – | – | – |
| AR(1) | – | – | – | 0.676 | 0.536 | – | – | – |

- V2 vs V1: RMSE −0.057 (95% CI −0.101 to −0.016), direction accuracy +0.110 (0.073 to 0.155), paired (`results/v2/paired_test.json`).
- V2 vs NaiveOLS: RMSE −0.105 (−0.151 to −0.063), but direction accuracy −0.066 (−0.107 to −0.022). **V2 is still worse than NaiveOLS at the sign of the effect.**
- With abstention, direction accuracy on answered queries is 0.77 at 74% answered (counterfactual: 0.98 at 41% answered). Accuracy with abstention is not comparable to full-coverage accuracy and is reported with its answer rate.
- Intervals reach 90.8% coverage at +19% median width (not by inflating them arbitrarily: κ was fit on dev).
- By structure (`paired_test.json`): V2 improves on back-door, bi-variate, bow-graph and instrumental-variable, is mixed on mediator and confounder-mediator (direction up, RMSE flat or slightly worse), and does not help front-door (direction accuracy 0.44 vs NaiveOLS 0.62). Bow-graph and instrumental-variable remain below NaiveOLS on direction (0.64 vs 0.81, 0.70 vs 0.81). Observed/unobserved-confounder structures have no scored effects.

### CIPCaD (exploratory; full data; ground truth TE, UF, UFIMD)

| Run | TE dir. F1 | UF dir. F1 | UFIMD dir. F1 | wall time |
|---|---|---|---|---|
| V1 PCMCI+ | 0.13 | 0.13 | 0.18 | not re-timed |
| V2 selected (α=0.10 bounded) | 0.117 | timeout (900 s) | – | 39 s TE |
| V2 precision (α=0.01, mcd 4) | 0.125 | 0.089 | 0.198 | 10 s TE, 92 s UF |
| V2 scalable (hybrid) | 0.076 | 0.120 | 0.240 | 21 s TE, 490 s UF |
| V2 selected, differenced | 0.082 | 0.277 | 0.463 | 35 s TE, 619 s UF |
| Multivariate Granger | 0.122 | 0.284 | 0.443 | 0.1 s |
| Sparse VAR | 0.072 | 0.492 | 0.629 | 0.3–1.3 s |
| Granger (V1 baseline, Bonferroni) | 0.04 | 0.29 | 0.43 | – |

Reading:

- **No TE improvement.** The best V2 TE directed F1 is 0.125, below V1's 0.13 and the 0.13 target. The only TE benefit is speed.
- **UF**: V2 only reaches Granger's level (0.277 vs 0.284) with differencing. This is a data-preprocessing choice made after seeing UF, so it is exploratory and not evidence of an algorithmic gain.
- **Sparse VAR's UF "F1" 0.49 is a density artifact**: 242 estimated edges, skeleton F1 0.761 against a complete-graph skeleton F1 of 0.76.
- Unbounded α=0.10 times out on UF.

### CausalTime (exploratory; hard 600 s per job; one worker)

Five-fold subsets (`fold0–fold4`) and the full data; table in `results/v2/causaltime_v2_summary.md`, per-job records in `results/v2/causaltime_v2.jsonl`. Orientation is ambiguous in the benchmark so both readings are recorded; they agree to within ±0.02 AUROC.

Hybrid PCMCI+ (`scalable`: α 0.05, `max_parents` 4, `max_contemp` 3, `max_conds_dim` 2):

| Dataset | Folds finished | AUROC (mean) | AUPRC (mean) | Directed P / R | Full-data run |
|---|---|---|---|---|---|
| medical | 5/5, 129 s avg | 0.564 | 0.400 | 0.63 / 0.07 | **timeout** (600 s) |
| traffic | 5/5, 63 s avg | 0.495 | 0.202 | 0.23 / 0.05 | 322 s: AUROC 0.490, AUPRC 0.196 |
| pm25 | 5/5, 123 s avg | 0.604 | 0.405 | 0.59 / 0.08 | **timeout** (600 s) |

Full-data comparison of the other V2 modes (single run each):

| Dataset | Sparse VAR AUROC / AUPRC | Multivariate Granger AUROC / AUPRC | V1 baselines (all 480 samples) Granger / lagged correlation |
|---|---|---|---|
| medical | 0.665 / 0.496 | 0.600 / 0.434 | 0.716 / 0.596 ; 0.904 / 0.888 |
| traffic | 0.572 / 0.240 | 0.561 / 0.221 | 0.605 / 0.247 ; 0.524 / 0.178 |
| pm25 | 0.695 / 0.514 | 0.608 / 0.452 | see `docs/external-validation.md` |

Prevalence (random AUPRC), derived from the scored N×N block (N = channels/2): medical 0.33, traffic 0.16, pm25 0.25.

Reading:

- The hybrid bounded PCMCI+ now runs inside the budget on folds but with **high precision, very low recall** (it recovers 4–8% of true edges), so its ranking quality is only slightly above chance on traffic (AUROC 0.49–0.50) and modest on medical and PM2.5. It did not complete full-data runs on two of the three datasets.
- **No V2 mode beats V1's lagged-correlation baseline on medical** (0.665 vs 0.904 AUROC) or V1's Granger baseline (0.716). The table is not a like-for-like protocol: V2 numbers are per-fold or per-full-run in the masked 2N-channel format, V1's are over all 480 samples. The comparison still shows that V2 gives no demonstrated CausalTime gain.
- Sparse VAR's directed F1 on CausalTime (0.28–0.54) comes with 3–5× more estimated edges than true edges; use AUROC/AUPRC, not F1.
- "Meaningful discovery within a predefined CPU budget" is **not** achieved by the PCMCI+ variants on CausalTime. The ranking-oriented sparse VAR is cheap and modestly informative, but not better than simple lagged correlation on medical.

## Ablations

DoTime dev (540 episodes); `bounded_a01` equals `v1_tauauto` exactly (bounding at α=0.01 changes nothing).

| Config | Lag F1 | Dir. F1 | Int. RMSE | Dir. acc. | CF RMSE |
|---|---|---|---|---|---|
| V1 | 0.361 | 0.401 | 0.528 | 0.604 | 0.406 |
| V1 + adaptive lag | 0.375 | 0.406 | 0.529 | 0.609 | 0.406 |
| bounded PCMCI+ α=0.05 | 0.435 | 0.485 | 0.536 | 0.609 | 0.410 |
| bounded PCMCI+ α=0.10 | 0.454 | 0.522 | 0.486 | 0.644 | 0.367 |
| hybrid screening, α=0.05 | 0.435 | 0.485 | 0.526 | 0.609 | 0.396 |
| sparse VAR | 0.191 | 0.499 | 0.596 | 0.515 | 0.498 |
| multivariate Granger | 0.191 | 0.334 | 0.597 | 0.505 | 0.499 |
| SCMv2 on V1 discovery | 0.361 | 0.401 | 0.497 | 0.678 | 0.381 |
| SCMv2 + bounded α=0.10 (uncalibrated) | 0.454 | 0.522 | 0.453 | 0.708 | 0.350 |
| SCMv2 + hybrid | 0.435 | 0.485 | 0.500 | 0.683 | 0.388 |
| SCMv2, linear only | 0.435 | 0.485 | 0.493 | 0.698 | 0.364 |
| SCMv2, GAM | 0.435 | 0.485 | 0.504 | 0.673 | 0.380 |
| SCMv2, boosting | 0.435 | 0.485 | 0.493 | 0.693 | 0.370 |
| SCMv2, no graph ensemble | 0.435 | 0.485 | 0.521 | 0.713 | 0.445 |
| V2 combined and calibrated | 0.454 | 0.522 | 0.453 | 0.708 | 0.350 |

Sealed test chain (V1 → adaptive lag → bounded α=0.10 → SCMv2 on V1 graph → combined): lag F1 0.372 → 0.377 → 0.478 → 0.372 → 0.478; interval RMSE 0.484 → 0.487 → 0.436 → 0.450 → 0.427.

What this shows:

- The discovery gain comes from the higher α, not from the hybrid screening (identical to bounded α=0.05 at these sizes).
- The intervention gain comes from both: graph discovery (RMSE 0.484 → 0.436) and the SCM/ensemble layer (0.484 → 0.450); combined 0.427.
- The mechanism library adds little on DoTime; linear alone is within noise of the selected mix. DoTime's mechanisms are largely linear, so this says nothing about nonlinear benchmarks.
- Dropping the graph ensemble raises counterfactual RMSE from 0.350 to 0.445.

## Original simulator regression

Production training data (`training_dataset(sim, 3000, 11)`, 17 variables, 41 true edges), production graph scorer, held-out one-step forecasts, SCM failure-probability quality on 120 random states. Script: `external_validation/v2/regress_simulator.py`; raw: `results/v2/regress_simulator.json`.

| Variant | τ | P | R | F1 | SHD | wall s | SCM Brier | SCM AUROC |
|---|---|---|---|---|---|---|---|---|
| **V1 default** | 3 | 0.932 | 1.000 | **0.965** | 3 | 14 | **0.147** | 0.844 |
| V2 bounded α=0.01 mcd 4 (auto τ) | 1 | 1.000 | 0.951 | 0.975 | 2 | 5 | 0.157 | 0.839 |
| V2 bounded α=0.01, τ=3 | 3 | 0.820 | 1.000 | 0.901 | 9 | 12 | 0.150 | 0.844 |
| V2 bounded α=0.05 | 1 | 0.848 | 0.951 | 0.897 | 9 | 8 | 0.157 | 0.839 |
| V2 bounded α=0.10 (balanced) | 1 | 0.709 | 0.951 | 0.812 | 18 | 17 | 0.160 | 0.833 |
| V2 hybrid (scalable) | 1 | 0.925 | 0.902 | 0.914 | 7 | 2 | 0.168 | 0.831 |
| V2 multivariate Granger | 1 | 0.907 | 0.951 | 0.929 | 6 | 0.1 | 0.148 | 0.850 |
| V2 sparse VAR | 1 | 0.342 | 0.951 | 0.503 | 77 | 0.1 | 0.151 | 0.841 |

- V1's unbounded conditioning is better on the simulator than V2's bounded settings at equal τ and α (F1 0.965 vs 0.901): bounded search loses precision. The simulator is small enough for V1's full search (14 s).
- Adaptive τ chose 1, but the simulator has true lags up to 3, so the V2 graphs miss lag-2 and lag-3 edges and the SCM's Brier worsens (0.147 → 0.157).
- The dev-selected V2 default (α=0.10) regresses on the simulator (F1 0.965 → 0.812, SHD 3 → 18). The same setting was the best on DoTime. Optimal α is dataset dependent; V2 settings were not tuned on the simulator.
- `SCMv2` and V1 SCM give identical one-step errors and Brier when fed the same lagged parents; the SCM library selected the same quadratic mechanism family.
- Backend test suite (49 existing tests, plus 3 new V2 tests in `backend/tests/test_engine_v2.py`) passes on this branch with V2 present but not wired in (`shap==0.51.0` had to be installed in the validation venv; it is a pinned production requirement that venv lacked).

## Runtime and memory

Single worker, BLAS/OpenMP/Numba threads pinned to 1. Peak working set from `psutil`.

| Workload | Variant | Wall time | Peak memory |
|---|---|---|---|
| DoTime episode (T=200, 2–4 variables) discovery | V1 / V2 | 10–20 ms | – |
| DoTime episode full V2 prediction (SCM ensemble, 8 refits) | V2 | ≈0.30 s mean | – |
| Simulator (17 variables, 6000 rows) | V1 / V2 bounded / V2 hybrid | 14 s / 5–17 s / 2 s | 205–224 MB |
| CIPCaD TE | V2 precision / selected | 10 s / 39 s | 190–241 MB |
| CIPCaD UF | V2 precision / scalable / differenced | 92 s / 490 s / 619 s | 206–263 MB |
| CausalTime fold (40–72 channels) | hybrid scalable | 42–381 s (median ≈85 s) | ≤537 MB |
| CausalTime fold | sparse VAR / Granger | 1–4 s / <1 s | 156–190 MB |
| CausalTime full | hybrid scalable | 322 s (traffic); **timeout 600 s** (medical, pm25) | ≤274 MB |
| CausalTime full | sparse VAR / Granger | 4–70 s / 0.4–4 s | ≤291 MB |

## Targets versus outcome

| Target | Outcome |
|---|---|
| DoTime lag F1 > 0.35 | met on sealed test: 0.478 |
| DoTime recall > 0.23 | met: 0.376 (precision fell 0.80 → 0.66) |
| Direction accuracy approach/exceed NaiveOLS | **not met**: 0.703 vs 0.770 (0.77 on the 74% of queries answered) |
| Interval RMSE < 0.46 | met: 0.427 |
| Coverage nearer 90% without useless widths | met: 0.908, +19% width |
| TE directed F1 > 0.13 | **not met**: 0.117–0.125 |
| UF match/exceed Granger | **not met** without post-hoc differencing; with it, comparable (0.277 vs 0.284); exploratory |
| CausalTime meaningful discovery within CPU budget | **not met**: hybrid PCMCI+ finishes folds but recovers ≤8% of true edges and times out on 2/3 full datasets |

## Integration decision

**V1 stays the production engine.** V2 is shipped as an optional library (`discovery_v2`, `scm_v2`, `effects_v2`) with its evaluation assets, not as the default.

Reasons:

- Meaningful gains are confirmed on one benchmark family (DoTime sealed test) and only for intervention RMSE, direction accuracy against V1 and interval coverage.
- The original simulator, the system that the product demonstrates, regresses on graph quality with the dev-selected V2 default (F1 0.965 → 0.812) and on forecasting Brier with adaptive τ.
- V2 shows no gain on TE, UF (without post-hoc preprocessing) or CausalTime.
- Submission stability takes priority; the 49 existing backend tests pass unchanged.

A reasonable future path is a per-dataset preset choice (V1-style unbounded search on small systems with known lag structure, V2 `precision`/`balanced` only after validation on the target domain), not a global switch.

## Limitations

- Sealed-test gains are on DoTime only; each episode has its own small SCM (2–4 variables, T=200) and mostly linear mechanisms.
- Direction accuracy remains below NaiveOLS; abstention improves answered-query accuracy but reduces coverage of queries.
- Interval scale and abstention thresholds are fit on dev DoTime and may not transfer to other noise regimes (the CIPCaD and CausalTime runs do not use them).
- Not evaluated: regime-specific fitting or noise modelling; α=0.025; τ_max 8; LPCMCI on small DoTime structures (the implementation exists, restricted to ≤8 variables, but was not run); nonlinear conditional-independence tests (CMIknn, GPDC).
- CausalTime and CIPCaD each give one dataset per setting; there is no held-out replicate, so their differences are exploratory and carry no confidence intervals.
- V1 vs V2 on CausalTime is not paired: V1 timed out on every PCMCI+ job; the V1 numbers quoted are its Granger and correlation baselines on a different aggregation.
- The optimizer was not evaluated on any external benchmark because none provides controllable variables, costs, bounds and targets.
- The simulator regression compares presets as given; α and τ were not re-tuned there, so it measures transfer, not best achievable V2 performance.

## Reproduction

Environment: `external_validation/.venv` (tigramite 5.2.10.1, `dotime`, shap 0.51.0); `DOTIME_CACHE=external_validation/data/dotime_cache`. One worker; set `OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=1`.

```powershell
cd external_validation
.venv\Scripts\python.exe v2\run_dotime_v2.py dev v2_candidate
.venv\Scripts\python.exe v2\analyze_dotime_v2.py test v1 v1_tauauto bounded_a10 scmv2_v1disc v2_candidate base_NaiveOLS --cal=v2/calibration_v2.json
.venv\Scripts\python.exe v2\regress_simulator.py
.venv\Scripts\python.exe v2\run_cipcad_v2.py
.venv\Scripts\python.exe v2\run_causaltime_v2.py fold0
.venv\Scripts\python.exe v2\analyze_causaltime_v2.py
```

Raw artifacts: `external_validation/results/v2/` (per-episode JSONL, job records, `.npz` score matrices, logs). V1 study and artifacts: [`docs/external-validation.md`](external-validation.md) and `external_validation/results/`.
