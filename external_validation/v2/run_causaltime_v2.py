"""Exploratory V2 discovery on CausalTime under a predefined CPU budget (one worker, hard per-job limit, resumable). All channels are given (the preregistered default); only the first N x N block is scored.
Usage: python v2/run_causaltime_v2.py <subset: fold0..fold4|full> [config ...]
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
OUT = ROOT / "results" / "v2" / "causaltime_v2.jsonl"
JOBS = ROOT / "results" / "v2" / "causaltime_jobs"
LIMIT_S = int(os.environ.get("CT_V2_LIMIT_S", 600))
D = ROOT / "data" / "causaltime" / "ver1" / "causaltime_gen_ver1.0"
BASE = dict(tau_max="auto", tau_cap=3, max_conds_dim=2, stack_segments=True)
CFGS = {
    "scalable": {**BASE, "mode": "hybrid", "alpha": 0.05, "max_parents": 4, "max_contemp": 3},
    "sparse_var": {**BASE, "mode": "sparse_var", "alpha": 0.05},
    "granger_mv": {**BASE, "mode": "granger", "alpha": 0.05},
}
SUBSETS = {"full": (0, 480), **{f"fold{f}": (f * 96, (f + 1) * 96) for f in range(5)}}


def child(name, cfg_name, sub, out):
    import numpy as np
    import psutil
    from common import make_dataset

    from causaltwin.discovery_v2 import DiscoveryConfigV2, discover_v2

    data = np.load(D / name / "gen_data.npy").astype(float)
    lo, hi = SUBSETS[sub]
    nv = data.shape[2]
    names = [f"v{i}" for i in range(nv)]
    ds = make_dataset("ct", names, [data[i] for i in range(lo, hi)])
    t0, c0 = time.perf_counter(), time.process_time()
    res = discover_v2(ds, DiscoveryConfigV2(**CFGS[cfg_name]))
    idx = {n: i for i, n in enumerate(names)}
    score = np.zeros((nv, nv))
    d = np.zeros((nv, nv), bool)
    u = np.zeros((nv, nv), bool)
    for e in res.edges:
        i, j = idx[e.source], idx[e.target]
        if i != j:
            d[i, j] = True
            score[i, j] = max(score[i, j], abs(e.strength))
    for e in res.unoriented:
        i, j = idx[e.source], idx[e.target]
        u[i, j] = u[j, i] = True
        score[i, j] = max(score[i, j], abs(e.strength))
        score[j, i] = max(score[j, i], abs(e.strength))
    np.savez(out, score=score, d=d, u=u)
    print(json.dumps({"status": "ok", "wall_s": time.perf_counter() - t0, "cpu_s": time.process_time() - c0, "peak_mb": psutil.Process().memory_info().peak_wset / 2**20, "tau_max": res.config.get("tau_max"),
                      "screened": res.config.get("screened_lagged_candidates")}))


def score_job(name, npz):
    import numpy as np
    from common import auc_scores, graph_metrics

    H = np.load(D / name / "graph.npy")
    n = H.shape[0]
    z = np.load(npz)
    mask = ~np.eye(n, dtype=bool)
    out = {}
    for orient, gt in (("H[i,j]=i->j", H.astype(bool)), ("transposed", H.T.astype(bool))):
        a, p = auc_scores(z["score"][:n, :n], gt, mask)
        out[orient] = {"AUROC": a, "AUPRC": p, **graph_metrics(gt, z["d"][:n, :n], z["u"][:n, :n])}
    return out


def main():
    sub = sys.argv[1]
    cfgs = sys.argv[2:] or list(CFGS)
    JOBS.mkdir(parents=True, exist_ok=True)
    done = set()
    if OUT.exists():
        done = {(r["dataset"], r["config"], r["subset"]) for r in map(json.loads, open(OUT))}
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    for name in ("medical", "traffic", "pm25"):
        for cfg in cfgs:
            if (name, cfg, sub) in done:
                continue
            npz = JOBS / f"{name}__{cfg}__{sub}.npz"
            t0 = time.time()
            try:
                p = subprocess.run([sys.executable, __file__, "child", name, cfg, sub, str(npz)], capture_output=True, text=True, timeout=LIMIT_S, env=env)
                line = [l for l in p.stdout.splitlines() if l.startswith("{")]
                rec = json.loads(line[-1]) if line else {"status": "error", "stderr": p.stderr[-400:]}
            except subprocess.TimeoutExpired:
                rec = {"status": "timeout", "wall_s": time.time() - t0, "limit_s": LIMIT_S}
            rec.update({"dataset": name, "config": cfg, "subset": sub})
            if rec["status"] == "ok":
                rec["scores"] = score_job(name, npz)
            with open(OUT, "a") as f:
                f.write(json.dumps(rec, default=float) + "\n")
            s = rec.get("scores", {}).get("H[i,j]=i->j", {})
            print(name, cfg, sub, rec["status"], round(rec.get("wall_s", 0), 1), "s", {k: round(s[k], 3) for k in ("AUROC", "AUPRC", "dir_f1") if k in s}, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "child":
        child(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    else:
        main()
