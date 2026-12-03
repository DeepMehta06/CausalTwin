"""Adaptive causal discovery (V2): bounded PCMCI+, sparse-VAR and Granger screening, and hybrid screening followed by PCMCI+ refinement.

The V1 engine (`causaltwin.discovery.discover`) is untouched and stays available as mode "v1". Every mode returns the same `DiscoveryResult`, so the SCM,
confidence and verification modules work unchanged. Candidate screening uses observational data only: no ground-truth graph or intervention outcome enters it.

Modes
  v1         unrestricted PCMCI+ exactly as V1
  bounded    PCMCI+ with bounded conditioning dimension (max_conds_dim, max_conds_py/px)
  hybrid     Stage 1 regularized lagged regression (AIC lasso-LARS) and residual neighborhood selection propose candidate parents; Stage 2 bounded PCMCI+ on the candidates
  sparse_var lasso-LARS VAR parents only (lagged edges, no orientation uncertainty)
  granger    multivariate (VAR) Granger F-test with Bonferroni correction (lagged edges only)
  lpcmci     LPCMCI, allowed on small systems only (suspected hidden confounding)

Presets: precision, balanced, scalable choose the mode and thresholds; see PRESETS.
"""
import time
from dataclasses import dataclass, field, replace

import numpy as np
from scipy import stats

from causaltwin.data import Dataset
from causaltwin.discovery import DiscoveryConfig, DiscoveryResult, DomainKnowledge, Edge, _ci_test, discover

LPCMCI_MAX_VARS = 8


@dataclass
class DiscoveryConfigV2:
    mode: str = "hybrid"
    tau_max: int | str = "auto"
    tau_cap: int = 5
    alpha: float = 0.05
    max_conds_dim: int | None = 3
    screen_criterion: str = "aic"
    screen_contemporaneous: bool = True
    ci_test: str = "parcorr"
    force_autoregressive: bool = True
    max_parents: int | None = None
    max_contemp: int | None = None
    stack_segments: bool | str = "auto"
    domain: DomainKnowledge = field(default_factory=lambda: DomainKnowledge(forbid_outgoing_from=[]))


PRESETS: dict[str, DiscoveryConfigV2] = {
    "precision": DiscoveryConfigV2(mode="bounded", alpha=0.01, max_conds_dim=4),
    "balanced": DiscoveryConfigV2(mode="bounded", alpha=0.10, max_conds_dim=4),
    "scalable": DiscoveryConfigV2(mode="hybrid", alpha=0.05, max_conds_dim=2, tau_cap=3, max_parents=4, max_contemp=3),
}


def _zscore(segs: list[np.ndarray]) -> list[np.ndarray]:
    allv = np.vstack(segs)
    mu, sd = allv.mean(0), allv.std(0) + 1e-12
    return [(s - mu) / sd for s in segs]


def _lag_design(zs: list[np.ndarray], tau: int):
    X, Y = [], []
    for z in zs:
        t = len(z)
        if t <= tau + 1:
            continue
        X.append(np.hstack([z[tau - l : t - l] for l in range(1, tau + 1)]))
        Y.append(z[tau:])
    return np.vstack(X), np.vstack(Y)


def select_tau_max(segs: list[np.ndarray], tau_cap: int) -> tuple[int, dict]:
    """Pooled VAR(p) BIC over p = 1..tau_cap, scored on a common sample so criteria are comparable. Observational data only."""
    zs = _zscore(segs)
    v = zs[0].shape[1]
    scores = {}
    for p in range(1, tau_cap + 1):
        X, Y = [], []
        for z in zs:
            t = len(z)
            if t <= tau_cap + 1:
                continue
            X.append(np.hstack([z[tau_cap - l : t - l] for l in range(1, p + 1)]))
            Y.append(z[tau_cap:])
        if not X:
            return 1, {}
        X, Y = np.vstack(X), np.vstack(Y)
        A = np.hstack([X, np.ones((len(X), 1))])
        beta, *_ = np.linalg.lstsq(A, Y, rcond=None)
        res = Y - A @ beta
        n = len(Y)
        sign, logdet = np.linalg.slogdet(res.T @ res / n + 1e-12 * np.eye(v))
        scores[p] = float(n * logdet + (A.shape[1] * v) * np.log(n))
    best = min(scores, key=scores.get)
    return best, scores


