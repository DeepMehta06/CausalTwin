# External validation of CausalTwin V1

This document records the independent external validation of the **V1 engine** (git tag `v1.0-stable`). Everything here was produced by the code in `external_validation/`. The raw outputs, the frozen configuration and the failed (timed-out) runs are kept in the repository.

**Status of the evidence.** These benchmark results have been inspected during V2 development. They are therefore **development evidence**, not untouched final test results. V2 claims will be made only on fresh held-out episodes, seeds or datasets (see `docs/causal-engine-v2.md`).

## What was validated and what was not

| Component | Validated externally? | How |
|---|---|---|
| PCMCI+ discovery (frozen, `tau_max=3`, `alpha=0.01`, ParCorr) | Yes | CIPCaD-Bench (Tennessee Eastman, Ultra-Processed Food), DoTime lag-resolved edges; CausalTime attempted |
| SCM `do()` and counterfactuals | Yes, DoTime only | 900 episodes with exact interventional and counterfactual targets |
| Min-intervention optimizer | **No** | No benchmark provides actuatable variables with bounds, costs and a failure target; inventing them would be a different experiment |
| Risk classifier, verification engine | No | Same reason |

Discovery results are not evidence that recommendations work on a real plant.

## Protocol and integrity

- `external_validation/frozen_config.json` holds the SHA-256 of the engine modules and the frozen settings, written before any external result was computed. `external_validation/PREREGISTRATION.md` fixes datasets, ground-truth conventions, metrics and sensitivity runs in advance.
- Ground truth was read only by the scoring code. Methods saw observational arrays only. No ground-truth graph or outcome was given to fitting or recommendation code, and a planned "true-parent" ablation was abandoned for that reason.
- Sensitivity runs (`tau_max` 1 and 5, `alpha` 0.05) are reported and were not used to choose the headline.
- Deviations, all declared: (1) the UF run-to-run spread was replaced after the preregistered block subsampling degenerated (85 of 89 segments are shorter than two blocks, so every rerun used the full data); the original degenerate reruns remain in `cipcad_results.json`. (2) The CausalTime protocol was changed after the first attempt did not terminate (below).
- DoTime's own `PCMCI+` baseline is an unimplemented stub in the installed package, so it is not reported.

## Benchmarks, licences and citations

| Benchmark | Nature | Used for | Licence / citation |
|---|---|---|---|
| CIPCaD-Bench, Tennessee Eastman | process simulator with an expert graph | discovery | Menegozzo, Dall'Alba, Fiorini, "CIPCaD-Bench: Continuous Industrial Process datasets for benchmarking Causal Discovery methods", IEEE CASE 2022, doi 10.1109/CASE49997.2022.9926420, arXiv 2208.01529. The repository has **no licence file**; data are used here for research evaluation only and are not redistributed (`external_validation/data/` is git-ignored). |
| CIPCaD-Bench, Ultra-Processed Food | **real plant observations** (5-min), expert graph, outliers, latent confounders | discovery | same as above |
| DoTime `dot-Identifiability-v1` 1.2.0 | synthetic temporal SCMs with exact interventional and counterfactual targets | discovery and intervention | Thumm, Anthony, Chen, "DoTime: A Synthetic Benchmark Generator for Interventional and Counterfactual Time Series" (arXiv 10.48550/arXiv.2607.27263, per its `CITATION.cff`). Code Apache-2.0, suites CC-BY-4.0. |
| CausalTime (medical, traffic, pm25) | semi-synthetic: generative model fitted to real data, ground-truth graph by construction | discovery | Cheng et al., "CausalTime: Realistically Generated Time-series for Benchmarking of Causal Discovery", ICLR 2024. Data downloaded from the link in the authors' README; **no licence was found**. The orientation of `graph.npy` is undocumented, so both readings are reported. |
| CauseMe | n/a | not used | Data require creating an account on the platform; not permitted here. |

## Results

Generated tables (`external_validation/results/summary_tables.md`, from the raw JSON). Ground-truth conventions are in the preregistration.

### CIPCaD-Bench

**TE, ground truth `TE`** (full data)

