"""Regression check on the original CausalTwin simulator: V1 discovery/SCM against the V2 engine on the production training protocol.

Uses the production training data (training_dataset(sim, 3000, 11)), the production graph scorer, one-step forecasts on held-out series from the nominal and the
never-seen degraded_cooling regime, and the SCM failure-probability quality (Brier, AUROC) on random states. Ground truth is read only by graph_metrics.
Single worker, pinned threads, per-variant runtime and peak working-set recorded.
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ[_v] = "1"

import json
import sys
import time
from pathlib import Path

import numpy as np
import psutil

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from sklearn.metrics import roc_auc_score

from causaltwin.discovery import DiscoveryConfig, discover
from causaltwin.discovery_v2 import DiscoveryConfigV2, discover_v2
from causaltwin.evaluation.ground_truth import graph_metrics
from causaltwin.evaluation.harness import training_dataset
from causaltwin.scm import fit_scm
from causaltwin.scm_v2 import SCMv2
from causaltwin.schema import FAILURE_HORIZON
from causaltwin.simulator import Simulator

OUT = ROOT / "external_validation" / "results" / "v2" / "regress_simulator.json"

VARIANTS = {
    "v1_default": ("v1", None),
    "v2_bounded_a01_mcd4": ("v2", DiscoveryConfigV2(mode="bounded", alpha=0.01, max_conds_dim=4)),
    "v2_bounded_a01_mcd4_tau3": ("v2", DiscoveryConfigV2(mode="bounded", tau_max=3, alpha=0.01, max_conds_dim=4)),
    "v2_bounded_a05_mcd4_tau3": ("v2", DiscoveryConfigV2(mode="bounded", tau_max=3, alpha=0.05, max_conds_dim=4)),
    "v2_bounded_a05_mcd4": ("v2", DiscoveryConfigV2(mode="bounded", alpha=0.05, max_conds_dim=4)),
    "v2_bounded_a10_mcd4": ("v2", DiscoveryConfigV2(mode="bounded", alpha=0.10, max_conds_dim=4)),
    "v2_hybrid_a05_mcd2": ("v2", DiscoveryConfigV2(mode="hybrid", alpha=0.05, max_conds_dim=2, tau_cap=3, max_parents=4, max_contemp=3)),
    "v2_sparse_var": ("v2", DiscoveryConfigV2(mode="sparse_var", alpha=0.05)),
    "v2_granger_mv": ("v2", DiscoveryConfigV2(mode="granger", alpha=0.05)),
}


def one_step_mse(scm, segs: list[np.ndarray]) -> dict:
    out = {}
    L = scm.maxlag
    for name, x in segs:
        z = scm.to_z(x)
        n = len(z) - L
        H = np.zeros((L + 1, n, z.shape[1]))
        for lag in range(L + 1):
            H[lag] = z[L - lag : L - lag + n]
        pred = np.column_stack([scm._predict_node(j, H) for j in range(scm.V)])
        out[name] = float(np.mean((z[L:] - pred) ** 2))
    return out


def brier_auc(scm, sim: Simulator, regimes, per_regime: int, seed0: int) -> dict:
    ys, ps = [], []
    for ri, reg in enumerate(regimes):
        for k in range(per_regime):
            st = sim.initial_state(reg, seed0 + ri * 100000 + k)
            ys.append(int(bool(sim.rollout(st, None, FAILURE_HORIZON, 1, seed=seed0 + k).failed[0, 0])))
            ps.append(float(scm.rollout(st.history, None, FAILURE_HORIZON, 200, 5)["p_fail"][0]))
    ys, ps = np.array(ys), np.array(ps)
    return {"n": int(len(ys)), "prevalence": float(ys.mean()), "brier": float(np.mean((ps - ys) ** 2)), "auroc": float(roc_auc_score(ys, ps)) if 0 < ys.sum() < len(ys) else None}


def main():
    sim = Simulator()
    ds = training_dataset(sim, 3000, 11)
    cols = list(ds.columns)
    held = [("nominal", sim.generate("nominal", 1500, seed=9001)[cols].to_numpy(float)), ("degraded_cooling", sim.generate("degraded_cooling", 1500, seed=9002)[cols].to_numpy(float))]
    proc = psutil.Process()
    results = {}
    for name, (kind, cfg) in VARIANTS.items():
        print(name, flush=True)
        t0 = time.perf_counter()
        c0 = time.process_time()
        res = discover(ds, DiscoveryConfig()) if kind == "v1" else discover_v2(ds, cfg)
        wall = time.perf_counter() - t0
        cpu = time.process_time() - c0
        peak = psutil.Process().memory_info().peak_wset / 1e6 if hasattr(proc.memory_info(), "peak_wset") else None
        gm = graph_metrics(res, cols)
        par = {v: [(s, l) for s, l in ps if l > 0] for v, ps in res.lagged_parents().items()}
        entry = {
            "discovery_wall_s": wall,
            "discovery_cpu_s": cpu,
            "peak_working_set_mb": peak,
            "tau_max": res.config.get("tau_max"),
            "graph": {k: gm[k] for k in ("precision", "recall", "f1", "shd", "true_edges", "found_edges", "contemporaneous_found", "decoy_linked_to_failure")},
            "cross_variable": gm["cross_variable"],
            "scm": {},
        }
        for sname, scm in (("scm_v1", fit_scm(ds, par)), ("scm_v2", SCMv2(cols, par, False).fit(ds.segments))):
            t1 = time.perf_counter()
            entry["scm"][sname] = {"one_step_mse_z": one_step_mse(scm, held), "failure_prob": brier_auc(scm, sim, ["nominal", "high_load", "degraded_cooling"], 40, 777000)}
            entry["scm"][sname]["eval_s"] = time.perf_counter() - t1
        results[name] = entry
        OUT.write_text(json.dumps(results, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
