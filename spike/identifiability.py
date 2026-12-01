"""Prototype hidden-confounder check on top of the spike sweep.

After PCMCI+ and a per-node regression on discovered parents, residuals of variables that share an
unobserved cause stay cross-correlated at some lag. Any significant residual cross-correlation
(Bonferroni over all ordered pairs and lags 0..tau_max) flags the pair as 'possibly confounded'.
Evaluated on the sweep grid: detection rate when C is hidden vs false-alarm rate when all variables are observed.
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import json
import time
from itertools import product
from multiprocessing import Pool

import numpy as np
from scipy.stats import norm
from sklearn.linear_model import LinearRegression

import spike
import sweep
from spike import IDX, NAMES, DECOY, FAILURE

TAU_MAX = 3
ALPHA = 0.05


def residuals(X, keep, lagged):
    T = X.shape[0]
    res = np.zeros((T - TAU_MAX, len(keep)))
    pos = {g: k for k, g in enumerate(keep)}
    for g in keep:
        ps = sorted((i, tau) for i, j, tau in lagged if j == g)
        y = X[TAU_MAX:, g]
        if not ps:
            res[:, pos[g]] = y - y.mean()
            continue
        F = np.column_stack([X[TAU_MAX - tau : T - tau, i] for i, tau in ps])
        reg = LinearRegression(fit_intercept=False).fit(F, y)
        res[:, pos[g]] = y - reg.predict(F)
    return res


def flagged_pairs(res, keep):
    n, m = res.shape
    tests = []
    for a, b in product(range(m), repeat=2):
        for lag in range(0, TAU_MAX + 1):
            if lag == 0 and a >= b:
                continue
            if lag > 0 and a == b:
                continue
            x, y = res[: n - lag, a], res[lag:, b]
            r = float(np.corrcoef(x, y)[0, 1])
            z = abs(r) * np.sqrt(n - lag - 2)
            tests.append((keep[a], keep[b], lag, r, 2 * norm.sf(z)))
    thr = ALPHA / len(tests)
    return [(i, j, lag, r) for i, j, lag, r, p in tests if p < thr]


def one(args):
    seed, T, cond = args
    X = spike.simulate(spike.true_model(), T, seed=1000 + seed)
    keep = list(range(len(NAMES))) if cond == "observed" else [i for i in range(len(NAMES)) if NAMES[i] != "C"]
    lagged, _ = sweep.discover_subset(X, keep)
    flags = flagged_pairs(residuals(X, keep, lagged), keep)
    d, f = IDX[DECOY], IDX[FAILURE]
    df_flag = any({i, j} == {d, f} for i, j, _, _ in flags)
    f_flag = any(f in (i, j) for i, j, _, _ in flags)
    return {"seed": seed, "T": T, "cond": cond, "n_flags": len(flags), "any_flag": len(flags) > 0,
            "DF_flag": bool(df_flag), "F_flag": bool(f_flag),
            "flags": [(NAMES[i], NAMES[j], lag, round(r, 3)) for i, j, lag, r in flags]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--lengths", type=int, nargs="+", default=[500, 1000, 2000, 5000])
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--out", default="ident")
    a = ap.parse_args()
    jobs = [(s, T, c) for c in ("observed", "hidden_C") for T in a.lengths for s in range(a.seeds)]
    t0 = time.time()
    rows = []
    with Pool(a.workers) as pool, open(f"{a.out}_raw.jsonl", "w") as fh:
        for r in pool.imap_unordered(one, jobs, chunksize=1):
            rows.append(r)
            fh.write(json.dumps(r) + "\n")
            fh.flush()
            print(f"[{len(rows)}/{len(jobs)}] {r['cond']} T={r['T']} s={r['seed']} flags={r['n_flags']} t={time.time()-t0:.0f}s", flush=True)
    summ = []
    for cond in ("observed", "hidden_C"):
        for T in a.lengths:
            rs = [r for r in rows if r["cond"] == cond and r["T"] == T]
            n = len(rs)
            row = {"cond": cond, "T": T, "n": n}
            for key in ("any_flag", "F_flag", "DF_flag"):
                k = sum(r[key] for r in rs)
                row[key] = k / n
                row[key + "_ci95"] = sweep.wilson(k, n)
            row["mean_flags"] = float(np.mean([r["n_flags"] for r in rs]))
            summ.append(row)
    with open(f"{a.out}_summary.json", "w") as fh:
        json.dump(summ, fh, indent=2)
    for r in summ:
        print(r["cond"], r["T"], "any", r["any_flag"], "F", r["F_flag"], "D-F", r["DF_flag"],
              [round(x, 2) for x in r["DF_flag_ci95"]], "meanflags", round(r["mean_flags"], 1))


if __name__ == "__main__":
    main()