| Method | TP | R | FP | FN | Dir. P | Dir. R | Dir. F1 | Skel. P | Skel. R | Skel. F1 | SHD |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CausalTwin (PCMCI+) | 5 | 7 | 37 | 23 | 0.10 | 0.18 | 0.13 | 0.25 | 0.46 | 0.32 | 63 |
| Correlation (Bonferroni) | 0 | 0 | 0 | 28 | n/a | 0.00 | n/a | 0.11 | 0.64 | 0.19 | 175 |
| Correlation (density-matched) | 0 | 0 | 0 | 28 | n/a | 0.00 | n/a | 0.17 | 0.32 | 0.22 | 72 |
| Lagged-regression Granger (Bonferroni) | 2 | 8 | 58 | 26 | 0.03 | 0.07 | 0.04 | 0.16 | 0.36 | 0.22 | 79 |
| Lagged-regression Granger (density-matched) | 2 | 8 | 39 | 26 | 0.04 | 0.07 | 0.05 | 0.21 | 0.36 | 0.27 | 63 |
| Random graph, same skeleton size (expected value) |  |  |  |  | 0.03 | 0.05 | n/a | 0.06 | 0.11 | 0.08 |  |

CausalTwin spread, 10 reruns on random 70% block subsamples: directed F1 mean 0.075 (min 0.000, max 0.141); skeleton F1 mean 0.329 (min 0.289, max 0.371).

Sensitivity (CausalTwin directed F1; not used to choose the headline): tau_max=1,alpha=0.01: 0.173; tau_max=5,alpha=0.01: 0.080; tau_max=3,alpha=0.05: 0.000

**UF, ground truth `UF`** (full data)

| Method | TP | R | FP | FN | Dir. P | Dir. R | Dir. F1 | Skel. P | Skel. R | Skel. F1 | SHD |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CausalTwin (PCMCI+) | 7 | 4 | 11 | 76 | 0.32 | 0.08 | 0.13 | 0.41 | 0.13 | 0.20 | 94 |
| Correlation (Bonferroni) | 0 | 0 | 0 | 83 | n/a | 0.00 | n/a | 0.60 | 0.88 | 0.71 | 132 |
| Correlation (density-matched) | 0 | 0 | 0 | 83 | n/a | 0.00 | n/a | 0.74 | 0.24 | 0.36 | 90 |
| Lagged-regression Granger (Bonferroni) | 23 | 23 | 28 | 60 | 0.31 | 0.28 | 0.29 | 0.65 | 0.43 | 0.52 | 89 |
| Lagged-regression Granger (density-matched) | 5 | 7 | 10 | 78 | 0.23 | 0.06 | 0.10 | 0.61 | 0.13 | 0.22 | 86 |
| Random graph, same skeleton size (expected value) |  |  |  |  | 0.31 | 0.08 | n/a | 0.61 | 0.20 | 0.30 |  |

CausalTwin spread, 10 reruns on random 70% subsets of segments (post-hoc procedure): directed F1 mean 0.105 (min 0.075, max 0.140); skeleton F1 mean 0.187 (min 0.147, max 0.248).

Sensitivity (CausalTwin directed F1; not used to choose the headline): tau_max=1,alpha=0.01: 0.132; tau_max=5,alpha=0.01: 0.076; tau_max=3,alpha=0.05: 0.142

**UF, ground truth `UFIMD`** (full data)

| Method | TP | R | FP | FN | Dir. P | Dir. R | Dir. F1 | Skel. P | Skel. R | Skel. F1 | SHD |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CausalTwin (PCMCI+) | 14 | 4 | 4 | 119 | 0.64 | 0.11 | 0.18 | 0.81 | 0.20 | 0.33 | 102 |
| Correlation (Bonferroni) | 0 | 0 | 0 | 133 | n/a | 0.00 | n/a | 0.79 | 0.89 | 0.83 | 134 |
| Correlation (density-matched) | 0 | 0 | 0 | 133 | n/a | 0.00 | n/a | 1.00 | 0.25 | 0.40 | 108 |
| Lagged-regression Granger (Bonferroni) | 44 | 23 | 7 | 89 | 0.59 | 0.33 | 0.43 | 0.91 | 0.46 | 0.61 | 86 |
| Lagged-regression Granger (density-matched) | 13 | 7 | 2 | 120 | 0.59 | 0.10 | 0.17 | 0.89 | 0.15 | 0.25 | 101 |
| Random graph, same skeleton size (expected value) |  |  |  |  | 0.49 | 0.08 | n/a | 0.79 | 0.20 | 0.32 |  |

CausalTwin spread, 10 reruns on random 70% subsets of segments (post-hoc procedure): directed F1 mean 0.191 (min 0.145, max 0.245); skeleton F1 mean 0.328 (min 0.260, max 0.374).

Sensitivity (CausalTwin directed F1; not used to choose the headline): tau_max=1,alpha=0.01: 0.304; tau_max=5,alpha=0.01: 0.142; tau_max=3,alpha=0.05: 0.209

### CausalTime

