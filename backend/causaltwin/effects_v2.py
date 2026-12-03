"""Intervention effects across plausible graphs, with abstention.

A discovery result can leave contemporaneous edges unoriented. V1 dropped them from the SCM. V2 keeps the uncertainty: it enumerates the acyclic orientations of the
unoriented contemporaneous edges that create no new collider, fits one SCM per orientation, and predicts the intervention under each. Parameter uncertainty comes
from block-bootstrap refits. The reported effect is the ensemble mean; the direction is declared reliable only when the sign agrees across graphs and refits
and the effect is large compared with the model's residual scale. Otherwise the predictor abstains instead of presenting an ambiguous effect as established.
"""
import itertools
from dataclasses import dataclass

import numpy as np

from causaltwin.discovery import DiscoveryResult
from causaltwin.scm import SCM, Z_CLIP
from causaltwin.scm_v2 import SCMv2


@dataclass
class QueryConfig:
    n_paths: int = 300
    n_boot: int = 8
    max_graphs: int = 6
    sign_agreement: float = 0.8
    min_effect_sd: float = 0.15
    interval_scale: float = 1.0
    library: tuple = ("linear", "ridge", "enet", "quad")
    seed: int = 0


def _acyclic(n: int, arcs: set[tuple[int, int]]) -> bool:
    indeg = [0] * n
    out = {i: [] for i in range(n)}
    for a, b in arcs:
        out[a].append(b)
        indeg[b] += 1
    stack = [i for i in range(n) if indeg[i] == 0]
    seen = 0
    while stack:
        u = stack.pop()
        seen += 1
        for w in out[u]:
            indeg[w] -= 1
            if indeg[w] == 0:
                stack.append(w)
    return seen == n


def orientation_ensemble(res: DiscoveryResult, max_graphs: int, rng: np.random.Generator) -> list[dict[str, list[tuple[str, int]]]]:
    names = res.variables
    idx = {n: i for i, n in enumerate(names)}
    n = len(names)
    lagged = [(e.source, e.target, e.lag) for e in res.edges if e.lag > 0]
    fixed0 = {(idx[e.source], idx[e.target]) for e in res.edges if e.lag == 0}
    und = sorted({(min(idx[e.source], idx[e.target]), max(idx[e.source], idx[e.target])) for e in res.unoriented})
    und = [p for p in und if p not in fixed0 and (p[1], p[0]) not in fixed0]
    adj = {frozenset(p) for p in fixed0} | {frozenset(p) for p in und}
    fixed_colliders = {(c, frozenset((a, b))) for (a, c) in fixed0 for (b, c2) in fixed0 if c == c2 and a < b}

    def valid(arcs: set[tuple[int, int]]) -> bool:
        if not _acyclic(n, arcs):
            return False
        for c in range(n):
            ps = sorted(a for a, b in arcs if b == c)
            for a, b in itertools.combinations(ps, 2):
                if frozenset((a, b)) not in adj and (c, frozenset((a, b))) not in fixed_colliders:
                    return False
        return True

    k = len(und)
    if k == 0:
        choices = [()]
    elif k <= 4:
        choices = list(itertools.product((0, 1), repeat=k))
    else:
        choices = [tuple(rng.integers(0, 2, size=k)) for _ in range(8 * max_graphs)]
    graphs, seen = [], set()
    for ch in choices:
        arcs = set(fixed0) | {(p[0], p[1]) if c == 0 else (p[1], p[0]) for p, c in zip(und, ch)}
        key = frozenset(arcs)
        if key in seen:
            continue
        seen.add(key)
        if valid(arcs):
            graphs.append(arcs)
        if len(graphs) >= max_graphs:
            break
    if not graphs:
        graphs = [set(fixed0)]
    out = []
    for arcs in graphs:
        par: dict[str, list[tuple[str, int]]] = {v: [] for v in names}
        for s, t, l in lagged:
            par[t].append((s, l))
        for a, b in arcs:
            par[names[b]].append((names[a], 0))
        out.append(par)
    return out


def _z(scm: SCM, x: np.ndarray) -> np.ndarray:
    return (x - scm.mu) / scm.sd


