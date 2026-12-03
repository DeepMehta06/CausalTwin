"""Shared utilities for the external validation: frozen CausalTwin discovery wrapper, comparison baselines and graph metrics.

Ground-truth arrays enter only the metric functions. Methods receive observational arrays and names.
"""
import os
import sys
import time
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "backend"))

from causaltwin.data import Dataset  # noqa: E402
from causaltwin.discovery import DiscoveryConfig, DomainKnowledge, discover, _link_assumptions  # noqa: E402

FROZEN = {"tau_max": 3, "alpha": 0.01}


def make_cfg(tau_max=3, alpha=0.01):
    return DiscoveryConfig(tau_max=tau_max, alpha=alpha, ci_test="parcorr", domain=DomainKnowledge(forbid_outgoing_from=[]))


def make_dataset(name, names, segments):
    return Dataset(name, list(names), [np.asarray(s, dtype=float) for s in segments], [None] * len(segments), {})


def run_pcmci(ds, tau_max=3, alpha=0.01):
    """Frozen CausalTwin discovery. Returns (DiscoveryResult, runtime)."""
    t0 = time.perf_counter()
    res = discover(ds, make_cfg(tau_max, alpha))
    return res, time.perf_counter() - t0


def pcmci_pvalues(ds, tau_max=3, alpha=0.01, max_conds_dim=None):
    """Same Tigramite call as discovery.discover (same link assumptions), also returning the p-value and graph tensors."""
    from tigramite import data_processing as pp
    from tigramite.independence_tests.parcorr import ParCorr
    from tigramite.pcmci import PCMCI

    names = list(ds.columns)
    data = {i: np.asarray(s, dtype=float) for i, s in enumerate(ds.segments)}
    frame = pp.DataFrame(data, analysis_mode="multiple", var_names=names)
    pcmci = PCMCI(dataframe=frame, cond_ind_test=ParCorr(significance="analytic"), verbosity=0)
    la = _link_assumptions(names, tau_max, make_cfg(tau_max, alpha).domain)
    res = pcmci.run_pcmciplus(tau_min=0, tau_max=tau_max, pc_alpha=alpha, link_assumptions=la, max_conds_dim=max_conds_dim)
    return res["graph"], res["p_matrix"], res["val_matrix"]


def edges_from_graph(graph, n):
    """Collapse a Tigramite graph tensor to (directed lagged triples, directed pairs, undirected pairs); same rules as discover()."""
    triples, undirected = set(), set()
    for i in range(n):
        for j in range(n):
            for tau in range(graph.shape[2]):
                g = graph[i, j, tau]
                if g == "":
                    continue
                if tau > 0:
                    if g == "-->":
                        triples.add((i, j, tau))
                elif g == "-->":
                    triples.add((i, j, 0))
                elif g in ("o-o", "x-x", "o->") and i < j:
                    undirected.add((i, j))
    return triples, undirected


def pairs_from_result(res, idx):
    triples = {(idx[e.source], idx[e.target], e.lag) for e in res.edges if e.source != e.target}
    und = {(min(idx[e.source], idx[e.target]), max(idx[e.source], idx[e.target])) for e in res.unoriented if e.source != e.target}
    return triples, und


def to_matrices(triples, undirected, n):
    d = np.zeros((n, n), bool)
    for i, j, _ in triples:
        if i != j:
            d[i, j] = True
    u = np.zeros((n, n), bool)
    for i, j in undirected:
        if i != j:
            u[i, j] = u[j, i] = True
    return d, u


def graph_metrics(gt, est_dir, est_und=None, mask=None):
    """Benchmark-style metrics (CIPCaD-Bench, Table IV). gt, est_dir: boolean (n,n) directed matrices, diagonal ignored.

    TP: estimated with correct direction. R: estimated with the opposite direction only. FP: estimated, no true link
    either way. FN: true edge not estimated with correct direction (includes reversed and undirected).
    Directed precision = TP / estimated directed edges; recall = TP / true directed edges.
    Skeleton metrics ignore direction (undirected estimated pairs included).
    SHD = undirected extra + undirected missing + reversed + matched-but-undirected.
    """
    n = gt.shape[0]
    off = ~np.eye(n, dtype=bool)
    if mask is not None:
        off &= mask
    est_und = np.zeros_like(est_dir) if est_und is None else est_und
    gt = gt & off
    ed = est_dir & off
    eu = est_und & off
    tp = int((ed & gt).sum())
    rev = int((ed & gt.T & ~gt).sum())
    fp = int((ed & ~gt & ~gt.T).sum())
    fn = int((gt & ~ed).sum())
    n_est, n_gt = int(ed.sum()), int(gt.sum())
    skel_g = np.triu(gt | gt.T, 1)
    skel_e = np.triu(ed | ed.T | eu, 1)
    s_tp = int((skel_g & skel_e).sum())
    s_fp = int((~skel_g & skel_e).sum())
    s_fn = int((skel_g & ~skel_e).sum())
    und_matched = int((skel_g & np.triu(eu & ~(ed | ed.T), 1)).sum())
    pr = tp / n_est if n_est else float("nan")
    rc = tp / n_gt if n_gt else float("nan")
    f1 = 2 * pr * rc / (pr + rc) if (n_est and n_gt and (pr + rc) > 0) else (0.0 if n_est and n_gt else float("nan"))
    spr = s_tp / (s_tp + s_fp) if (s_tp + s_fp) else float("nan")
    src = s_tp / (s_tp + s_fn) if (s_tp + s_fn) else float("nan")
    sf1 = 2 * spr * src / (spr + src) if (spr + src) and not np.isnan(spr + src) else (0.0 if (s_tp + s_fp) and (s_tp + s_fn) else float("nan"))
    return {
        "n_true_directed": n_gt, "n_est_directed": n_est, "TP": tp, "R": rev, "FP": fp, "FN": fn,
        "dir_precision": pr, "dir_recall": rc, "dir_f1": f1,
        "skel_precision": spr, "skel_recall": src, "skel_f1": sf1,
        "SHD": int(s_fp + s_fn + rev + und_matched),
    }