def _lasso_support(X: np.ndarray, y: np.ndarray, criterion: str, force: np.ndarray | None = None, max_keep: int | None = None) -> np.ndarray:
    from sklearn.linear_model import LassoLarsIC

    if X.shape[1] == 0:
        return np.zeros(0, bool)
    m = LassoLarsIC(criterion=criterion, max_iter=min(500, 5 * X.shape[1] + 10)).fit(X, y)
    coef = np.abs(m.coef_)
    sel = coef > 1e-10
    if max_keep is not None and sel.sum() > max_keep:
        order = np.argsort(-coef)
        keep = np.zeros_like(sel)
        keep[order[:max_keep]] = True
        sel = keep & sel
    if force is not None:
        sel |= force
    return sel


def screen_candidates(segs: list[np.ndarray], tau: int, cfg: DiscoveryConfigV2) -> tuple[np.ndarray, np.ndarray]:
    """Stage 1. Returns lagged candidate mask (V, V*tau) as cand[j, (lag-1)*V + i] and a symmetric contemporaneous candidate mask (V, V)."""
    zs = _zscore(segs)
    X, Y = _lag_design(zs, tau)
    v = Y.shape[1]
    cand = np.zeros((v, v * tau), bool)
    resid = np.zeros_like(Y)
    for j in range(v):
        force = None
        if cfg.force_autoregressive:
            force = np.zeros(v * tau, bool)
            force[j] = True
        sel = _lasso_support(X, Y[:, j], cfg.screen_criterion, force, cfg.max_parents)
        cand[j] = sel
        if sel.any():
            beta, *_ = np.linalg.lstsq(X[:, sel], Y[:, j], rcond=None)
            resid[:, j] = Y[:, j] - X[:, sel] @ beta
        else:
            resid[:, j] = Y[:, j]
    contemp = np.zeros((v, v), bool)
    if cfg.screen_contemporaneous:
        r = (resid - resid.mean(0)) / (resid.std(0) + 1e-12)
        for j in range(v):
            others = [i for i in range(v) if i != j]
            sel = _lasso_support(r[:, others], r[:, j], cfg.screen_criterion, None, cfg.max_contemp)
            for k, i in enumerate(others):
                if sel[k]:
                    contemp[i, j] = contemp[j, i] = True
    else:
        contemp[:] = ~np.eye(v, dtype=bool)
    return cand, contemp


def _link_assumptions_from(names: list[str], tau: int, dk: DomainKnowledge, cand: np.ndarray | None, contemp: np.ndarray | None) -> dict:
    n = len(names)
    la: dict[int, dict] = {j: {} for j in range(n)}
    for j, tgt in enumerate(names):
        for i, src in enumerate(names):
            if not dk.allows(src, tgt):
                continue
            for lag in range(1, tau + 1):
                if cand is None or cand[j, (lag - 1) * n + i]:
                    la[j][(i, -lag)] = "-?>"
    for j in range(n):
        for i in range(j):
            if contemp is not None and not contemp[i, j]:
                continue
            fwd, bwd = dk.allows(names[i], names[j]), dk.allows(names[j], names[i])
            if fwd and bwd:
                la[j][(i, 0)] = "o?o"
                la[i][(j, 0)] = "o?o"
            elif fwd:
                la[j][(i, 0)] = "-?>"
            elif bwd:
                la[i][(j, 0)] = "-?>"
    return la


