"""Structural causal model V2: a mechanism library with chronological blocked-validation selection.

`SCMv2` subclasses the V1 `SCM`, so `rollout`, `counterfactual` and the production API keep working. Differences from V1:
  * per-node mechanism chosen from linear, ridge, elastic net, quadratic, spline additive (GAM-style) and gradient boosting by expanding-window blocked
    validation with a one-standard-error preference for the simpler model (gradient boosting cannot extrapolate beyond the observed range, so it is opt-in);
  * contemporaneous parents are supplied by the caller as a DAG and are never invented: ambiguous contemporaneous edges are handled by graph ensembles
    in `causaltwin.effects_v2`, not forced into one orientation;
  * the residual pool is resampled by row, which keeps the dependence between node residuals that a hidden common cause would induce.
"""
from dataclasses import dataclass

import numpy as np

from causaltwin.scm import SCM

ORDER = ["linear", "ridge", "enet", "quad", "gam", "gbm"]
DEFAULT_LIBRARY = ("linear", "ridge", "enet", "quad")


@dataclass
class Fitted:
    kind: str
    parents: list[tuple[int, int]]
    model: object
    sigma: float
    cv_mse: dict
    choice: tuple


def _features(kind: str, X: np.ndarray) -> np.ndarray:
    return np.column_stack([X, X**2]) if kind == "quad" else X


def _make(kind: str, alpha: float = 1.0):
    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.linear_model import ElasticNet, LinearRegression, Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import SplineTransformer

    if kind in ("linear", "quad"):
        return LinearRegression()
    if kind == "ridge":
        return Ridge(alpha=alpha)
    if kind == "enet":
        return ElasticNet(alpha=alpha, l1_ratio=0.5, max_iter=2000)
    if kind == "gam":
        return make_pipeline(SplineTransformer(n_knots=4, degree=3, extrapolation="linear"), Ridge(alpha=alpha))
    if kind == "gbm":
        return HistGradientBoostingRegressor(max_depth=3, max_iter=80, learning_rate=0.08, random_state=0)
    raise ValueError(kind)


GRID = {"linear": [None], "ridge": [1.0, 10.0], "enet": [0.01, 0.05], "quad": [None], "gam": [1.0, 10.0], "gbm": [None]}


def _blocked_cv(kind: str, hp, X: np.ndarray, y: np.ndarray, folds: int = 4) -> float:
    n = len(y)
    if n < 40:
        return float("inf")
    cuts = np.linspace(n * 0.4, n, folds + 1).astype(int)
    errs = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        if b - a < 3:
            continue
        m = _make(kind, hp if hp is not None else 1.0)
        Xf = _features(kind, X)
        m.fit(Xf[:a], y[:a])
        errs.append(float(np.mean((y[a:b] - m.predict(Xf[a:b])) ** 2)))
    return float(np.mean(errs)) if errs else float("inf")


class SCMv2(SCM):
    def __init__(self, names, parents, use_contemporaneous: bool = True, library: tuple = DEFAULT_LIBRARY, one_se: bool = True):
        super().__init__(names, parents, use_contemporaneous)
        self.library = tuple(library)
        self.one_se = one_se
        self.mech: dict[int, Fitted] = {}

    def fit(self, ds_segments, mu=None, sd=None, choices: dict | None = None):
        allv = np.vstack(ds_segments)
        self.mu = allv.mean(0) if mu is None else mu
        self.sd = allv.std(0) + 1e-9 if sd is None else sd
        segs = [(s - self.mu) / self.sd for s in ds_segments]
        per_j = {}
        for j in range(self.V):
            Xs, ys = [], []
            for Z in segs:
                rows = np.arange(self.maxlag, len(Z))
                Xs.append(np.column_stack([Z[rows - lag, i] for i, lag in self.parents_spec[j]]))
                ys.append(Z[rows, j])
            X, y = np.vstack(Xs), np.concatenate(ys)
            cv = {}
            if choices is None:
                for kind in self.library:
                    for hp in GRID[kind]:
                        cv[(kind, hp)] = _blocked_cv(kind, hp, X, y)
            finite = {k: v for k, v in cv.items() if np.isfinite(v)}
            if choices is not None:
                choice = choices[j]
            elif not finite:
                choice = ("linear", None)
            else:
                best = min(finite, key=finite.get)
                choice = best
                if self.one_se:
                    se = np.std([finite[k] for k in finite]) / np.sqrt(max(len(finite), 1)) + 1e-12
                    ok = [k for k in finite if finite[k] <= finite[best] + se]
                    choice = min(ok, key=lambda k: (ORDER.index(k[0]), 0 if k[1] is None else k[1]))
            kind, hp = choice
            model = _make(kind, hp if hp is not None else 1.0).fit(_features(kind, X), y)
            res = y - model.predict(_features(kind, X))
            per_j[j] = res
            self.mech[j] = Fitted(kind, self.parents_spec[j], model, float(res.std()), {f"{k[0]}:{k[1]}": v for k, v in cv.items()}, (kind, hp))
        n_rows = min(len(r) for r in per_j.values())
        self.resid = np.column_stack([per_j[j][:n_rows] for j in range(self.V)])
        self.fitted = True
        return self

    def _predict_node(self, j: int, H: np.ndarray) -> np.ndarray:
        m = self.mech[j]
        src = np.array([i for i, _ in m.parents])
        lags = np.array([lag for _, lag in m.parents])
        n = H.shape[1]
        X = H[lags[:, None], np.arange(n)[None, :], src[:, None]].T
        return m.model.predict(_features(m.kind, X))

    def mechanism_summary(self) -> list[dict]:
        return [{"variable": self.names[j], "kind": m.kind, "parents": [{"variable": self.names[i], "lag": lag} for i, lag in m.parents], "residual_sd_z": m.sigma, "blocked_cv_mse": m.cv_mse} for j, m in self.mech.items()]

    def refit_bootstrap(self, segments, rng, block: int = 40):
        boot = []
        for seg in segments:
            n = len(seg)
            k = int(np.ceil(n / block))
            starts = rng.integers(0, max(n - block, 1), size=k)
            boot.append(np.concatenate([seg[s : s + block] for s in starts])[:n])
        clone = SCMv2(self.names, {}, True, self.library, self.one_se)
        clone.parents_spec = {j: list(ps) for j, ps in self.parents_spec.items()}
        clone.maxlag, clone.order = self.maxlag, self.order
        return clone.fit(boot, mu=self.mu, sd=self.sd, choices={j: m.choice for j, m in self.mech.items()})
