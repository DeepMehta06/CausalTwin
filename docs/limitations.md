# Limitations

Read these before relying on any result.

## Scientific

1. **Synthetic, author-written ground truth.** The simulator and the estimators share an author. Equations are mostly linear with three smooth nonlinearities, additive Gaussian noise and lags of one to two steps. Results show the method works on a system with these properties, not that it works on a real plant.
2. **Edges are hypotheses.** PCMCI+ assumes no unobserved common causes, correct lag range and an adequate independence test. With `ambient_temp` hidden, the decoy is linked to failure in about 90% to 100% of spike runs, and edge F1 stays above 0.94, so overall graph scores hide this failure.
3. **The confounding check is weak on short histories.** Spike detection rates (linear-Gaussian, strong confounder, 20 seeds): 15% at 500 observations, 25% at 1,000, 70% at 2,000, 100% at 5,000. Weak, nonlinear and multiple confounders were not tested. "No confounding detected" is not evidence of identifiability. On this plant only a single test (hiding `ambient_temp`) exists.
4. **Same-step effects are excluded** from the causal model by assumption.
5. **Uncertainty is partial.** The bootstrap interval reflects parameter and noise uncertainty with the graph fixed. Graph uncertainty is shown separately as edge stability and is not propagated into recommendations.
6. **Held-out regime.** CausalTwin's matched-run success on the held-out regime is 13.6% against 15.5% to 21% for random and SHAP, and its calibration is worse there (ECE 0.124 for the causal model). Dynamics that change beyond the training data degrade the fit.
7. **No benefit over SHAP shown.** On matched-run success SHAP is nominally ahead (31% vs 26%, p = 0.17). The levers in this plant vary independently of confounders, which favours any method that picks a genuine cause. A plant where operators change levers in response to the failure itself would be a harder test, and it is the setting where this method should matter most; it was not evaluated.
8. **Many failures cannot be fixed.** At a 25% target no feasible change exists for CausalTwin in 93 of 200 episodes (46.5%), and for the oracle in 91. The five levers have limited authority within 15 steps.
9. **Selection effects.** Evaluation episodes are chosen because they fail under one noise stream. The demonstration scenario is chosen by a search that requires a feasible, verified fix. Both are disclosed in the UI.
10. **Oracle is not an upper bound** on matched-run success (it stops at the same target margin).

## Engineering

* Horizon fixed at 15 steps, sustained interventions only (no schedules, ramps or costs of switching).
* At most two variables are changed per recommendation.
* Cost weights are assumptions; they are configurable but have no empirical basis.
* The classifier's chronological hold-out AUROC is 0.763; it is a modest predictor from the instantaneous state.
* Single-user workspace: one active dataset, twin and scenario per backend instance. No authentication.
* Uploaded data must use the schema's variable names. Verification and the oracle exist only for simulated data.
* The evaluation takes about three seconds per episode on one CPU thread (about ten minutes for 200 episodes).
* CMIknn discovery is slow and thins the series; it is exposed but lightly tested.
* DoWhy-GCM is not used in the runtime path; the SCM is implemented directly (`scm.py`) so that interventions, counterfactuals and batch rollouts are under our control.

## Not built

Real-plant data, multi-failure modes, actuation scheduling, graph-uncertainty propagation, a second held-out regime, authentication, and a recorded demo video (a script is in `demo-script.md`).

## External validation

The external-validation study found weaker discovery on public benchmarks than on this project's own simulator (Tennessee Eastman directed F1 0.13; PCMCI+ did not finish on CausalTime within the limit), an experimental V2 engine that improves DoTime held-out metrics but regresses on the original simulator, and unresolved scalability limits. See [external-validation.md](external-validation.md) and [causal-engine-v2.md](causal-engine-v2.md).
