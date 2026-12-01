# Simulator

`backend/causaltwin/simulator/` is a synthetic 18-variable industrial plant. It exists to provide **ground truth**: a recommended intervention can be replayed against the true mechanisms, which no real dataset allows.

## Isolation

| File | Role | Who may import it |
|---|---|---|
| `schema.py` | Public metadata: names, units, operating ranges, which variables are actuatable, failure definition | everyone |
| `simulator/_truth.py` | Structural equations, regime parameters, true graph, decoy identity | `simulator/engine.py`, `evaluation/` only |
| `simulator/engine.py` | Public interface: generate logs, initial states, rollouts under interventions | service layer, evaluation, verification |

`tests/test_isolation.py` parses the source of every production module (discovery, SCM, risk, optimizer, confidence, baselines, data, twin) and fails if one imports the simulator, the evaluation package or `_truth`, or references symbols such as `true_edge_set`, `TRUE_LINKS`, `DECOY`.
`tests/test_simulator.py::test_true_links_match_equations` perturbs every input of the structural step function and checks that the set of outputs that move equals the declared true graph, so the graph and the equations cannot drift apart.

## Variables

Values are standardized internally (z-scores around the nominal mean and scale in `schema.py`) and reported in physical units.

| Variable | Unit | Role |
|---|---|---|
| `coolant_flow` | L/min | **Lever.** Also driven by a feedback controller: it rises when `machine_temp` was high |
| `feed_rate` | kg/min | **Lever** |
| `heater_power` | kW | **Lever** |
| `valve_position` | % | **Lever** |
| `exhaust_damper` | % | **Decoy lever.** Auto-tracks ambient temperature; no causal effect on anything |
| `ambient_temp` | degC | Exogenous confounder (observed unless hidden) |
| `machine_temp` | degC | Mediator |
| `pressure` | bar | Mediator |
| `vibration` | mm/s | Mediator |
| `bearing_wear` | % | Mediator, slow |
| `oil_viscosity`, `power_draw`, `coolant_temp_out`, `filter_dp`, `line_speed`, `humidity`, `noise_sensor` | various | Descendants or distractors with no effect on failure |
| `failure_index` | a.u. | Outcome. **Failure = index above 32 at any of the next 15 steps** |

## Structure in words

* Levers move on their own (AR(1) around a regime setpoint plus noise), which is what makes their effects identifiable from logs.
* `coolant_flow -> machine_temp` (negative) `-> bearing_wear -> failure_index`: the protective path.
* **Feedback trap.** `machine_temp(t-1) -> coolant_flow(t)`: hot machines get more coolant, so coolant correlates positively with failure although its causal effect is protective.
* **Decoy.** `ambient_temp(t-1) -> exhaust_damper(t)` with gain 1.0, and `ambient_temp -> failure_index` directly at lag 2 and through `machine_temp`. The damper is the top-correlated actuatable variable with failure in every seed tested (r = 0.44 to 0.55) and changing it does nothing. It is an actuatable control channel rather than a passive sensor so that a correlation-driven operator can actually act on it.
* Nonlinear mechanisms: `feed_rate^2` into pressure, `max(T,0)^2` into wear, `max(P,0)^2` into the failure index.
* 41 true edges: 18 self-lags plus 23 cross-variable links. Lags 1 to 2.
* No same-step (lag 0) links.

## True causal graph

The 23 cross-variable links (each variable also depends on its own previous value). Edge labels are lags in steps. This diagram is documentation only; the app reveals it solely in the evaluation overlay.

```mermaid
flowchart LR
    amb["ambient_temp"]
    cool["coolant_flow (lever)"]
    feed["feed_rate (lever)"]
    heat["heater_power (lever)"]
    valve["valve_position (lever)"]
    damp["exhaust_damper (decoy lever)"]
    temp["machine_temp"]
    pres["pressure"]
    vib["vibration"]
    wear["bearing_wear"]
    fail["failure_index"]
    amb -->|1| temp
    amb -->|1| damp
    amb -->|1| hum["humidity"]
    amb -->|2| fail
    cool -->|1| temp
    cool -->|1| cto["coolant_temp_out"]
    feed -->|1| temp
    feed -->|1| pres
    feed -->|1| pd["power_draw"]
    feed -->|1| fdp["filter_dp"]
    feed -->|1| ls["line_speed"]
    heat -->|1| temp
    heat -->|1| pd
    valve -->|1| pres
    temp -->|1| cool
    temp -->|1| wear
    temp -->|1| oil["oil_viscosity"]
    temp -->|1| cto
    temp -->|1| fail
    pres -->|1| vib
    pres -->|1| fail
    vib -->|2| wear
    wear -->|1| fail
    classDef lever fill:#1f3a29,stroke:#93c3a0,color:#fff
    classDef decoy fill:#2f2547,stroke:#b59ce6,color:#fff
    classDef failure fill:#3a1f1f,stroke:#e8715f,color:#fff
    class cool,feed,heat,valve lever
    class damp decoy
    class fail failure
```

The feedback loop is the `machine_temp -> coolant_flow` edge. The decoy has one parent (`ambient_temp`) and no children.

## Regimes

| Regime | Description | In training |
|---|---|---|
| `nominal` | baseline setpoints | yes |
| `high_load` | feed +0.6, heater +0.4, valve -0.3 (z-units), ambient +0.2, wear sensitivity x1.15 | yes |
| `degraded_cooling` | coolant setpoint -0.4, ambient +0.8, **cooling effectiveness x0.6**, wear x1.1 | **no (held out)** |

Measured probability of crossing the failure threshold within 15 steps from a random state: about 17% nominal, 62% high load, 38% degraded cooling.

## Noise and disturbances

Per-variable Gaussian noise (`NOISE_SD` in `_truth.py`), scaled by `SimConfig.noise_scale`. Each step has a 1% chance of an ambient shock of three noise standard deviations (`disturbance_rate`, `disturbance_magnitude`).

## Interface

```python
sim = Simulator(SimConfig(noise_scale=1.0, disturbance_rate=0.01))
df = sim.generate("nominal", n_steps=3000, seed=11)           # observations (DataFrame)
state = sim.initial_state("high_load", seed=4221)               # last 3 rows = Markov state
res = sim.rollout(state, [{}, {"coolant_flow": 85.0}],          # K interventions
                  horizon=15, n_replicates=100, seed=7)         # x R noise draws
res.failed          # (K, R) bool
res.metadata        # regime, seeds, config digest, runtime
episodes, info = sim.failure_episodes("nominal", 68, seed0=500000)
```

* `do(variable=value)` replaces the variable's structural equation for the whole horizon (a sustained setpoint change).
* **Common random numbers**: one noise tensor is drawn per call and shared by every intervention, so differences between interventions are due to the intervention alone.
* `failure_episodes` rejection-samples starting states whose matched baseline rollout fails, and returns the acceptance counts so the sampling effort is visible (nominal 68 of 373 tries, high load 66 of 116, degraded cooling 66 of 183 in the shipped evaluation).
* Everything is seeded; identical seeds give identical logs.
