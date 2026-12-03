"""DoTime dot-Identifiability-v1 (1.2.0): lag-resolved discovery and interventional / counterfactual validation of the fitted SCM.

Workers receive only x_obs, the intervention specification and the query indices. Ground truth (graph, y_true) stays in the parent.
"""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, granger_baseline, corr_baseline, make_dataset, run_pcmci  # noqa: E402

import numpy as np
import torch
from joblib import Parallel, delayed

from causaltwin.scm import SCM, Z_CLIP

PER_STRUCT = int(os.environ.get("DOTIME_PER_STRUCT", 100))
OUT = ROOT / "results" / "dotime_results.json"
OUT_EPS = ROOT / "results" / "dotime_episodes.jsonl"
N_PATHS = 500


def _z(scm, x):
    return (x - scm.mu) / scm.sd


def predict_interventional(scm, xk, onset, a, v, qrow, qvar, seed):
    L = scm.maxlag
    if onset < L:
        return None
    z = _z(scm, xk)
    nv = scm.V
    rng = np.random.default_rng(seed)
    P = N_PATHS
    H = np.zeros((L + 1, P, nv))
    for lag in range(1, L + 1):
        H[lag] = z[onset - lag]
    vz = (v - scm.mu[a]) / scm.sd[a]
    steps = qrow - onset + 1
    cur = None
    for t in range(steps):
        e = scm.resid[rng.integers(0, len(scm.resid), size=P)]
        new = np.zeros((P, nv))
        H[0] = new
        for j in scm.order:
            val = scm._predict_node(j, H) + e[:, j]
            if t == 0 and j == a:
                val = np.full(P, vz)
            val = np.clip(val, -Z_CLIP, Z_CLIP)
            new[:, j] = val
            H[0, :, j] = val
        cur = new.copy()
        H[1:] = np.concatenate([new[None], H[1:-1]], axis=0)
    y = cur[:, qvar] * scm.sd[qvar] + scm.mu[qvar]
    return float(y.mean()), float(np.quantile(y, 0.05)), float(np.quantile(y, 0.95))


def predict_counterfactual(scm, xk, onset, a, v, qrow, qvar):
    L = scm.maxlag
    if onset < L:
        return None
    z = _z(scm, xk)
    T = qrow + 1
    z = z[:T]
    nv = scm.V
    U = np.zeros((T, nv))
    for t in range(L, T):
        H = np.zeros((L + 1, 1, nv))
        for lag in range(1, L + 1):
            H[lag, 0] = z[t - lag]
        H[0, 0] = z[t]
        for j in range(nv):
            U[t, j] = z[t, j] - scm._predict_node(j, H)[0]
    vz = (v - scm.mu[a]) / scm.sd[a]
    cf = z.copy()
    for t in range(onset, T):
        H = np.zeros((L + 1, 1, nv))
        for lag in range(1, L + 1):
            H[lag, 0] = cf[t - lag]
        for j in scm.order:
            val = vz if (t == onset and j == a) else np.clip(scm._predict_node(j, H)[0] + U[t, j], -Z_CLIP, Z_CLIP)
            cf[t, j] = val
            H[0, 0, j] = val
    return float(cf[qrow, qvar] * scm.sd[qvar] + scm.mu[qvar])