**Graph read as `H[i,j]=i->j`: AUROC / AUPRC on all 480 samples** (PCMCI+ cell shows `timeout` where the run did not finish within 3000 s)

| Dataset | Config | PCMCI+ | Granger | Lagged corr. | Random (AUROC / AUPRC) |
|---|---|---|---|---|---|
| medical | frozen | not finished | 0.716 / 0.596 | 0.904 / 0.888 | 0.50 / 0.350 |
| medical | tau1 | not finished | 0.674 / 0.586 | 0.904 / 0.888 | 0.50 / 0.350 |
| medical | targets_tau3 | not finished | 0.707 / 0.596 | 0.904 / 0.888 | 0.50 / 0.350 |
| traffic | frozen | not finished | 0.605 / 0.247 | 0.524 / 0.178 | 0.50 / 0.163 |
| traffic | tau1 | not finished | 0.568 / 0.205 | 0.524 / 0.178 | 0.50 / 0.163 |
| traffic | targets_tau3 | not finished | 0.583 / 0.228 | 0.524 / 0.178 | 0.50 / 0.163 |
| pm25 | frozen | not finished | 0.608 / 0.374 | 0.969 / 0.916 | 0.50 / 0.252 |
| pm25 | tau1 | not finished | 0.580 / 0.352 | 0.969 / 0.916 | 0.50 / 0.252 |
| pm25 | targets_tau3 | not finished | 0.636 / 0.402 | 0.969 / 0.916 | 0.50 / 0.252 |

**Graph read as `transposed`: AUROC / AUPRC on all 480 samples** (PCMCI+ cell shows `timeout` where the run did not finish within 3000 s)

| Dataset | Config | PCMCI+ | Granger | Lagged corr. | Random (AUROC / AUPRC) |
|---|---|---|---|---|---|
| medical | frozen | not finished | 0.690 / 0.574 | 0.904 / 0.888 | 0.50 / 0.350 |
| medical | tau1 | not finished | 0.658 / 0.561 | 0.904 / 0.888 | 0.50 / 0.350 |
| medical | targets_tau3 | not finished | 0.694 / 0.585 | 0.904 / 0.888 | 0.50 / 0.350 |
| traffic | frozen | not finished | 0.605 / 0.247 | 0.524 / 0.178 | 0.50 / 0.163 |
| traffic | tau1 | not finished | 0.568 / 0.205 | 0.524 / 0.178 | 0.50 / 0.163 |
| traffic | targets_tau3 | not finished | 0.583 / 0.228 | 0.524 / 0.178 | 0.50 / 0.163 |
| pm25 | frozen | not finished | 0.608 / 0.374 | 0.969 / 0.916 | 0.50 / 0.252 |
| pm25 | tau1 | not finished | 0.580 / 0.352 | 0.969 / 0.916 | 0.50 / 0.252 |
| pm25 | targets_tau3 | not finished | 0.636 / 0.402 | 0.969 / 0.916 | 0.50 / 0.252 |

**Fold spread** (AUROC mean, min to max over the 5 folds of 96 samples that finished; graph read as `H[i,j]=i->j`)

| Dataset | Config | PCMCI+ | Granger | Lagged corr. |
|---|---|---|---|---|
| medical | frozen | 0/5 finished | 0.676 (0.618 to 0.692), 5/5 finished | 0.899 (0.875 to 0.927), 5/5 finished |
| medical | tau1 | 0/5 finished | 0.626 (0.596 to 0.644), 5/5 finished | 0.898 (0.875 to 0.927), 5/5 finished |
| medical | targets_tau3 | 0/5 finished | 0.665 (0.644 to 0.692), 5/5 finished | 0.899 (0.875 to 0.927), 5/5 finished |
| traffic | frozen | 0/5 finished | 0.504 (0.460 to 0.569), 5/5 finished | 0.528 (0.500 to 0.545), 5/5 finished |
| traffic | tau1 | 0/5 finished | 0.499 (0.482 to 0.520), 5/5 finished | 0.529 (0.501 to 0.546), 5/5 finished |
| traffic | targets_tau3 | 0/5 finished | 0.498 (0.451 to 0.547), 5/5 finished | 0.528 (0.500 to 0.545), 5/5 finished |
| pm25 | frozen | 0/5 finished | 0.575 (0.481 to 0.674), 5/5 finished | 0.949 (0.911 to 0.972), 5/5 finished |
| pm25 | tau1 | 0/5 finished | 0.557 (0.523 to 0.582), 5/5 finished | 0.949 (0.911 to 0.972), 5/5 finished |
| pm25 | targets_tau3 | 0/5 finished | 0.572 (0.481 to 0.671), 5/5 finished | 0.949 (0.911 to 0.972), 5/5 finished |