def _result_from_graph(names, graph, val, pm, ds, cfg_dict, t0, warnings) -> DiscoveryResult:
    edges, unoriented = [], []
    for i in range(len(names)):
        for j in range(len(names)):
            for tau in range(graph.shape[2]):
                g = graph[i, j, tau]
                if g == "":
                    continue
                e = Edge(names[i], names[j], tau, float(val[i, j, tau]), float(pm[i, j, tau]), None, g)
                if tau > 0:
                    if g == "-->":
                        edges.append(e)
                elif g == "-->":
                    edges.append(e)
                elif g in ("o-o", "x-x", "o->") and i < j:
                    unoriented.append(e)
    if unoriented:
        warnings.append(f"{len(unoriented)} contemporaneous link(s) are not oriented by the data; use graph ensembles or abstain on effects that depend on them")
    return DiscoveryResult(names, edges, unoriented, cfg_dict, ds.n_obs, time.perf_counter() - t0, warnings)


def _pcmci_run(ds: Dataset, names, tau, cfg: DiscoveryConfigV2, la):
    from tigramite import data_processing as pp
    from tigramite.pcmci import PCMCI

    stack = cfg.stack_segments is True or (cfg.stack_segments == "auto" and len(ds.segments) > 8 and cfg.ci_test == "parcorr")
    test = _ci_test(DiscoveryConfig(ci_test=cfg.ci_test))
    if stack:
        from tigramite.independence_tests.parcorr import ParCorr

        stacked = np.vstack([np.asarray(s, dtype=float) for s in ds.segments])
        mask = np.zeros(stacked.shape, bool)
        start = 0
        for s in ds.segments:
            mask[start : start + tau] = True
            start += len(s)
        frame = pp.DataFrame(stacked, mask=mask, var_names=names)
        test = ParCorr(significance="analytic", mask_type="xyz")
    else:
        frame = pp.DataFrame({i: np.asarray(s, dtype=float) for i, s in enumerate(ds.segments)}, analysis_mode="multiple", var_names=names)
    pcmci = PCMCI(dataframe=frame, cond_ind_test=test, verbosity=0)
    kw = {}
    if cfg.max_conds_dim is not None:
        kw = {"max_conds_dim": cfg.max_conds_dim, "max_conds_py": cfg.max_conds_dim, "max_conds_px": cfg.max_conds_dim, "max_conds_px_lagged": cfg.max_conds_dim}
    res = pcmci.run_pcmciplus(tau_min=0, tau_max=tau, pc_alpha=cfg.alpha, link_assumptions=la, **kw)
    return res["graph"], res["val_matrix"], res["p_matrix"]


def _granger_edges(segs, names, tau, alpha, sparse: bool, criterion: str):
    zs = _zscore(segs)
    X, Y = _lag_design(zs, tau)
    n, v = len(X), Y.shape[1]
    graph = np.full((v, v, tau + 1), "", dtype="<U3")
    val = np.zeros((v, v, tau + 1))
    pm = np.ones((v, v, tau + 1))
    if sparse:
        for j in range(v):
            force = np.zeros(v * tau, bool)
            force[j] = True
            sel = _lasso_support(X, Y[:, j], criterion, force)
            if sel.any():
                beta, *_ = np.linalg.lstsq(X[:, sel], Y[:, j], rcond=None)
            for k in np.flatnonzero(sel):
                lag, i = k // v + 1, k % v
                graph[i, j, lag] = "-->"
                val[i, j, lag] = abs(float(beta[np.searchsorted(np.flatnonzero(sel), k)]))
                pm[i, j, lag] = 0.0
        return graph, val, pm
    A = np.hstack([X, np.ones((n, 1))])
    k = A.shape[1]
    Ginv = np.linalg.inv(A.T @ A + 1e-9 * np.eye(k))
    B = Ginv @ (A.T @ Y)
    s2 = ((Y - A @ B) ** 2).sum(0) / max(1, n - k)
    thr = alpha / max(1, v * (v - 1))
    for j in range(v):
        for i in range(v):
            idx = [(l - 1) * v + i for l in range(1, tau + 1)]
            b = B[idx, j]
            cov = s2[j] * Ginv[np.ix_(idx, idx)]
            w = float(b @ np.linalg.solve(cov + 1e-12 * np.eye(tau), b))
            p = float(stats.chi2.sf(w, tau))
            if (i == j or p < thr) and p < 1.0:
                best = int(np.argmin([stats.norm.sf(abs(b[l]) / np.sqrt(cov[l, l])) for l in range(tau)])) + 1
                graph[i, j, best] = "-->"
                val[i, j, best] = float(abs(b[best - 1]))
                pm[i, j, best] = p
    return graph, val, pm


