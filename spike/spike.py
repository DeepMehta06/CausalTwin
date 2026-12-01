"""CausalTwin 90-minute spike: simulator with known DAG, PCMCI+ recovery, SCM do() check.

The simulator is the hidden truth. Discovery and SCM fitting only see the generated logs.
Thresholds (edge F1 >= 0.7, decoy not a parent of failure, do() sign correct and magnitude within 25%)
are proposals, not literature values.
"""
import json
import sys
import time

import numpy as np
from sklearn.linear_model import LinearRegression

NAMES = ["L1", "L2", "L3", "M", "C", "D", "F", "A", "B", "E", "G", "H", "I", "J", "K"]
IDX = {n: i for i, n in enumerate(NAMES)}
N = len(NAMES)
AUTO = 0.5
NOISE_SD = 1.0

TRUE_LINKS = [
    ("L1", 1, "M", 0.6),
    ("M", 1, "F", 0.5),
    ("L2", 1, "F", -0.4),
    ("C", 1, "D", 0.7),
    ("C", 2, "F", 0.5),
    ("L3", 1, "A", 0.5),
    ("A", 1, "B", 0.4),
    ("E", 1, "G", 0.5),
    ("G", 1, "H", 0.4),
    ("B", 2, "I", 0.5),
    ("J", 1, "K", 0.6),
    ("K", 1, "F", 0.3),
]
LEVERS = ["L1", "L2", "L3"]
DECOY, FAILURE = "D", "F"


def true_model():
    parents = {n: [] for n in NAMES}
    for n in NAMES:
        parents[n].append((n, 1, AUTO))
    for s, lag, t, c in TRUE_LINKS:
        parents[t].append((s, lag, c))
    return parents


def simulate(parents, T, seed, do=None, burn=200, resid=None):
    rng = np.random.default_rng(seed)
    do = do or {}
    total = T + burn
    X = np.zeros((total, N))
    maxlag = 3
    for t in range(total):
        for n in NAMES:
            j = IDX[n]
            if n in do:
                X[t, j] = do[n]
                continue
            if t < maxlag:
                X[t, j] = rng.normal(0, NOISE_SD)
                continue
            v = sum(c * X[t - lag, IDX[s]] for s, lag, c in parents[n])
            if resid is None:
                v += rng.normal(0, NOISE_SD)
            else:
                v += resid[n][rng.integers(len(resid[n]))]
            X[t, j] = v
    return X[burn:]


def true_edges():
    return {(IDX[s], IDX[t], lag) for s, lag, t, _ in TRUE_LINKS} | {
        (IDX[n], IDX[n], 1) for n in NAMES
    }


def discover(X, tau_max=3, alpha=0.01):
    from tigramite import data_processing as pp
    from tigramite.independence_tests.parcorr import ParCorr
    from tigramite.pcmci import PCMCI

    df = pp.DataFrame(X, var_names=NAMES)
    pcmci = PCMCI(dataframe=df, cond_ind_test=ParCorr(significance="analytic"), verbosity=0)
    res = pcmci.run_pcmciplus(tau_min=0, tau_max=tau_max, pc_alpha=alpha)
    graph = res["graph"]
    lagged, contemp = set(), []
    for i in range(N):
        for j in range(N):
            for tau in range(graph.shape[2]):
                g = graph[i, j, tau]
                if g == "":
                    continue
                if tau == 0:
                    if g in ("-->",):
                        contemp.append((i, j))
                    continue
                if g == "-->":
                    lagged.add((i, j, tau))
    return lagged, contemp


def f1(found, truth):
    tp = len(found & truth)
    fp = len(found - truth)
    fn = len(truth - found)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return (2 * p * r / (p + r) if p + r else 0.0), p, r, tp, fp, fn


def fit_scm(X, lagged):
    parents = {n: [] for n in NAMES}
    resid = {}
    T = X.shape[0]
    maxlag = 3
    for n in NAMES:
        j = IDX[n]
        ps = sorted((i, tau) for i, jj, tau in lagged if jj == j)
        if not ps:
            resid[n] = X[maxlag:, j] - X[maxlag:, j].mean()
            continue
        feats = np.column_stack([X[maxlag - tau : T - tau, i] for i, tau in ps])
        y = X[maxlag:, j]
        reg = LinearRegression(fit_intercept=False).fit(feats, y)
        resid[n] = y - reg.predict(feats)
        parents[n] = [(NAMES[i], tau, float(c)) for (i, tau), c in zip(ps, reg.coef_)]
    return parents, resid


def do_effect(parents, var, delta, resid=None, T=20000, seed=7):
    base = simulate(parents, T, seed, resid=resid)
    mean_v = base[:, IDX[var]].mean()
    out = simulate(parents, T, seed, do={var: mean_v + delta}, resid=resid)
    return float(out[:, IDX[FAILURE]].mean() - base[:, IDX[FAILURE]].mean())


def main():
    t0 = time.time()
    T = 5000
    X = simulate(true_model(), T, seed=0)
    corr = {n: float(np.corrcoef(X[:, IDX[n]], X[:, IDX[FAILURE]])[0, 1]) for n in NAMES if n != FAILURE}
    top_corr = sorted(corr.items(), key=lambda kv: -abs(kv[1]))[:5]

    lagged, contemp = discover(X)
    truth = true_edges()
    score, p, r, tp, fp, fn = f1(lagged, truth)
    truth_noauto = {e for e in truth if e[0] != e[1]}
    found_noauto = {e for e in lagged if e[0] != e[1]}
    score_na = f1(found_noauto, truth_noauto)

    decoy_parent_of_failure = any(i == IDX[DECOY] and j == IDX[FAILURE] for i, j, _ in lagged) or any(
        i == IDX[DECOY] and j == IDX[FAILURE] for i, j in contemp
    )

    scm_parents, resid = fit_scm(X, lagged)
    delta = 1.0
    results = {}
    for var in ["L1", "L2", "D"]:
        truth_eff = do_effect(true_model(), var, delta)
        est_eff = do_effect(scm_parents, var, delta, resid=resid)
        results[var] = {"true": truth_eff, "estimated": est_eff}

    l1 = results["L1"]
    sign_ok = np.sign(l1["true"]) == np.sign(l1["estimated"])
    rel_err = abs(l1["estimated"] - l1["true"]) / abs(l1["true"]) if l1["true"] else float("nan")

    report = {
        "n_vars": N,
        "T": T,
        "top_abs_corr_with_failure": top_corr,
        "decoy_corr_with_failure": corr[DECOY],
        "pcmci_plus": {
            "f1_incl_autodep": score,
            "precision": p,
            "recall": r,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "f1_excl_autodep": score_na[0],
            "false_positive_edges": [
                (NAMES[i], NAMES[j], tau) for i, j, tau in sorted(lagged - truth)
            ],
            "missed_edges": [(NAMES[i], NAMES[j], tau) for i, j, tau in sorted(truth - lagged)],
            "contemporaneous_oriented_found": [(NAMES[i], NAMES[j]) for i, j in contemp],
        },
        "decoy_parent_of_failure": bool(decoy_parent_of_failure),
        "do_effect_delta_+1_on_failure_mean": results,
        "pass": {
            "f1_ge_0.7": bool(score >= 0.7),
            "decoy_not_parent": bool(not decoy_parent_of_failure),
            "L1_sign_correct": bool(sign_ok),
            "L1_magnitude_within_25pct": bool(rel_err <= 0.25),
        },
        "L1_relative_error": float(rel_err),
        "runtime_s": time.time() - t0,
    }
    print(json.dumps(report, indent=2, default=str))


if __name__ == "__main__":
    sys.exit(main())