### DoTime

**Discovery, pooled over 900 episodes** (95% bootstrap interval over episodes)

| Method | Level | Precision | Recall | F1 |
|---|---|---|---|---|
| CausalTwin PCMCI+ | lag-resolved edge | 0.79 [0.75, 0.82] | 0.23 [0.21, 0.25] | 0.35 [0.33, 0.38] |
| Lagged-regression Granger | lag-resolved edge | 0.71 [0.65, 0.76] | 0.10 [0.09, 0.11] | 0.18 [0.16, 0.20] |
| CausalTwin PCMCI+ | directed pair (lags collapsed) | 0.86 [0.82, 0.89] | 0.27 [0.25, 0.29] | 0.41 [0.38, 0.43] |
| Lagged-regression Granger | directed pair (lags collapsed) | 0.93 [0.90, 0.96] | 0.15 [0.14, 0.17] | 0.26 [0.24, 0.28] |
| CausalTwin PCMCI+ | skeleton | 0.95 [0.94, 0.96] | 0.54 [0.51, 0.56] | 0.69 [0.67, 0.71] |
| Lagged-regression Granger | skeleton | 0.94 [0.92, 0.97] | 0.15 [0.14, 0.17] | 0.26 [0.24, 0.29] |
| Correlation (skeleton only) | skeleton | 0.91 [0.90, 0.93] | 0.42 [0.39, 0.44] | 0.57 [0.55, 0.59] |

Among correctly found directed pairs, the exact lag set matched in 72% (PCMCI+) and 44% (Granger) of cases. Mean PCMCI+ runtime per episode: 0.1 s.

**Intervention, pooled over 900 episodes** (RMSE of the predicted post-intervention level; effect direction on the 313 episodes with |true effect| >= 0.1)

| Method | RMSE | Effect MAE | Effect-direction acc. | Nonzero effect predicted | Acc. when nonzero | 90% interval coverage |
|---|---|---|---|---|---|---|
| CausalTwin frozen, interventional | 0.530 [0.482, 0.581] | 0.573 [0.520, 0.631] | 0.53 [0.48, 0.59] | 1.00 | 0.53 | 0.80 [0.77, 0.83] |
| CausalTwin frozen, counterfactual | 0.441 [0.376, 0.510] | 0.538 [0.482, 0.599] | 0.10 [0.06, 0.13] | 0.01 | 1.00 | - |
| CausalTwin lag-0 SCM, interventional | 0.461 [0.429, 0.495] | 0.484 [0.439, 0.530] | 0.60 [0.55, 0.66] | 1.00 | 0.60 | 0.81 [0.78, 0.84] |
| CausalTwin lag-0 SCM, counterfactual | 0.363 [0.310, 0.424] | 0.409 [0.368, 0.451] | 0.27 [0.22, 0.32] | 0.20 | 0.98 | - |
| Zero | 0.677 [0.621, 0.730] | 0.688 [0.622, 0.758] | 0.53 [0.48, 0.59] | 1.00 | 0.53 | - |
| Mean | 0.567 [0.518, 0.620] | 0.593 [0.537, 0.653] | 0.56 [0.50, 0.61] | 1.00 | 0.56 | - |
| AR1 | 0.647 [0.596, 0.702] | 0.639 [0.579, 0.703] | 0.58 [0.53, 0.64] | 1.00 | 0.58 | - |
| VAR-OLS | 0.632 [0.562, 0.715] | 0.633 [0.565, 0.704] | 0.54 [0.49, 0.60] | 1.00 | 0.54 | - |
| NaiveOLS | 0.542 [0.502, 0.581] | 0.474 [0.427, 0.520] | 0.80 [0.75, 0.84] | 1.00 | 0.80 | - |
| Oracle | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 1.00 [1.00, 1.00] | 1.00 | 1.00 | - |

**Per structure, RMSE** (frozen interventional / lag-0 interventional / lag-0 counterfactual / Mean / NaiveOLS)

