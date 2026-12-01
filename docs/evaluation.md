# Evaluation

All numbers on this page come from one run of `backend/scripts/run_evaluation.py` (seed 11, 566 s on a laptop CPU, one thread). The raw output, including every episode, is `backend/seed/evaluation_seed.json`. The app imports it on first start and labels it as shipped; the Evaluation view can re-run the protocol.

## Protocol

1. Generate 3,000 steps from each **training regime** (`nominal`, `high_load`). Fit discovery, SCM and the risk model on these logs only.
2. The regime `degraded_cooling` is **held out**: no fitted component has seen it.
3. Rejection-sample 200 failing episodes: 68 nominal, 66 high load, 66 degraded cooling. An episode is a starting state whose matched baseline rollout crosses the failure threshold within 15 steps.
4. For each episode every method proposes a fix from observed data. CausalTwin searches for the cheapest change meeting a **25% risk target**. Correlation, SHAP and random baselines move one variable by the same normalized cost. The oracle runs the same optimizer on the true simulator.
5. Each plan is replayed in the simulator (a) with the noise that produced the failure ("matched run"; success means the failure did not occur) and (b) with 100 independent noise draws (failure rate).
6. Report success rates with 95% Wilson intervals, mean failure rate, mean risk reduction, mean cost and exact McNemar tests against CausalTwin.

```mermaid
flowchart LR
    ST["Failing starting state"] --> CT["CausalTwin<br/>SCM-driven search"]
    ST --> CO["Correlation<br/>top |corr| lever"]
    ST --> SH["SHAP<br/>top attribution lever"]
    ST --> RA["Random lever"]
    ST --> OR["Oracle<br/>same search, true simulator"]
    CT -->|cost c| BUD["Budget c"]
    BUD --> CO
    BUD --> SH
    BUD --> RA
    CT & CO & SH & RA & OR --> RP["Replay in simulator"]
    RP --> M1["Matched run: failure avoided?"]
    RP --> M2["100 fresh draws: failure rate"]
```

## Results: intervention

Failure avoided in the matched run, 200 episodes:

| Method | Failure avoided (95% CI) | Failure rate, fresh noise | Mean risk reduction | Mean cost | Paired p vs CausalTwin |
|---|---|---|---|---|---|
| CausalTwin | 26.0% (20 to 32) | 44.0% | 13.2 pts | 0.177 | n/a |
| Correlation | 0.0% (0 to 2) | 57.2% | 0.0 pts | 0.166 | <0.001 (52 vs 0) |
| SHAP | 31.0% (25 to 38) | 48.0% | 9.2 pts | 0.147 | 0.174 (17 vs 27) |
| Random | 15.5% (11 to 21) | 57.1% | 0.1 pts | 0.151 | 0.007 (38 vs 17) |
| Oracle | 21.0% (16 to 27) | 44.0% | 13.2 pts | 0.194 | 0.053 (16 vs 6) |

(Parentheses in the last column: episodes only CausalTwin avoided vs episodes only the other method avoided.)

By regime (failure avoided, matched run):

| Regime | n | CausalTwin | Correlation | SHAP | Random | Oracle |
|---|---|---|---|---|---|---|
| nominal | 68 | 33.8% | 0.0% | 44.1% | 17.6% | 13.2% |
| high_load | 66 | 30.3% | 0.0% | 28.8% | 7.6% | 33.3% |
| degraded_cooling (held out) | 66 | 13.6% | 0.0% | 19.7% | 21.2% | 16.7% |

### What the numbers say

* **The correlation baseline fails completely.** It selected `exhaust_damper` in all 200 episodes, a variable with no causal effect on failure, and avoided the failure in none.
* **CausalTwin matches the oracle on population risk reduction** (13.2 points each, from the same optimizer given the learned versus the true model), and improves clearly on SHAP (9.2) and on random and correlation (about 0).
* **SHAP is not worse than CausalTwin on matched-run success** (31% vs 26%, not significant). The reason is structural, not a defect in the test: the levers are driven by independent operator variation, so a classifier-based method that points at a genuine causal lever (SHAP chose `valve_position` in 160 episodes and `feed_rate` in 40) is acting on a real cause. The failure that causal reasoning prevents here is the decoy and the coolant feedback sign, which only the correlation baseline falls for.
* **On the held-out regime CausalTwin is weaker** (13.6%; its risk reduction is 9.5 points against 10.3 for the oracle). The model was fitted without degraded cooling, whose cooling effectiveness is 40% lower. Success rates there are small and the intervals wide; the difference from random is not significant.
* **The oracle is not an upper bound on matched-run success.** Both CausalTwin and the oracle stop at the cheapest setting predicted to reach the target, so each leaves about a 25% margin of failure, and the matched episodes are selected to be adverse draws. Compare methods on risk reduction.
* **Many episodes have no good fix.** CausalTwin found no feasible change at the 25% target in 93 of 200 episodes (the oracle in 91), and judged 42 episodes acceptable and proposed nothing. Failures there come from slow state or ambient conditions that the five levers cannot undo in 15 steps.
* Absolute failure-avoided rates are modest partly because of the **selection effect**: episodes are chosen because they fail under one specific noise stream.

## Results: graph recovery

Against the true graph, evaluated by `evaluation/ground_truth.py` only:

| Metric | Value |
|---|---|
| True / found edges | 41 / 44 |
| Precision / recall / F1 | 93.2% / 100% / 0.965 |
| Structural Hamming distance | 3 |
| Cross-variable edges only: precision / recall / F1 | 88.5% / 100% / 0.939 |
| Decoy linked to failure | no |

The three errors are two same-step links (`power_draw -> failure_index`, `pressure -> failure_index` at lag 0) and `valve_position -> pressure` at lag 2. All three are counted as errors; the simulator has no same-step links.

## Results: calibration

300 random (not failure-selected) states, 100 per regime, outcome from one simulator realisation:

| Estimator | AUROC | Brier | ECE |
|---|---|---|---|
| Classifier, all | 0.844 | 0.149 | 0.046 |
| Causal model simulation, all | 0.847 | 0.139 | 0.072 |
| Classifier, held-out regime | 0.822 | 0.146 | 0.098 |
| Causal model simulation, held-out regime | 0.828 | 0.130 | 0.124 |

On the chronological hold-out of the training logs the classifier reaches AUROC 0.763, Brier 0.165, ECE 0.105 (base rate 27%). Calibration degrades somewhat on the held-out regime, more for the causal model.

## Runtime (single CPU thread)

Discovery 3.0 s (18 variables, 6,000 observations), recommendation 2.0 s per episode (about 2,500 simulated settings), oracle search 0.7 s, whole evaluation 566 s.

## Confidence layer

On the fully observed training data the confounding check reported `no_confounding_detected`. A separate unit test hides `ambient_temp` and checks that the check flags it. In the spike study PCMCI+ linked the decoy to failure when its confounder was hidden in 78 of 80 runs, so this layer matters; its detection power on this plant has not been measured beyond that test.

## Reproduce

```powershell
conda activate causaltwin
python backend/scripts/run_evaluation.py --episodes 200 --seed 11 --target 0.25
```

Results are deterministic for a fixed seed, library versions and platform; floating-point differences across machines can change individual optimizer picks.