def interventional_samples(scm: SCM, x: np.ndarray, onset: int, a: int, v: float, qrow: int, qvar: int, n_paths: int, seed: int) -> np.ndarray | None:
    L = scm.maxlag
    if onset < L:
        return None
    z = _z(scm, x)
    nv = scm.V
    rng = np.random.default_rng(seed)
    H = np.zeros((L + 1, n_paths, nv))
    for lag in range(1, L + 1):
        H[lag] = z[onset - lag]
    vz = (v - scm.mu[a]) / scm.sd[a]
    cur = None
    for t in range(qrow - onset + 1):
        e = scm.resid[rng.integers(0, len(scm.resid), size=n_paths)]
        new = np.zeros((n_paths, nv))
        H[0] = new
        for j in scm.order:
            val = scm._predict_node(j, H) + e[:, j]
            if t == 0 and j == a:
                val = np.full(n_paths, vz)
            val = np.clip(val, -Z_CLIP, Z_CLIP)
            new[:, j] = val
            H[0, :, j] = val
        cur = new.copy()
        H[1:] = np.concatenate([new[None], H[1:-1]], axis=0)
    return cur[:, qvar] * scm.sd[qvar] + scm.mu[qvar]


def counterfactual_value(scm: SCM, x: np.ndarray, onset: int, a: int, v: float, qrow: int, qvar: int) -> float | None:
    L = scm.maxlag
    if onset < L:
        return None
    z = _z(scm, x)[: qrow + 1]
    T, nv = z.shape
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


def _verdict(means: list[float], samples: list[np.ndarray], y_obs: float, scale: float, cfg: QueryConfig, n_graphs: int, graph_means: list[float]) -> dict:
    if not means:
        return {"mean": None, "abstain": True, "reason": "onset earlier than the model memory"}
    pooled = np.concatenate(samples)
    med = float(np.median(pooled))
    lo, hi = np.quantile(pooled, [0.05, 0.95])
    lo, hi = med + (lo - med) * cfg.interval_scale, med + (hi - med) * cfg.interval_scale
    eff = np.array(means) - y_obs
    sign = np.sign(np.mean(eff))
    agree = float(np.mean(np.sign(eff) == sign)) if sign != 0 else 0.0
    big = abs(float(np.mean(eff))) >= cfg.min_effect_sd * scale
    reliable = agree >= cfg.sign_agreement and big
    return {"mean": float(np.mean(means)), "q05": float(lo), "q95": float(hi), "effect": float(np.mean(eff)), "scale": scale, "sign_agreement": agree, "n_graphs": n_graphs, "graph_means": graph_means,
            "abstain": not reliable, "reason": None if reliable else ("sign disagreement across graphs or refits" if agree < cfg.sign_agreement else "effect small relative to noise")}


def predict_query(res: DiscoveryResult, segs: list[np.ndarray], x: np.ndarray, onset: int, a: int, v: float, qrow: int, qvar: int, y_obs: float, cfg: QueryConfig) -> dict:
    """x: the observed trajectory used for history and abduction; segs: the segments the SCMs are fitted on. Returns {"int": ..., "cf": ...} verdicts."""
    rng = np.random.default_rng(cfg.seed)
    graphs = orientation_ensemble(res, cfg.max_graphs, rng)
    names = res.variables
    acc = {"int": ([], [], []), "cf": ([], [], [])}
    for gi, par in enumerate(graphs):
        scm = SCMv2(names, par, True, cfg.library).fit(segs)
        models = [scm] + [scm.refit_bootstrap(segs, rng) for _ in range(cfg.n_boot)]
        gm = {"int": [], "cf": []}
        for bi, m in enumerate(models):
            y = interventional_samples(m, x, onset, a, v, qrow, qvar, max(cfg.n_paths // (cfg.n_boot + 1), 40), seed=cfg.seed + 97 * gi + bi)
            if y is not None:
                acc["int"][0].append(float(y.mean()))
                acc["int"][1].append(y)
                gm["int"].append(float(y.mean()))
            c = counterfactual_value(m, x, onset, a, v, qrow, qvar)
            if c is not None:
                acc["cf"][0].append(c)
                acc["cf"][1].append(np.array([c]))
                gm["cf"].append(c)
        for k in ("int", "cf"):
            if gm[k]:
                acc[k][2].append(float(np.mean(gm[k])))
    scale = float(np.std(np.vstack(segs)[:, qvar]))
    return {k: _verdict(acc[k][0], acc[k][1], y_obs, scale, cfg, len(graphs), acc[k][2]) for k in acc}