def discover_v2(ds: Dataset, cfg: DiscoveryConfigV2 | str | None = None) -> DiscoveryResult:
    if isinstance(cfg, str):
        cfg = PRESETS[cfg]
    cfg = cfg or DiscoveryConfigV2()
    t0 = time.perf_counter()
    names = list(ds.columns)
    warnings: list[str] = []
    if cfg.mode == "v1":
        tau = cfg.tau_max if isinstance(cfg.tau_max, int) else select_tau_max(ds.segments, cfg.tau_cap)[0]
        res = discover(ds, DiscoveryConfig(tau_max=tau, alpha=cfg.alpha, ci_test=cfg.ci_test, domain=cfg.domain))
        res.config["mode"] = "v1"
        return res
    tau = cfg.tau_max
    info: dict = {}
    if tau == "auto":
        tau, scores = select_tau_max(ds.segments, cfg.tau_cap)
        info["tau_selection_bic"] = scores
    tau = int(tau)
    cfg_dict = {"mode": cfg.mode, "tau_max": tau, "alpha": cfg.alpha, "max_conds_dim": cfg.max_conds_dim, "ci_test": cfg.ci_test, "screen_criterion": cfg.screen_criterion, **info}
    if cfg.mode in ("granger", "sparse_var"):
        graph, val, pm = _granger_edges(ds.segments, names, tau, cfg.alpha, cfg.mode == "sparse_var", cfg.screen_criterion)
        return _result_from_graph(names, graph, val, pm, ds, cfg_dict, t0, warnings)
    if cfg.mode == "lpcmci":
        if len(names) > LPCMCI_MAX_VARS:
            raise ValueError(f"LPCMCI is restricted to systems with at most {LPCMCI_MAX_VARS} variables")
        from tigramite import data_processing as pp
        from tigramite.lpcmci import LPCMCI

        frame = pp.DataFrame({i: np.asarray(s, dtype=float) for i, s in enumerate(ds.segments)}, analysis_mode="multiple", var_names=names)
        la = _link_assumptions_from(names, tau, cfg.domain, None, None)
        res = LPCMCI(dataframe=frame, cond_ind_test=_ci_test(DiscoveryConfig(ci_test=cfg.ci_test)), verbosity=0).run_lpcmci(link_assumptions=la, tau_max=tau, pc_alpha=cfg.alpha)
        warnings.append("LPCMCI graph: 'o-o', 'x-x' and bidirected marks indicate possible hidden confounding; they are not oriented")
        return _result_from_graph(names, res["graph"], res["val_matrix"], res["p_matrix"], ds, cfg_dict, t0, warnings)
    cand = contemp = None
    if cfg.mode == "hybrid":
        cand, contemp = screen_candidates(ds.segments, tau, cfg)
        cfg_dict["screened_lagged_candidates"] = int(cand.sum())
        cfg_dict["screened_contemporaneous_pairs"] = int(np.triu(contemp, 1).sum())
    la = _link_assumptions_from(names, tau, cfg.domain, cand, contemp)
    graph, val, pm = _pcmci_run(ds, names, tau, cfg, la)
    return _result_from_graph(names, graph, val, pm, ds, cfg_dict, t0, warnings)


def with_preset(name: str, **overrides) -> DiscoveryConfigV2:
    return replace(PRESETS[name], **overrides)
