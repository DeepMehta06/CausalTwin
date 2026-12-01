"""Evaluation-only access to the simulator's ground truth: graph metrics and the oracle risk estimator."""
import numpy as np

from causaltwin.discovery import DiscoveryResult
from causaltwin.simulator import Simulator, State
from causaltwin.simulator import _truth


def graph_metrics(result: DiscoveryResult, observed: list[str] | None = None) -> dict:
    obs = set(observed or result.variables)
    truth = {e for e in _truth.true_edge_set() if e[0] in obs and e[1] in obs}
    found = {e.key() for e in result.edges}
    tp, fp, fn = found & truth, found - truth, truth - found
    p = len(tp) / len(found) if found else 0.0
    r = len(tp) / len(truth) if truth else 0.0
    cross_truth = {e for e in truth if e[0] != e[1]}
    cross_found = {e for e in found if e[0] != e[1]}
    cp = len(cross_truth & cross_found) / len(cross_found) if cross_found else 0.0
    cr = len(cross_truth & cross_found) / len(cross_truth) if cross_truth else 0.0
    d, f = _truth.DECOY, "failure_index"
    return {
        "precision": p,
        "recall": r,
        "f1": 2 * p * r / (p + r) if p + r else 0.0,
        "shd": len(fp) + len(fn),
        "true_edges": len(truth),
        "found_edges": len(found),
        "cross_variable": {"precision": cp, "recall": cr, "f1": 2 * cp * cr / (cp + cr) if cp + cr else 0.0},
        "false_positives": sorted(fp),
        "false_negatives": sorted(fn),
        "decoy_variable": d,
        "decoy_linked_to_failure": any(e[0] == d and e[1] == f for e in found),
        "contemporaneous_found": sum(1 for e in found if e[2] == 0),
    }


def annotate_graph(result: DiscoveryResult) -> dict:
    truth = _truth.true_edge_set()
    return {
        "decoy": _truth.DECOY,
        "edges": [{"source": e.source, "target": e.target, "lag": e.lag, "in_truth": e.key() in truth} for e in result.edges],
        "missing": [list(e) for e in sorted(truth - {e.key() for e in result.edges})],
    }


class SimulatorEstimator:
    """Oracle estimator: failure probability under do() from the true simulator (evaluation only)."""

    def __init__(self, sim: Simulator, state: State, horizon: int):
        from causaltwin.schema import NAMES

        self.sim, self.state, self.horizon = sim, state, horizon
        self.names = list(NAMES)

    def risk_batch(self, do: np.ndarray, n_paths: int, seed: int) -> np.ndarray:
        ivs = [{self.names[j]: float(v) for j, v in enumerate(row) if not np.isnan(v)} for row in do]
        return self.sim.rollout(self.state, ivs, self.horizon, n_paths, seed).failed.mean(1)