| Structure | n | Frozen int. | Lag-0 int. | Lag-0 CF | Mean | NaiveOLS |
|---|---|---|---|---|---|---|
| back_door | 100 | 0.765 | 0.665 | 0.516 | 0.769 | 0.546 |
| bi_variate | 100 | 0.690 | 0.509 | 0.453 | 0.732 | 0.565 |
| bow_graph | 100 | 0.547 | 0.491 | 0.398 | 0.559 | 0.569 |
| confounder_mediator | 100 | 0.312 | 0.304 | 0.134 | 0.374 | 0.609 |
| front_door | 100 | 0.352 | 0.364 | 0.381 | 0.475 | 0.566 |
| instrumental_variable | 100 | 0.761 | 0.615 | 0.603 | 0.770 | 0.583 |
| mediator | 100 | 0.348 | 0.341 | 0.149 | 0.413 | 0.442 |
| observed_confounder | 100 | 0.340 | 0.340 | 0.000 | 0.394 | 0.503 |
| unobserved_confounder | 100 | 0.365 | 0.372 | 0.090 | 0.409 | 0.472 |

Figures: `external_validation/figures/fig1_cipcad_discovery.png`, `fig2_causaltime_auroc.png`, `fig3_dotime_discovery.png`, `fig4_dotime_intervention.png`.

## CausalTime: what happened

The first attempt (frozen PCMCI+, all 2N channels, 480 samples) ran about 2 h 25 min on one core per process without finishing the first dataset (`results/causaltime_aborted_first_attempt.log`). Probes: Tennessee Eastman (31 variables, 1,499 rows) takes 44 s; medical on 8 samples had not finished after 9 min.

The second attempt ran each PCMCI+ evaluation as its own process with a 3,000 s budget, over three configurations (frozen `tau_max=3`; `tau_max=1`; post-hoc target-channels-only). **All 20 jobs that ran timed out** (9 full-data, 9 fold 0, 2 fold 1). The remaining 34 were never attempted because the run was stopped after the user's machine overheated; the per-job JSON records are in `results/causaltime_jobs/` and unattempted jobs show as `missing`. The PCMCI+ cells in the CausalTime tables therefore mean "no result", not a low score. Granger and lagged correlation are computed for every configuration and fold.

Reading: the frozen PCMCI+ does not finish within 50 min on these dense 40 to 72 variable systems, so V1 has no CausalTime discovery result. The baselines are weak to moderate, except lagged correlation on medical (0.90) and pm25 (0.97), which is a strong baseline for this generator; traffic is near chance for every method.

## Honest reading of the V1 results

- **DoTime (synthetic):** a conservative, precise edge finder (lag-resolved precision 0.79, recall 0.23, F1 0.35) that beats Granger but misses about half the adjacencies, mostly same-step effects the lagged-only SCM cannot represent. Intervention level error is below the Mean baseline only with the lag-0 variant. Effect-direction accuracy is below NaiveOLS and 90% intervals cover about 80%. The counterfactual direction metric is dominated by exact-zero predicted effects (no link found).
- **Tennessee Eastman (simulator):** best skeleton F1 of the compared methods (0.32), but orientation is mostly wrong or missing (directed F1 0.13).
- **Ultra-Processed Food (real plant):** V1 is precise but sparse and is **beaten by Granger** on directed F1 (0.13 vs 0.29 on UF, 0.18 vs 0.43 on UFIMD) and by correlation on skeleton F1. On the UF graph its skeleton F1 is below the expected value of a random graph of the same size.
- **CausalTime:** no PCMCI+ result.

These results do not support a claim that V1 generalises beyond its own simulator. Remaining limitations: the benchmark reference graphs are not lag-resolved; no benchmark could evaluate the optimizer; the Granger and correlation baselines are the author's implementations (documented in `scripts/common.py`).

## Reproduction

```powershell
cd external_validation
python -m venv .venv --system-site-packages
.venv\Scripts\python -m pip install tigramite==5.2.10.1 huggingface_hub
.venv\Scripts\python -m pip install -e data\dotime --no-deps
.venv\Scripts\python -m pip install -U pyarrow
git clone https://github.com/giovanniMen/CPCaD-Bench data\cipcad
git clone https://github.com/thummd/dotime data\dotime
$env:DOTIME_CACHE = "$PWD\data\dotime_cache"
.venv\Scripts\python scripts\run_cipcad.py
.venv\Scripts\python scripts\run_cipcad_uf_reruns.py
$env:DOTIME_PER_STRUCT = "100"; .venv\Scripts\python scripts\run_dotime.py
.venv\Scripts\python scripts\analyze_dotime.py
.venv\Scripts\python scripts\run_causaltime.py          # CT_BUDGET_S, CT_WORKERS control the budget; use CT_WORKERS=1 on a laptop
.venv\Scripts\python scripts\make_figures.py cipcad causaltime dotime
.venv\Scripts\python scripts\build_summary.py
```

The full V1 run took several hours on many cores; the CausalTime step is the expensive one and was not completed.
