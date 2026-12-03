"""CausalTime (medical, traffic, pm25): discovery-only validation.

Phase 1 launches each PCMCI+ evaluation as its own process under a hard wall-clock budget; a job that does not finish is recorded as a timeout, not dropped.
Phase 2 scores (ground truth is read only here): AUROC / AUPRC of edge scores plus thresholded graph metrics, for PCMCI+, lagged-regression Granger and lagged correlation.

Configurations (all reported):
  frozen      : tau_max=3, alpha=0.01, all 2N channels given to every method        (pre-registered primary)
  tau1        : tau_max=1, alpha=0.01, all 2N channels                               (pre-registered sensitivity)
  targets_tau3: tau_max=3, alpha=0.01, only the first N (target) channels            (post-hoc, added after the primary run did not terminate; labelled as such)
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, auc_scores, granger_pvalues, graph_metrics, lagged_corr_scores

D = ROOT / "data" / "causaltime" / "ver1" / "causaltime_gen_ver1.0"
JOBS = ROOT / "results" / "causaltime_jobs"
OUT = ROOT / "results" / "causaltime_results.json"
BUDGET_S = int(os.environ.get("CT_BUDGET_S", 3000))
WORKERS = int(os.environ.get("CT_WORKERS", 20))
ALL = ["medical", "traffic", "pm25"]
CONFIGS = {"frozen": (3, "all"), "tau1": (1, "all"), "targets_tau3": (3, "targets")}
SUBSETS = {"full": (0, 480), **{f"fold{f}": (f * 96, (f + 1) * 96) for f in range(5)}}
ALPHA = 0.01


def job_key(name, cfg, sub):
    return f"{name}__{cfg}__{sub}"


def launch(todo):
    py = sys.executable
    running, pending = {}, list(todo)
    while pending or running:
        while pending and len(running) < WORKERS:
            name, cfg, sub = pending.pop(0)
            tau, ch = CONFIGS[cfg]
            lo, hi = SUBSETS[sub]
            n_targets = np.load(D / name / "graph.npy").shape[0]
            out = JOBS / f"{job_key(name, cfg, sub)}.npz"
            p = subprocess.Popen([py, str(Path(__file__).with_name("ct_job.py")), name, str(tau), ch, str(lo), str(hi), str(out), str(n_targets)],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            running[(name, cfg, sub)] = (p, time.time(), out)
            print("start", job_key(name, cfg, sub), flush=True)
        time.sleep(5)
        for key, (p, t0, out) in list(running.items()):
            done = p.poll() is not None
            over = time.time() - t0 > BUDGET_S
            if done and out.with_suffix(".json").exists():
                print("done", job_key(*key), round(time.time() - t0), "s", flush=True)
                del running[key]
            elif done:
                out.with_suffix(".json").write_text(json.dumps({"status": "error", "returncode": p.returncode}))
                print("error", job_key(*key), flush=True)
                del running[key]
            elif over:
                p.kill()
                p.wait()
                out.with_suffix(".json").write_text(json.dumps({"status": "timeout", "budget_s": BUDGET_S}))
                print("timeout", job_key(*key), flush=True)
                del running[key]


def baselines(data, tau, sel, n):
    segs = [data[i] for i in sel]
    nv = segs[0].shape[1]
    t0 = time.perf_counter()
    gp, _ = granger_pvalues(segs, tau)
    g_rt = time.perf_counter() - t0
    g_bin = (gp < ALPHA / (nv * (nv - 1))) & ~np.eye(nv, dtype=bool)
    return {"Granger": (-np.log10(np.clip(gp, 1e-300, 1)), g_bin, np.zeros_like(g_bin), g_rt),
            "Lagged correlation": (lagged_corr_scores(segs, tau), None, None, 0.0)}


def score(methods, H, n):
    mask = ~np.eye(n, dtype=bool)
    out = {}
    for orient, gt in (("H[i,j]=i->j", H.astype(bool)), ("transposed", H.T.astype(bool))):
        out[orient] = {}
        for m, val in methods.items():
            if val is None:
                out[orient][m] = {"status": "not completed within budget"}
                continue
            sc, d, u, rt = val
            auroc, auprc = auc_scores(sc[:n, :n], gt, mask)
            r = {"status": "ok", "AUROC": auroc, "AUPRC": auprc, "runtime_s": rt}
            if d is not None:
                r.update(graph_metrics(gt, d[:n, :n], u[:n, :n]))
            out[orient][m] = r
        out[orient]["Random (expected)"] = {"AUROC": 0.5, "AUPRC": float((gt & mask).sum() / mask.sum())}
    return out


def aggregate(names):
    res = {"frozen_primary": {"tau_max": 3, "alpha": ALPHA}, "budget_s_per_pcmci_job": BUDGET_S, "configs": {k: {"tau_max": v[0], "channels": v[1]} for k, v in CONFIGS.items()}, "datasets": {}}
    for name in names:
        data = np.load(D / name / "gen_data.npy").astype(float)
        H = np.load(D / name / "graph.npy")
        n = H.shape[0]
        meta = {"samples": data.shape[0], "steps": data.shape[1], "channels": data.shape[2], "targets_N": n,
                "gt_edges_offdiag": int((H.astype(bool) & ~np.eye(n, dtype=bool)).sum()),
                "nature": "generative model fitted to real data; ground-truth graph by construction (semi-synthetic)"}
        res["datasets"][name] = {"meta": meta, "configs": {}}
        for cfg, (tau, ch) in CONFIGS.items():
            dd = data[:, :, :n] if ch == "targets" else data
            res["datasets"][name]["configs"][cfg] = {}
            for sub, (lo, hi) in SUBSETS.items():
                meth = baselines(dd, tau, range(lo, hi), n)
                stat = json.loads((JOBS / f"{job_key(name, cfg, sub)}.json").read_text()) if (JOBS / f"{job_key(name, cfg, sub)}.json").exists() else {"status": "missing"}
                if stat["status"] == "ok":
                    z = np.load(JOBS / f"{job_key(name, cfg, sub)}.npz")
                    meth = {"PCMCI+": (z["score"], z["d"], z["u"], stat["runtime_s"]), **meth}
                else:
                    meth = {"PCMCI+": None, **meth}
                entry = score(meth, H, n)
                entry["pcmci_job"] = stat
                res["datasets"][name]["configs"][cfg][sub] = entry
    json.dump(res, open(OUT, "w"), indent=1, default=float)
    print("saved", OUT)


def main():
    args = sys.argv[1:]
    names = [a for a in args if a in ALL] or ALL
    JOBS.mkdir(exist_ok=True)
    if "aggregate" not in args:
        todo = [(n, c, s) for s in ["full", "fold0", "fold1", "fold2", "fold3", "fold4"] for c in CONFIGS for n in names if not (JOBS / f"{job_key(n, c, s)}.json").exists()]
        print(len(todo), "jobs, budget", BUDGET_S, "s each, workers", WORKERS, flush=True)
        launch(todo)
    aggregate(names)


if __name__ == "__main__":
    main()