def _segments_zscore(segs):
    allv = np.vstack(segs)
    mu, sd = allv.mean(0), allv.std(0) + 1e-12
    return [(s - mu) / sd for s in segs]


def corr_matrix(segs, lag=0):
    """Pooled Pearson correlation between x_i(t-lag) and x_j(t) across segments (returns (n,n) abs corr and n_obs)."""
    zs = _segments_zscore(segs)
    a = np.vstack([z[: len(z) - lag] if lag else z for z in zs])
    b = np.vstack([z[lag:] for z in zs])
    n = len(a)
    c = (a.T @ b) / n
    return c, n


def corr_baseline(segs, tau_max=3, alpha=0.01, k_match=None):
    """Correlation graph: undirected skeleton. Bonferroni-significant |r| (contemporaneous Pearson), or top-k pairs by |r|."""
    c, n = corr_matrix(segs, 0)
    nv = c.shape[0]
    iu = np.triu_indices(nv, 1)
    r = np.abs(c[iu])
    t = r * np.sqrt((n - 2) / np.maximum(1e-12, 1 - r**2))
    p = 2 * stats.t.sf(t, n - 2)
    if k_match is not None:
        sel = np.argsort(-r)[:k_match]
        keep = np.zeros(len(r), bool)
        keep[sel] = True
    else:
        keep = p < alpha / max(1, len(r))
    u = np.zeros((nv, nv), bool)
    u[iu[0][keep], iu[1][keep]] = True
    return u | u.T


def lagged_corr_scores(segs, tau_max=3):
    n = segs[0].shape[1]
    s = np.zeros((n, n))
    for lag in range(1, tau_max + 1):
        c, _ = corr_matrix(segs, lag)
        s = np.maximum(s, np.abs(c))
    return s


def granger_pvalues(segs, tau_max=3):
    """Conditional (VAR) Granger test: for each target j, joint Wald/F test of the tau_max lags of source i in a VAR(tau_max).

    Returns p (n,n) with p[i,j] for i -> j, and best_lag[i,j] (lag with the smallest single-coefficient p-value).
    """
    zs = _segments_zscore(segs)
    nv = zs[0].shape[1]
    X, Y = [], []
    for z in zs:
        t = len(z)
        if t <= tau_max + 1:
            continue
        X.append(np.hstack([z[tau_max - l : t - l] for l in range(1, tau_max + 1)]))
        Y.append(z[tau_max:])
    X, Y = np.vstack(X), np.vstack(Y)
    n = len(X)
    A = np.hstack([X, np.ones((n, 1))])
    k = A.shape[1]
    G = A.T @ A + 1e-9 * np.eye(k)
    Ginv = np.linalg.inv(G)
    B = Ginv @ (A.T @ Y)
    R = Y - A @ B
    s2 = (R**2).sum(0) / max(1, n - k)
    p = np.ones((nv, nv))
    best_lag = np.ones((nv, nv), int)
    for i in range(nv):
        cols = [(l - 1) * nv + i for l in range(1, tau_max + 1)]
        Vg = Ginv[np.ix_(cols, cols)]
        Vinv = np.linalg.inv(Vg)
        for j in range(nv):
            b = B[cols, j]
            wald = b @ Vinv @ b / s2[j]
            p[i, j] = stats.f.sf(wald / tau_max, tau_max, max(1, n - k))
            tvals = np.abs(b) / np.sqrt(np.diag(Vg) * s2[j])
            best_lag[i, j] = 1 + int(np.argmax(tvals))
    return p, best_lag


def granger_baseline(segs, tau_max=3, alpha=0.01, k_match=None):
    nv = segs[0].shape[1]
    p, bl = granger_pvalues(segs, tau_max)
    off = ~np.eye(nv, dtype=bool)
    if k_match is not None:
        flat = np.where(off, p, np.inf).ravel()
        sel = np.argsort(flat)[:k_match]
        keep = np.zeros(nv * nv, bool)
        keep[sel] = True
        keep = keep.reshape(nv, nv)
    else:
        keep = (p < alpha / max(1, off.sum())) & off
    return keep, bl, p


def auc_scores(score, gt, mask):
    from sklearn.metrics import average_precision_score, roc_auc_score

    y = gt[mask].astype(int)
    s = score[mask]
    if y.min() == y.max():
        return float("nan"), float("nan")
    return float(roc_auc_score(y, s)), float(average_precision_score(y, s))
