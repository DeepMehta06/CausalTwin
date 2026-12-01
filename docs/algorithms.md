# Algorithms

## 1. Causal discovery (`discovery.py`)

* **Method:** PCMCI+ from Tigramite (`run_pcmciplus`, `tau_min=0`, `tau_max=3`, PC significance 0.01), with the analytic partial-correlation test (`ParCorr`). Optional `CMIknn` for nonlinear dependence; it is slow, so the series is thinned to at most 2,500 rows and the result carries a warning saying so.
* **Multiple regimes:** each regime is a separate segment passed to Tigramite in `analysis_mode="multiple"`, so no lag window crosses a regime boundary.
* **Domain knowledge** (`DomainKnowledge`): forbidden edges, forbid-outgoing (default: nothing may be caused by the failure index), forbid-into. Implemented through Tigramite `link_assumptions`; tests check that a forbidden edge never appears.
* **Outputs:** lagged directed edges with partial-correlation strength, p-value and (optionally) stability; same-step links that PCMCI+ could not orient are reported separately.
* **Edge stability:** the algorithm is re-run on random 70% subsamples of 150-step blocks, without replacement, and the share of reruns containing each edge is stored. (A with-replacement block bootstrap was tried first and abandoned: duplicated blocks inflate significance, PCMCI+ retains many more candidate links and the conditioning search becomes intractable.)
* Edges are labelled hypotheses throughout; nothing in the UI calls them proven.

## 2. Structural causal model (`scm.py`)

* One mechanism per variable, regressed on its discovered parents (always including its own lag 1). Same-step parents are ignored by default (`use_contemporaneous=False`): the simulator has none, and PCMCI+'s few same-step links on this data come from the nonlinear terms.
* **Mechanism choice:** linear or linear + squared parent terms, selected by BIC with a margin of 2. On the shipped data the squared form is chosen for `pressure`, `bearing_wear` and `failure_index`, the three nonlinear mechanisms.
* **Noise:** the empirical pool of fitted residuals, resampled jointly across variables (so any residual correlation structure is kept).
* **Three operations, kept apart**
  * *Prediction:* roll out the observational mechanisms.
  * *Intervention* `do(X=x)`: the mechanism of X is replaced by a constant for the horizon; all downstream mechanisms run unchanged. The result is a distribution over futures; the failure probability is the fraction of paths whose failure index crosses the threshold.
  * *Counterfactual:* abduction-action-prediction on an observed window. Residuals are inferred for the observed steps, the intervention is applied, and the same residuals are replayed. Valid only for additive noise; the response says so.
* **Uncertainty:** `refit_bootstrap` refits the SCM on block-resampled data with the graph held fixed; the 5th to 95th percentile of the post-intervention risk is reported. It captures parameter and noise uncertainty, **not** graph uncertainty.

## 3. Failure-risk model (`risk.py`)

* Gradient-boosted classifier on the current values of every variable except the failure index, label = failure within 15 steps.
* Chronological split per segment: first 60% train, next 20% isotonic calibration, last 20% test.
* Reports AUROC, Brier score, log-loss and expected calibration error with reliability bins. SHAP (TreeExplainer) gives per-prediction drivers.
* It is purely observational. It cannot answer "what if we change X" and the UI says so; post-intervention risk always comes from the SCM.

## 4. Minimal-intervention optimizer (`optimizer.py`)

For a starting state s and a risk estimator R:

```
minimize   C(x) = sum_i w_i * |x_i - s_i| / (hi_i - lo_i)  +  lambda * |{i : x_i != s_i}|
subject to R(do(x)) <= target,   lo_i <= x_i <= hi_i,   |changed variables| <= 2,
over actuatable variables only.
```

* **Normalization.** Each change is expressed as a fraction of the variable's admissible operating range, so a 10 L/min coolant change and a 5 kW heater change are comparable as shares of their range. `w_i` is an actuation-effort weight (`schema.py`: feed rate 1.2, valve and damper 0.8, others 1.0). `lambda = 0.02` per changed variable discourages needless two-variable fixes. These are modelling choices, not physical facts, and are configurable per request.
* **Search.**
  1. Screen a grid: 41 values for each single variable, 15 x 15 grids (plus "unchanged") for each pair, about 2,500 candidates, evaluated in batches with common random numbers (64 paths each).
  2. Keep the cheapest candidates whose screened risk is within 0.12 of the target (at most 3 per variable set, 12 in total).
  3. Re-evaluate each at 8 shrink factors between 35% and 100% of its distance from the current state (400 paths), which recovers the cheaper end of the same direction.
  4. Walk the pool from cheapest to most expensive and accept the first whose risk under **fresh noise** (1,000 paths) is at or below the target. Re-checking with new randomness avoids selecting a candidate only because the screening noise flattered it.
