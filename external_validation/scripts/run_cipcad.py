"""CIPCaD-Bench (Tennessee Eastman, Ultra-Processed Food): causal discovery validation with the frozen CausalTwin discovery engine."""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (ROOT, corr_baseline, granger_baseline, graph_metrics, make_dataset, pairs_from_result, run_pcmci, to_matrices)

D = ROOT / "data" / "cipcad"
OUT = ROOT / "results" / "cipcad_results.json"
N_RERUN = 10
SENS = [(1, 0.01), (5, 0.01), (3, 0.05)]


def load_te():
    df = pd.read_csv(D / "TenneseeEastman" / "datasetTE.csv", index_col=0)
    names = list(df.columns)
    gt33 = np.loadtxt(D / "TenneseeEastman" / "TEGroundTruth.txt", dtype=int).astype(bool)
    ix = [int(c[1:]) - 1 for c in names]
    gt = gt33[np.ix_(ix, ix)]
    return {"name": "TE", "names": names, "segments": [df.values.astype(float)], "gts": {"TE": gt}, "block": 150,
            "nature": "independently developed process simulator, expert graph", "gt_edges_full": int(gt33.sum()), "gt_edges_induced": int(gt.sum())}


def load_uf():
    df = pd.read_csv(D / "UltraProcessed_Food" / "DatasetUF.csv")
    t = pd.to_datetime(df.DateTime)
    gap = (t.diff().dt.total_seconds() / 60 > 5).values
    cut = np.flatnonzero(gap)
    names = [c for c in df.columns if c != "DateTime"]
    vals = df[names].values.astype(float)
    segs = [s for s in np.split(vals, cut) if len(s) >= 30]
    g1 = np.loadtxt(D / "UltraProcessed_Food" / "UFGroundTruth.txt", dtype=int).astype(bool)
    g2 = np.loadtxt(D / "UltraProcessed_Food" / "UFIMDGroundTruth.txt", dtype=int).astype(bool)
    return {"name": "UF", "names": names, "segments": segs, "gts": {"UF": g1, "UFIMD": g2}, "block": 500,
            "nature": "real plant observations, expert graph", "n_segments": len(segs), "n_rows": int(sum(len(s) for s in segs))}


def block_subsample(segs, rng, block, frac=0.7):
    out = []
    for s in segs:
        nb = len(s) // block
        if nb < 2:
            out.append(s)
            continue
        keep = np.sort(rng.choice(nb, size=max(2, int(round(frac * nb))), replace=False))
        out += [s[b * block:(b + 1) * block] for b in keep]
    return out


def evaluate_methods(ds_info, segs, tau_max=3, alpha=0.01):
    names = ds_info["names"]
    idx = {n: i for i, n in enumerate(names)}
    n = len(names)
    ds = make_dataset(ds_info["name"], names, segs)
    res, rt = run_pcmci(ds, tau_max, alpha)
    triples, und = pairs_from_result(res, idx)
    d, u = to_matrices(triples, und, n)
    skel_k = int(np.triu(d | d.T | u, 1).sum())
    dir_k = int(d.sum())
    methods = {"CausalTwin (PCMCI+)": (d, u, {"runtime_s": rt, "n_unoriented": int(np.triu(u, 1).sum())})}
    t0 = time.perf_counter()
    cu = corr_baseline(segs, tau_max, alpha)
    methods["Correlation (Bonferroni)"] = (np.zeros((n, n), bool), cu, {"runtime_s": time.perf_counter() - t0})
    cum = corr_baseline(segs, tau_max, alpha, k_match=max(skel_k, 1))
    methods["Correlation (density-matched)"] = (np.zeros((n, n), bool), cum, {})
    t0 = time.perf_counter()
    gk, _, _ = granger_baseline(segs, tau_max, alpha)
    methods["Lagged-regression Granger (Bonferroni)"] = (gk, np.zeros((n, n), bool), {"runtime_s": time.perf_counter() - t0})
    gkm, _, _ = granger_baseline(segs, tau_max, alpha, k_match=max(dir_k, 1))
    methods["Lagged-regression Granger (density-matched)"] = (gkm, np.zeros((n, n), bool), {})
    out = {}
    for gname, gt in ds_info["gts"].items():
        out[gname] = {}
        for m, (md, mu, extra) in methods.items():
            r = graph_metrics(gt, md, mu)
            r.update(extra)
            out[gname][m] = r
        n_off = n * (n - 1)
        ngt = int((gt & ~np.eye(n, dtype=bool)).sum())
        k = skel_k
        sk_gt = int(np.triu(gt | gt.T, 1).sum())
        rp = sk_gt / (n * (n - 1) / 2)
        out[gname]["Random graph, same skeleton size (expected value)"] = {
            "skel_precision": rp, "skel_recall": min(1.0, k / (n * (n - 1) / 2)),
            "skel_f1": 2 * rp * (k / (n * (n - 1) / 2)) / (rp + k / (n * (n - 1) / 2)) if k else float("nan"),
            "dir_precision": ngt / n_off, "dir_recall": dir_k / n_off,
        }
    return out, {"n_est_directed": dir_k, "n_est_skeleton": skel_k, "warnings": res.warnings}, res


def main():
    results = {"frozen": {"tau_max": 3, "alpha": 0.01}, "datasets": {}}
    for loader in (load_te, load_uf):
        info = loader()
        meta = {k: v for k, v in info.items() if k not in ("segments", "gts")}
        meta["n_variables"] = len(info["names"])
        meta["gt_directed_edges"] = {k: int(v.sum()) for k, v in info["gts"].items()}
        print(info["name"], meta, flush=True)
        main_res, est_meta, res = evaluate_methods(info, info["segments"])
        edges = [{"source": e.source, "target": e.target, "lag": e.lag, "strength": e.strength, "pvalue": e.pvalue} for e in res.edges]
        sens = {}
        for tm, al in SENS:
            r, _, _ = evaluate_methods(info, info["segments"], tm, al)
            sens[f"tau_max={tm},alpha={al}"] = {g: r[g]["CausalTwin (PCMCI+)"] for g in r}
            print("  sens", tm, al, {g: round(sens[f'tau_max={tm},alpha={al}'][g]['dir_f1'], 3) for g in r}, flush=True)
        rng = np.random.default_rng(0)
        reruns = []
        for b in range(N_RERUN):
            sub = block_subsample(info["segments"], rng, info["block"])
            r, _, _ = evaluate_methods(info, sub)
            reruns.append({g: {m: {k: v for k, v in r[g][m].items() if k in ("dir_f1", "skel_f1", "dir_precision", "dir_recall", "skel_precision", "skel_recall", "SHD")} for m in r[g]} for g in r})
            print("  rerun", b, flush=True)
        results["datasets"][info["name"]] = {"meta": meta, "main": main_res, "estimate": est_meta, "pcmci_edges": edges, "sensitivity": sens, "reruns": reruns}
    OUT.parent.mkdir(exist_ok=True)
    json.dump(results, open(OUT, "w"), indent=1, default=float)
    print("saved", OUT)


if __name__ == "__main__":
    main()
