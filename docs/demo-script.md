# Three-minute demo script

No demo video has been recorded. This is the script and screen sequence to record one. Rehearse once so the loading step is already done before recording (the first `Load demo system` takes about a minute).

Before recording: `docker compose up --build`, open `http://localhost:3000`, click **Load demo system**, then go back to **Failure risk**. Numbers below are from the shipped demo scenario (nominal regime, seed 4221); read them off the screen rather than from this page if they differ.

| Time | Screen | Say | Do |
|---|---|---|---|
| 0:00 to 0:20 | **Failure risk** | "This simulated plant is heading for a failure. The classifier puts the chance at 87% within 15 steps, and the causal model's own simulation says 70%. The question isn't how likely, it's what to change." | Let the count-up finish. Point at the no-action forecast crossing the threshold. |
| 0:20 to 0:45 | **Failure risk**, drivers panel, then **Verification** table (after step 4, or show a prepared screenshot) | "The usual answer is to act on the variable that correlates with the failure. Here that is the exhaust damper, correlation +0.44. It's a decoy: it tracks ambient temperature and does nothing to the machine." | Show the correlation row: `exhaust_damper`, failure occurs. |
| 0:45 to 1:15 | **Causal graph** | "CausalTwin first learns a causal graph from the logs with PCMCI+. Coolant, valve and feed rate reach the failure through temperature, pressure and bearing wear. The damper has no path to it." | Toggle **Highlight paths to failure**. Toggle **Reveal ground truth** to show the damper tagged as decoy and the discovery metrics (F1 0.965). Say that this reveal is evaluation only. |
| 1:15 to 1:45 | **Recommendation** | "It then searches for the cheapest change to the variables an operator can set. Raise coolant flow from 71 to 75 and lower feed rate from 37 to 35, about 5% of each range. Predicted risk falls from 70% to 25%, with a 90% interval of 22% to 27%." | Click **Find the smallest fix**. Point at cost and interval. |
| 1:45 to 2:20 | **Verification** | "Now the check. The same starting state and the same noise are replayed in the simulator. Without action the failure occurs. CausalTwin's change avoids it. The correlation baseline, spending the same effort on the damper, does not." | Click **Verify intervention**. Show the traces, then the outcomes table with failure rates across 100 fresh noise draws. |
| 2:20 to 2:45 | **Evaluation** | "Over 200 episodes, correlation avoids the failure in none. CausalTwin's average risk reduction equals the oracle's at 13 points. SHAP does as well on matched-run success, and in the held-out regime CausalTwin is weaker. We report that as measured." | Show the bars, the method table and the held-out tab. |
| 2:45 to 3:00 | **Limits and confidence** | "Everything here is synthetic. If the confounder is hidden, discovery gets the decoy wrong and our check catches it only with long histories. A quiet warning is not proof of safety." | Open the limits view. |

## Suggested screen sequence for the recording

1. Launch screen (2 seconds) to the loaded app.
2. Failure risk, Graph (with and without reveal), Recommendation, Verification, Evaluation (All, then Held-out), Limits.
3. Keep the window at 1440 by 900 or larger; zoom the browser to 110% for legibility.

## Optional extension (if time allows)

On **Data and discovery**, generate data with *Hide ambient_temp* switched on, run discovery, and show the graph linking the damper to failure and the status in the top bar changing to a possible-confounding warning. Say that the same check was measured on a different system to detect this about 15% of the time at 500 observations and 100% at 5,000.

## Questions to expect

* *Isn't this just DoWhy or Tigramite?* The libraries supply discovery; the contribution is the minimal-intervention search, the simulator verification and the evaluation against baselines. The SCM and optimizer are our own code.
* *Synthetic data?* Yes, deliberately: only a simulator can say whether a recommendation works. Held-out regime and a feedback loop reduce the self-grading risk but do not remove it.
* *Why does SHAP match you?* Levers vary independently of confounders in this plant, so any method that picks a real cause works; correlation is the one that is misled.
* *What about hidden confounders?* A warning layer with measured, limited power. It cannot prove absence.
