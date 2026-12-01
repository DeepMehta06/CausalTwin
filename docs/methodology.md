# Methodology

## The question

Given logs from a system that is drifting toward failure, what is the smallest change to the variables an operator can set that brings the failure probability below a target, and does that change actually work?

Two separate things are needed: an **estimate** of what a change would do, and a **check** that the estimate was right. Correlation-based tools give neither: they rank variables by association, and association is a poor guide to the effect of changing a variable when there are common causes or feedback.

## Pipeline

```mermaid
flowchart LR
    L["Observation logs"] --> D["Discover lagged graph<br/>PCMCI+"]
    D --> M["Fit structural causal model<br/>one mechanism per variable"]
    M --> R["Simulate futures under do(x)<br/>risk = share crossing threshold"]
    R --> O["Search actuatable variables<br/>cheapest x with risk at or below target"]
    M --> W["Confidence checks<br/>residual correlation, stability"]
    O --> V["Verify in simulator<br/>matched run and fresh noise"]
    W --> O
    V --> E["Compare with baselines and oracle"]
```

1. **Discover** a lagged causal graph from logs (PCMCI+).
2. **Model** each variable with a regression mechanism on its discovered parents, giving a structural causal model with residual pools.
3. **Estimate risk** by simulating the model forward under `do(x)`; compare with an observational classifier for the current state.
4. **Search** the actuatable variables for the cheapest `x` whose simulated risk is within the target.
5. **Warn** when the data cannot support the estimate (possible hidden confounding, short history, unstable edges).
6. **Verify** by replaying the change in a simulator with known mechanisms, beside baselines that spend the same effort.

## Evaluation protocol

```mermaid
flowchart TB
    subgraph Train["Training data"]
        N["nominal, 3000 steps"]
        H["high_load, 3000 steps"]
    end
    subgraph Unseen["Held out"]
        C["degraded_cooling"]
    end
    Train --> F["Fit discovery, SCM, risk model"]
    N & H & C --> EP["Rejection-sample failing episodes<br/>68 + 66 + 66 = 200"]
    F --> P["Each method proposes a fix from observed data"]
    EP --> P
    P --> MR["Matched run: same noise that produced the failure"]
    P --> FR["100 fresh noise draws: failure rate"]
    MR --> S["Success rates, Wilson intervals, McNemar tests"]
    FR --> S
```

## Why a simulator with hidden truth

Real data never reveals what would have happened under a different action. The simulator does. Its causal structure is private to the simulator module and the evaluation package; an automated test fails if any estimation module imports it. That is what makes "verified" mean something: the recommender cannot have used the answer.

The simulator was written by the same author as the estimators, which is a real limitation (see `limitations.md`). The mitigations are: a regime that no fitted component sees, nonlinear mechanisms and a feedback loop the estimators were not designed around, a decoy deliberately built to defeat correlation, and reporting of every result including the ones that do not favour the method.

## Design decisions and the trade-offs behind them

| Decision | Reason | Cost |
|---|---|---|
| Lagged structure only, same-step links dropped from the SCM | The sampling interval is finer than the causal delays; PCMCI+'s same-step links on this data are artifacts of nonlinearity | A real system with instantaneous coupling would be mis-modelled |
| Regression mechanisms (linear or quadratic, chosen by BIC) | Fast enough to evaluate thousands of candidate interventions per episode; interpretable | Misses non-smooth or interaction effects; extrapolates poorly outside the training range |
| Risk of a candidate = fraction of simulated futures crossing the threshold | Gives a probability with a defined meaning that can be checked against the simulator | Depends on the residual distribution being stationary |
| Cost = range-normalized, effort-weighted change plus a per-variable penalty | Puts levers with different units on one scale; discourages gratuitous two-variable fixes | The weights are judgments, not measurements |
| Fresh-noise re-check before accepting a candidate | Prevents selecting a setting because the screening noise flattered it | Slightly more conservative |
| Baselines get the same normalized budget | Isolates the choice of variable and direction from the size of the change | A baseline allowed to keep increasing its change would eventually work |
| Matched run plus independent replicates | The matched run is the strict test on the failing episode; replicates estimate the failure rate | The matched run is anecdotal per episode and biased toward adverse noise |
| Held-out regime | Tests generalisation to changed dynamics | Only one held-out regime; small per-regime samples |

## Statistical reporting

* Success rates: Wilson 95% intervals.
* Paired comparisons: exact McNemar tests on per-episode success (binomial test on discordant pairs). No multiple-comparison correction is applied across the four comparisons; with `p = 0.007` for random and `p < 0.001` for correlation the conclusions are not sensitive to it, and the SHAP and oracle comparisons are reported as not significant.
* Graph metrics: precision, recall, F1 and structural Hamming distance over lagged edges including self-lags; every same-step link counts as an error.
* Calibration: Brier score, expected calibration error with ten bins, reliability diagrams, AUROC, on random states from every regime.

## What is and is not claimed

Claimed, and measured: on this synthetic plant the pipeline recovers the lagged graph (F1 0.965), avoids the decoy and feedback traps that defeat correlation (0% success), and matches the oracle's population risk reduction (13.2 points).

Not claimed: that discovered edges are proven causal; that the confounding check detects every hidden confounder; that results transfer to real plants; that CausalTwin beats an informed observational method (SHAP) on matched-run success; that performance holds under regime shift (it weakens).
