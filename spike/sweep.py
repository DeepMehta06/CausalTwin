"""Robustness sweep for the CausalTwin spike: seeds x history length, plus a hidden-confounder condition.

Conditions: 'observed' (all 15 variables visible) and 'hidden_C' (confounder C removed before discovery).
Reports mean/SD of edge F1, decoy-link rate with Wilson 95% CI, and do(L1) sign/magnitude error.
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import json
import sys
import time
from multiprocessing import Pool

import numpy as np

import spike
from spike import IDX, NAMES, DECOY, FAILURE

SEEDS = list(range(20))
LENGTHS = [500, 1000, 2000, 5000]


def discover_subset(X, keep, tau_max=3, alpha=0.01):
    from tigramite import data_processing as pp
    from tigramite.independence_tests.parcorr import ParCorr
    from tigramite.pcmci import PCMCI

    names = [NAMES[i] for i in keep]
    df = pp.DataFrame(X[:, keep], var_names=names)
    p = PCMCI(dataframe=df, cond_ind_test=ParCorr(significance="analytic"), verbosity=0)
    g = p.run_pcmciplus(tau_min=0, tau_max=tau_max, pc_alpha=alpha)["graph"]
    lagged, contemp = set(), set()
    for a in range(len(keep)):
        for b in range(len(keep)):
            for tau in range(g.shape[2]):
                s = g[a, b, tau]
                if s == "":
                    continue
                if tau == 0:
                    if s == "-->":
                        contemp.add((keep[a], keep[b]))
                elif s == "-->":
                    lagged.add((keep[a], keep[b], tau))
    return lagged, contemp


def one_run(args):
    seed, T, cond = args
    X = spike.simulate(spike.true_model(), T, seed=1000 + seed)
    keep = list(range(len(NAMES))) if cond == "observed" else [i for i in range(len(NAMES)) if NAMES[i] != "C"]
    lagged, contemp = discover_subset(X, keep)
    truth = {e for e in spike.true_edges() if e[0] in keep and e[1] in keep}
    f1, p, r, tp, fp, fn = spike.f1(lagged, truth)
    d, f = IDX[DECOY], IDX[FAILURE]
    decoy_linked = any(i == d and j == f for i, j, _ in lagged) or ((d, f) in contemp)
    out = {"seed": seed, "T": T, "cond": cond, "f1": f1, "precision": p, "recall": r, "decoy_linked": bool(decoy_linked)}
    if cond == "observed":
        parents, resid = spike.fit_scm(X, lagged)
        true_eff = spike.do_effect(spike.true_model(), "L1", 1.0, T=8000, seed=seed)
        est_eff = spike.do_effect(parents, "L1", 1.0, resid=resid, T=8000, seed=seed)
        d_est = spike.do_effect(parents, "D", 1.0, resid=resid, T=8000, seed=seed)
        out.update(
            l1_true=true_eff,
            l1_est=est_eff,
            l1_sign_ok=bool(np.sign(true_eff) == np.sign(est_eff)),
            l1_rel_err=abs(est_eff - true_eff) / abs(true_eff),
            decoy_est_effect=d_est,
        )
    return out


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"),) * 2
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return float(c - h), float(c + h)


def summarize(rows):
    table = []
    for cond in ("observed", "hidden_C"):
        for T in LENGTHS:
            rs = [r for r in rows if r["cond"] == cond and r["T"] == T]
            n = len(rs)
            f1s = np.array([r["f1"] for r in rs])
            k = sum(r["decoy_linked"] for r in rs)
            row = {
                "cond": cond,
                "T": T,
                "n": n,
                "f1_mean": float(f1s.mean()),
                "f1_sd": float(f1s.std(ddof=1)),
                "f1_min": float(f1s.min()),
                "frac_f1_ge_0.7": float((f1s >= 0.7).mean()),
                "decoy_link_rate": k / n,
                "decoy_link_ci95": wilson(k, n),
            }
            if cond == "observed":
                errs = np.array([r["l1_rel_err"] for r in rs])
                ks = sum(r["l1_sign_ok"] for r in rs)
                k25 = int((errs <= 0.25).sum())
                row.update(
                    l1_sign_ok_rate=ks / n,
                    l1_within25_rate=k25 / n,
                    l1_within25_ci95=wilson(k25, n),
                    l1_rel_err_median=float(np.median(errs)),
                    l1_rel_err_p90=float(np.quantile(errs, 0.9)),
                    decoy_est_effect_absmean=float(np.mean([abs(r["decoy_est_effect"]) for r in rs])),
                )
            table.append(row)
    return table


def load_done(path):
    rows = []
    if os.path.exists(path):
        with open(path) as fh:
            for line in fh:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    return rows


def main():
    global SEEDS, LENGTHS
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--lengths", type=int, nargs="+", default=LENGTHS)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--out", default="sweep")
    a = ap.parse_args()
    SEEDS, LENGTHS = list(range(a.seeds)), list(a.lengths)
    raw = f"{a.out}_raw.jsonl"
    rows = load_done(raw)
    done = {(r["seed"], r["T"], r["cond"]) for r in rows}
    jobs = [(s, T, c) for c in ("observed", "hidden_C") for T in LENGTHS for s in SEEDS if (s, T, c) not in done]
    total = len(jobs) + len(rows)
    print(f"{len(rows)} done, {len(jobs)} to run, workers={a.workers}", flush=True)
    t0 = time.time()
    if jobs:
        with Pool(a.workers) as pool, open(raw, "a") as fh:
            for r in pool.imap_unordered(one_run, jobs, chunksize=1):
                rows.append(r)
                fh.write(json.dumps(r) + "\n")
                fh.flush()
                print(f"[{len(rows)}/{total}] {r['cond']} T={r['T']} seed={r['seed']} f1={r['f1']:.2f} t={time.time() - t0:.0f}s", flush=True)
    table = summarize(rows)
    with open(f"{a.out}_summary.json", "w") as fh:
        json.dump(table, fh, indent=2)
    print(json.dumps(table, indent=2))


if __name__ == "__main__":
    sys.exit(main())
