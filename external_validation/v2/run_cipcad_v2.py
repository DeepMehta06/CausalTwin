"""Exploratory V2 runs on CIPCaD-Bench (TE, UF). No untouched data exists here and V1 results were inspected, so every number is exploratory. V2 settings come from the DoTime dev selection, not from these datasets.

One process per (dataset, config), hard wall-clock limit, one thread. Usage: python v2/run_cipcad_v2.py            (runs all pending jobs)
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "v2" / "cipcad_v2.jsonl"
LIMIT_S = int(os.environ.get("CIPCAD_LIMIT_S", 900))
BASE = dict(tau_max="auto", tau_cap=3, max_conds_dim=4, stack_segments="auto")
CFGS = {
    "v2_selected": {**BASE, "mode": "bounded", "alpha": 0.10},
    "precision": {**BASE, "mode": "bounded", "alpha": 0.01},
    "scalable": {**BASE, "mode": "hybrid", "alpha": 0.05, "max_conds_dim": 2, "max_parents": 4},
    "sparse_var": {**BASE, "mode": "sparse_var", "alpha": 0.05},
    "granger_mv": {**BASE, "mode": "granger", "alpha": 0.05},
    "v2_selected_diff": {**BASE, "mode": "bounded", "alpha": 0.10, "_preprocess": "diff"},
}


def child(dataset, name):
    sys.path.insert(0, str(ROOT / "scripts"))
    import numpy as np
    import psutil
    from common import graph_metrics, make_dataset, pairs_from_result, to_matrices
    from run_cipcad import load_te, load_uf

    from causaltwin.discovery_v2 import DiscoveryConfigV2, discover_v2

    info = load_te() if dataset == "TE" else load_uf()
    cfg = dict(CFGS[name])
    pre = cfg.pop("_preprocess", None)
    segs = info["segments"]
    if pre == "diff":
        segs = [np.diff(s, axis=0) for s in segs if len(s) > 5]
    names = info["names"]
    idx = {n: i for i, n in enumerate(names)}
    ds = make_dataset(dataset, names, segs)
    t0, c0 = time.perf_counter(), time.process_time()
    res = discover_v2(ds, DiscoveryConfigV2(**cfg))
    wall, cpu = time.perf_counter() - t0, time.process_time() - c0
    triples, und = pairs_from_result(res, idx)
    d, u = to_matrices(triples, und, len(names))
    out = {"status": "ok", "wall_s": wall, "cpu_s": cpu, "peak_mb": psutil.Process().memory_info().peak_wset / 2**20, "tau_max": res.config.get("tau_max"), "n_est_directed": int(d.sum()),
           "n_unoriented": int(np.triu(u, 1).sum()), "n_lagged_edges": int(sum(1 for e in res.edges if e.lag > 0)), "metrics": {}}
    n = len(names)
    for g, gt in info["gts"].items():
        m = graph_metrics(gt, d, u)
        sk = np.triu(gt | gt.T, 1).sum() / (n * (n - 1) / 2)
        m["complete_graph_skel_f1"] = 2 * sk / (1 + sk)
        out["metrics"][g] = m
    print(json.dumps(out, default=float))


def main():
    done = set()
    if OUT.exists():
        done = {(json.loads(l)["dataset"], json.loads(l)["config"]) for l in open(OUT)}
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    for dataset in ("TE", "UF"):
        for name in CFGS:
            if (dataset, name) in done:
                continue
            t0 = time.time()
            try:
                p = subprocess.run([sys.executable, __file__, "child", dataset, name], capture_output=True, text=True, timeout=LIMIT_S, env=env)
                line = [l for l in p.stdout.splitlines() if l.startswith("{")]
                rec = json.loads(line[-1]) if line else {"status": "error", "stderr": p.stderr[-400:]}
            except subprocess.TimeoutExpired:
                rec = {"status": "timeout", "wall_s": time.time() - t0, "limit_s": LIMIT_S}
            rec.update({"dataset": dataset, "config": name})
            with open(OUT, "a") as f:
                f.write(json.dumps(rec, default=float) + "\n")
            m = rec.get("metrics", {})
            print(dataset, name, rec["status"], round(rec.get("wall_s", 0), 1), "s", {g: (round(v["dir_f1"], 3), round(v["skel_f1"], 3)) for g, v in m.items()}, flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        child(sys.argv[2], sys.argv[3])
    else:
        main()