* **Outcomes:** `needed=False` if risk is already within target; `feasible=False` with the lowest-risk candidate if nothing reaches the target; otherwise the selected change, its cost, predicted risk before and after, the number of settings evaluated, the cheapest alternatives per variable set and a plain-language explanation.
* The estimator is injected (`risk_batch(do, n_paths, seed)`). Production passes the SCM. The evaluation passes the true simulator to obtain the oracle, from the same optimizer code.
* Unit tests use a toy estimator with a known cheapest lever, plus infeasible and not-needed cases, bound checks and an actuatable-only check on the real SCM.

```mermaid
flowchart TD
    A["Starting state s, estimator R, target"] --> B{"R(no change) at or below target?"}
    B -- yes --> Z1["needed = false: no intervention"]
    B -- no --> C["Build candidates: 41 singles per variable<br/>15 x 15 grid per pair, about 2500"]
    C --> D["Screen in batches with common random numbers<br/>64 paths each"]
    D --> E["Keep cheapest candidates within target + 0.12<br/>at most 3 per variable set, 12 total"]
    E --> F["Re-evaluate each at 8 shrink factors<br/>400 paths"]
    F --> G["Walk the pool cheapest first"]
    G --> H{"Fresh-noise risk, 1000 paths,<br/>at or below target?"}
    H -- yes --> Z2["feasible = true: return the change"]
    H -- no, next candidate --> G
    H -- pool exhausted --> Z3["feasible = false: return lowest-risk candidate"]
```

## 5. Hidden-confounding diagnostic (`confidence.py`)

Ported from the feasibility spike. After the SCM is fitted, the residuals of variables that share an unobserved cause stay correlated at some lag. All ordered pairs at lags 0 to 3 are tested (about 900 tests; Bonferroni at 5%).

Status codes: `no_confounding_detected`, `potential_hidden_confounding`, `insufficient_observations` (fewer than 2,000 observations, where the spike detected a hidden confounder only 15% to 25% of the time), `uncertain_causal_structure` (edges that reappear in fewer than 60% of stability reruns), `intervention_not_reliably_identifiable` (the failure variable shares unexplained variation with another variable).

```mermaid
flowchart TD
    S["Fitted SCM and residuals"] --> T["Test all ordered pairs at lags 0 to 3<br/>Bonferroni, alpha 0.05"]
    T --> Q{"Any pair flagged?"}
    Q -- yes --> P["potential_hidden_confounding"]
    P --> I{"Failure variable involved?"}
    I -- yes --> NI["intervention_not_reliably_identifiable"]
    Q -- no --> OK["no_confounding_detected<br/>(not proof of safety)"]
    S --> N{"Fewer than 2000 observations?"}
    N -- yes --> IN["insufficient_observations"]
    S --> ST{"Edges stable in fewer than 60% of reruns?"}
    ST -- yes --> UN["uncertain_causal_structure"]
```

Spike results that motivate the thresholds (linear-Gaussian system, 20 seeds, strong confounder): detection 15% / 25% / 70% / 100% at 500 / 1,000 / 2,000 / 5,000 observations; no false alarms in 80 observed runs. The check has not been validated for weak, nonlinear or multiple confounders. **Silence is never reported as safety.**

## 6. Baselines (`baselines.py`)

All baselines see only observed data and spend the **same normalized cost** as CausalTwin's recommendation.

| Baseline | Variable choice | Direction |
|---|---|---|
| Correlation | actuatable variable with the largest absolute correlation with the failure index | against the sign of the correlation |
| SHAP | actuatable variable with the largest mean absolute SHAP in the failure classifier | the direction in which the classifier's own risk falls |
| Random | uniformly random actuatable variable | random |
| Oracle | the optimizer driven by the true simulator (evaluation only) | n/a |

## 7. Verification (`verification.py`)

For one starting state: run the unmodified baseline and every plan in a single rollout sharing the noise stream that produced the failure (the matched run), then run `n_replicates` independent noise draws per plan. Report failure avoided in the matched run, failure rate across replicates, risk reduction (baseline rate minus plan rate), peak failure index and the failure-index trajectory. Only the simulator's public rollout interface is used.
