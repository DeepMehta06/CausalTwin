"""Closed-loop verification: replay proposed interventions in the simulator against the unmodified baseline.

For one starting state it runs (1) a matched realisation shared by every plan (common random numbers, the
same noise stream that produced the failure) and (2) independent replicates that estimate each plan's
failure rate. Only the simulator's public rollout interface is used.
"""
import numpy as np

from causaltwin.schema import FAILURE_HORIZON, FAILURE_VAR, INDEX, NAMES
from causaltwin.simulator import Simulator, State


def verify(sim: Simulator, state: State, plans: dict[str, dict[str, float]], n_replicates: int = 100, horizon: int = FAILURE_HORIZON, trace: bool = True) -> dict:
    methods = list(plans)
    ivs = [{}] + [plans[m] for m in methods]
    matched = sim.rollout(state, ivs, horizon, 1, seed=None, return_paths=trace)
    reps = sim.rollout(state, ivs, horizon, n_replicates, seed=state.seed * 31 + 7)
    base_rate = float(reps.failed[0].mean())
    out = {
        "state": {"regime": state.regime, "seed": state.seed, "start": state.latest()},
        "horizon": horizon,
        "n_replicates": n_replicates,
        "baseline": {
            "failed_matched": bool(matched.failed[0, 0]),
            "failure_rate": base_rate,
            "peak_failure_index": float(matched.f_max[0, 0]),
        },
        "methods": {},
        "metadata": {"matched": matched.metadata, "replicates": reps.metadata},
    }
    for k, m in enumerate(methods, start=1):
        rate = float(reps.failed[k].mean())
        entry = {
            "intervention": plans[m],
            "failed_matched": bool(matched.failed[k, 0]),
            "failure_avoided_matched": bool(matched.failed[0, 0] and not matched.failed[k, 0]),
            "failure_rate": rate,
            "risk_reduction": base_rate - rate,
            "peak_failure_index": float(matched.f_max[k, 0]),
        }
        out["methods"][m] = entry
    if trace and matched.paths is not None:
        fi = INDEX[FAILURE_VAR]
        out["trace"] = {
            "failure_index": {"baseline": matched.paths[0, 0, :, fi].tolist(), **{m: matched.paths[k, 0, :, fi].tolist() for k, m in enumerate(methods, start=1)}},
            "variables": list(NAMES),
        }
    return out