def work(task):
    k, x, a, onset, v, qrow, qvar = task
    t_all = time.perf_counter()
    keep = np.flatnonzero(x.std(0) > 1e-9)
    xk = x[:, keep]
    names = [f"v{i}" for i in keep]
    pos = {int(c): i for i, c in enumerate(keep)}
    ds = make_dataset(f"ep{k}", names, [xk])
    res, rt = run_pcmci(ds, 3, 0.01)
    idx = {n: i for i, n in enumerate(names)}
    triples = sorted({(int(keep[idx[e.source]]), int(keep[idx[e.target]]), int(e.lag)) for e in res.edges if e.source != e.target})
    und = sorted({(int(keep[min(idx[e.source], idx[e.target])]), int(keep[max(idx[e.source], idx[e.target])])) for e in res.unoriented})
    nv = len(keep)
    segs = [xk]
    gk, bl, _ = granger_baseline(segs, 3, 0.01)
    gran = sorted((int(keep[i]), int(keep[j]), int(bl[i, j])) for i in range(nv) for j in range(nv) if gk[i, j])
    cm = corr_baseline(segs, 3, 0.01)
    corr_pairs = sorted((int(keep[i]), int(keep[j])) for i in range(nv) for j in range(i + 1, nv) if cm[i, j])
    out = {"k": k, "n_obs_vars": nv, "discovery_runtime_s": rt, "triples": triples, "unoriented": und, "granger": gran, "corr": corr_pairs, "pred": {}}
    parents = res.lagged_parents()
    for variant in (False, True):
        scm = SCM(names, parents, use_contemporaneous=variant).fit(segs)
        a_, q_ = pos[a], pos[qvar]
        r_int = predict_interventional(scm, xk, onset, a_, v, qrow, q_, seed=k)
        r_cf = predict_counterfactual(scm, xk, onset, a_, v, qrow, q_)
        out["pred"]["lag0" if variant else "frozen"] = {"int": r_int, "cf": r_cf}
    out["total_s"] = time.perf_counter() - t_all
    return out


def main():
    from dotime.benchmarks import BenchmarkSuite, load_benchmark
    from dotime import baselines as B
    from dotime.evaluation import query_obs_levels

    os.environ.setdefault("DOTIME_CACHE", str(ROOT / "data" / "dotime_cache"))
    suite = load_benchmark("dot-Identifiability-v1")
    eps, per = [], {}
    for ep in suite:
        c = per.get(ep.structure, 0)
        if c < PER_STRUCT:
            per[ep.structure] = c + 1
            eps.append(ep)
    print(len(eps), "episodes", per, flush=True)
    tasks = []
    for k, ep in enumerate(eps):
        a = int(ep.intervention.targets[0])
        onset = int(min(ep.intervention.times))
        qrow = int(ep.query_time_idx[0])
        tasks.append((k, ep.x_obs.numpy().astype(float), a, onset, float(np.asarray(ep.intervention.values).reshape(-1)[0]), qrow, int(ep.query_target[0])))
    t0 = time.perf_counter()
    outs = Parallel(n_jobs=min(20, os.cpu_count() or 4), verbose=5)(delayed(work)(t) for t in tasks)
    print("workers done", round(time.perf_counter() - t0, 1), "s", flush=True)
    base_names = ["Zero", "Mean", "AR1", "VAR-OLS", "NaiveOLS", "PCMCI+", "Oracle"]
    rows = []
    bl = {}
    for bn in base_names:
        try:
            bl[bn] = B.get(bn)
        except Exception as e:
            print("baseline unavailable", bn, e)
    for k, (ep, o) in enumerate(zip(eps, outs)):
        yobs = float(query_obs_levels(ep)[0])
        row = {"k": k, "structure": ep.structure, "y_true": float(ep.y_true[0]), "y_obs": yobs, "onset": int(min(ep.intervention.times)),
               "query_offset": int(ep.query_time_idx[0]) - int(min(ep.intervention.times)),
               "graph": ep.metadata["graph"], "obs_vars": o["n_obs_vars"], "discovery_runtime_s": o["discovery_runtime_s"],
               "triples": o["triples"], "unoriented": o["unoriented"], "granger": o["granger"], "corr": o["corr"], "pred": o["pred"], "baseline_pred": {}}
        for bn, b in bl.items():
            try:
                row["baseline_pred"][bn] = float(b.predict(ep).reshape(-1)[0])
            except Exception as e:
                row["baseline_pred"][bn] = None
        rows.append(row)
    OUT.parent.mkdir(exist_ok=True)
    with open(OUT_EPS, "w") as f:
        for r in rows:
            f.write(json.dumps(r, default=float) + "\n")
    print("saved", OUT_EPS, len(rows))


if __name__ == "__main__":
    main()
