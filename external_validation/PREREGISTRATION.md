# External validation: protocol fixed before any external result was computed

Written after inspecting each benchmark's **format, documentation and ground-truth file structure** (shapes, orientation convention, triangularity) and **before running CausalTwin on any external data**. No external performance number had been computed when this file was written. `frozen_config.json` holds the SHA-256 of the source files and the frozen hyperparameters.

## Frozen CausalTwin configuration (never tuned on external data)

PCMCI+ (Tigramite 5.2.10.1), ParCorr analytic, `tau_min=0`, `tau_max=3`, `pc_alpha=0.01`, no domain knowledge (the `failure_index` forbid-outgoing rule is removed because no external dataset has that variable). SCM: `use_contemporaneous=False` (the production default). Optimizer: unchanged (not run externally, see below). Each series is z-scored per column. Segments never straddle a time gap.

Sensitivity runs (`tau_max in {1,5}`, `alpha in {0.05}`) are reported in a separate, labelled table. They are never used to choose the headline configuration.

## Datasets and ground-truth conventions

| Benchmark | Data nature | Ground truth | Convention fixed in advance |
|---|---|---|---|
| CIPCaD-Bench, Tennessee Eastman (TE) | independently developed process simulator (Tennessee Eastman), expert graph | 33x33 directed matrix | `G[i,j]=1` means `Xi -> Xj` (checked against the figure in the repository: X1->X25 is row 1, column 25). Columns X27 and X31 have null variance and are absent from the data, so the **induced subgraph on the 31 present variables** is the target. The benchmark states no delays are known, so only adjacency and direction are scored; no lag is scored. |
| CIPCaD-Bench, Ultra-Processed Food (UF) | **real plant observations** (5-min), expert graph, outliers, latent confounders | `UFGroundTruth` (83 directed cross-machine edges) and `UFIMDGroundTruth` (108 directed + internal machine dependencies, with 50 mutual pairs) | `G[i,j]=1` means `Xi -> Xj` (UF matrix is strictly upper triangular, consistent with process order). A bidirectional entry counts as two directed edges (the benchmark's own rule). Both ground truths are reported. Series split at gaps over 5 min. |
| CausalTime (medical, traffic, pm25) | generative model fitted to real data, ground-truth graph by construction (semi-synthetic) | `graph.npy` (N x N), described as the upper-left block of the full graph | The first N of the 2N channels are the target variables (the "upper-left corner" wording). All 2N channels are given to every method; only the N x N block is scored; the diagonal is excluded. Orientation of `graph.npy` is **not documented** in the files available: primary = `H[i,j]` is `i -> j`, and the transposed reading is also reported and labelled. Neither is selected by outcome. |
| DoTime `dot-Identifiability-v1` 1.2.0 | independently generated synthetic temporal SCMs, exact interventional / counterfactual targets | per-episode lagged edge list and exact `y_true` | First 100 episodes of each of the 9 structures by episode index (900 episodes). No selection by outcome. |

CauseMe was inspected and **not used**: its datasets can only be downloaded after creating an account on the platform, which is not permitted here, and its scoring runs on the platform's server.

## Metrics

- **Discovery (TE, UF)**: the benchmark's own definitions: TP = detected with correct direction; R = reversed; FP; FN; skeleton precision/recall/F1; directed precision/recall/F1; SHD = undirected extra + undirected missing + reversed. A PCMCI+ link is collapsed over lags to `source -> target`. A same-step link that PCMCI+ cannot orient counts as undirected (reported as missing in the directed score, per the benchmark rule). Run-to-run variability: 10 reruns on random 70% block subsamples (reported as a spread, not a confidence interval for the truth).
- **Discovery (CausalTime)**: AUROC and AUPRC of per-pair edge scores (PCMCI+: `-log10` of the smallest lag 1-3 p-value; Granger: same from the lagged F-test; correlation: largest lag 1-3 absolute Pearson), plus precision/recall/F1 of the thresholded graph at the frozen alpha. 5 disjoint folds of 96 samples give a spread.
- **Discovery (DoTime)**: lag-resolved edge precision/recall/F1 over observed-observed lagged links (exact lag match), adjacency-only F1 separately, lag accuracy among correctly found adjacencies, runtime.
- **Intervention (DoTime)**: RMSE of the predicted post-intervention level, MAE of the effect `y_pred - y_obs` against the exact `y_true - y_obs`, effect-direction accuracy on episodes with `|true effect| >= 0.1` (the suite's own filter), and coverage of a 5-95% predictive interval. Per structure and pooled, with bootstrap 95% intervals over episodes. Two prediction modes, both declared now: **interventional** (fresh-noise SCM rollouts from the pre-onset history) and **counterfactual** (abduction on the observational trajectory, then the action). SCM variants: frozen (`use_contemporaneous=False`) and `use_contemporaneous=True` (an existing option, not new tuning). Reference baselines are the package's own: Zero, Mean, AR1, VAR-OLS, NaiveOLS, PCMCI, Oracle.
- **Optimizer**: not evaluated externally. No external benchmark here provides actuatable variables with bounds, an effort cost and a failure target. DoTime queries a single outcome after one intervention and defines no target or cost. Inventing one would be a different experiment, not validation.

## Isolation

Ground truth is read only by scoring functions, after a method has returned its output. Loaders hand methods the observational arrays only. For DoTime the methods see `x_obs`, the intervention specification and the query indices, never `x_int`, `y_true`, `y_oracle` or `graph`. No hyperparameter was tuned, so no development split exists; there is no test set to contaminate.
