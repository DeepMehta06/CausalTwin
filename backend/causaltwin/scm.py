"""Structural causal model fitted from discovered lagged parents.

Each node gets a regression mechanism (linear, or linear plus squared parent terms when BIC prefers it)
and an empirical residual pool. Interventions implement do(X=x): the mechanism of X is replaced by a
constant and downstream mechanisms propagate the change. Three operations are kept distinct:
  prediction     - rollout with observational mechanisms,
  intervention   - rollout under do(), residuals re-sampled (population-level effect),
  counterfactual - abduction-action-prediction on an observed window; valid only under additive noise.
"""
from dataclasses import dataclass

import numpy as np

from causaltwin.data import Dataset
from causaltwin.schema import FAILURE_HORIZON, FAILURE_THRESHOLD, FAILURE_VAR

Z_CLIP = 7.0


@dataclass
class Mechanism:
    parents: list[tuple[int, int]]
    quad: bool
    coef: np.ndarray
    intercept: float
    sigma: float

    def n_features(self) -> int:
        return len(self.parents) * (2 if self.quad else 1)


class SCM:
    def __init__(self, names: list[str], parents: dict[str, list[tuple[str, int]]], use_contemporaneous: bool = False):
        self.names = list(names)
        self.idx = {n: i for i, n in enumerate(self.names)}
        self.V = len(self.names)
        self.use_contemporaneous = use_contemporaneous
        self.parents_spec: dict[int, list[tuple[int, int]]] = {}
        for j, n in enumerate(self.names):
            ps = {(self.idx[s], lag) for s, lag in parents.get(n, []) if s in self.idx and (lag > 0 or use_contemporaneous)}
            ps.add((j, 1))
            self.parents_spec[j] = sorted(ps)
        self.maxlag = max([lag for ps in self.parents_spec.values() for _, lag in ps] + [1])
        self.mech: dict[int, Mechanism] = {}
        self.mu = np.zeros(self.V)
        self.sd = np.ones(self.V)
        self.resid = np.zeros((1, self.V))
        self.order = self._topo_order()
        self.fitted = False

    def _topo_order(self) -> list[int]:
        deps = {j: {i for i, lag in ps if lag == 0 and i != j} for j, ps in self.parents_spec.items()}
        order, done = [], set()
        while len(order) < self.V:
            ready = [j for j in range(self.V) if j not in done and deps[j] <= done]
            if not ready:
                for j in range(self.V):
                    if j not in done:
                        deps[j] = set()
                continue
            for j in ready:
                order.append(j)
                done.add(j)
        return order

    def _design(self, Z: np.ndarray, j: int, quad: bool, rows: np.ndarray) -> np.ndarray:
        cols = [Z[rows - lag, i] for i, lag in self.parents_spec[j]]
        X = np.column_stack(cols)
        if quad:
            X = np.column_stack([X, X**2])
        return X

    def fit(self, ds_segments: list[np.ndarray], mu: np.ndarray | None = None, sd: np.ndarray | None = None) -> "SCM":
        allv = np.vstack(ds_segments)
        self.mu = allv.mean(0) if mu is None else mu
        self.sd = allv.std(0) + 1e-9 if sd is None else sd
        segs = [(s - self.mu) / self.sd for s in ds_segments]
        resid_cols = [np.zeros(0)] * self.V
        per_j_resid: dict[int, list[np.ndarray]] = {j: [] for j in range(self.V)}
        for j in range(self.V):
            designs = {False: [], True: []}
            ys = []
            for Z in segs:
                rows = np.arange(self.maxlag, len(Z))
                ys.append(Z[rows, j])
                for q in (False, True):
                    designs[q].append(self._design(Z, j, q, rows))
            y = np.concatenate(ys)
            best = None
            for q in (False, True):
                X = np.vstack(designs[q])
                A = np.column_stack([X, np.ones(len(X))])
                coef, *_ = np.linalg.lstsq(A, y, rcond=None)
                res = y - A @ coef
                n, k = len(y), A.shape[1]
                bic = n * np.log(max(res.var(), 1e-12)) + k * np.log(n)
                if best is None or bic < best[0] - 2.0:
                    best = (bic, q, coef, res)
            _, q, coef, res = best
            self.mech[j] = Mechanism(self.parents_spec[j], q, coef[:-1], float(coef[-1]), float(res.std()))
            per_j_resid[j] = res
        n_rows = min(len(per_j_resid[j]) for j in range(self.V))
        self.resid = np.column_stack([per_j_resid[j][:n_rows] for j in range(self.V)])
        self.fitted = True
        return self

    def mechanism_summary(self) -> list[dict]:
        out = []
        for j, m in self.mech.items():
            out.append(
                {
                    "variable": self.names[j],
                    "kind": "quadratic" if m.quad else "linear",
                    "parents": [{"variable": self.names[i], "lag": lag} for i, lag in m.parents],
                    "residual_sd_z": m.sigma,
                }
            )
        return out

    def _predict_node(self, j: int, H: np.ndarray) -> np.ndarray:
        m = self.mech[j]
        src = np.array([i for i, _ in m.parents])
        lags = np.array([lag for _, lag in m.parents])
        n = H.shape[1]
        X = H[lags[:, None], np.arange(n)[None, :], src[:, None]].T
        if m.quad:
            X = np.column_stack([X, X**2])
        return X @ m.coef + m.intercept

    def to_z(self, x: np.ndarray) -> np.ndarray:
        return (x - self.mu) / self.sd

    def from_z(self, z: np.ndarray) -> np.ndarray:
        return z * self.sd + self.mu

    def rollout(
        self,
        history: np.ndarray,
        do: np.ndarray | None = None,
        horizon: int = FAILURE_HORIZON,
        n_paths: int = 200,
        seed: int = 0,
        return_paths: bool = False,
        thr: float = FAILURE_THRESHOLD,
    ) -> dict:
        """history: (>=maxlag, V) physical, newest last. do: (K,V) physical with NaN where not intervened."""
        if not self.fitted:
            raise RuntimeError("SCM is not fitted")
        K = 1 if do is None else len(do)
        P = n_paths
        N = K * P
        dz = np.full((K, self.V), np.nan) if do is None else (do - self.mu) / self.sd
        mask = np.repeat(~np.isnan(dz), P, axis=0)
        fill = np.repeat(np.where(np.isnan(dz), 0.0, dz), P, axis=0)
        hz = self.to_z(np.asarray(history, dtype=float))
        L = self.maxlag
        H = np.zeros((L + 1, N, self.V))
        for lag in range(1, L + 1):
            H[lag] = hz[-lag]
        rng = np.random.default_rng(seed)
        ridx = rng.integers(0, len(self.resid), size=(horizon, P))
        fi = self.idx[FAILURE_VAR]
        thr_z = (thr - self.mu[fi]) / self.sd[fi]
        fmax = np.full(N, -np.inf)
        paths = np.empty((N, horizon, self.V)) if return_paths else None
        for t in range(horizon):
            e = np.tile(self.resid[ridx[t]], (K, 1))
            new = np.zeros((N, self.V))
            H[0] = new
            for j in self.order:
                new[:, j] = self._predict_node(j, H) + e[:, j]
                new[:, j] = np.where(mask[:, j], fill[:, j], new[:, j])
                new[:, j] = np.clip(new[:, j], -Z_CLIP, Z_CLIP)
                H[0, :, j] = new[:, j]
            fmax = np.maximum(fmax, new[:, fi])
            if paths is not None:
                paths[:, t] = new
            H[1:] = np.concatenate([new[None], H[1:-1]], axis=0)
        fmax = fmax.reshape(K, P)
        out = {"p_fail": (fmax > thr_z).mean(1), "f_max": fmax * self.sd[fi] + self.mu[fi]}
        if paths is not None:
            out["paths"] = self.from_z(paths.reshape(K, P, horizon, self.V))
        return out

    def counterfactual(self, window: np.ndarray, do: dict[str, float]) -> dict:
        """Abduction-action-prediction on an observed window (rows consecutive, newest last)."""
        z = self.to_z(np.asarray(window, dtype=float))
        L = self.maxlag
        T = len(z)
        if T <= L:
            raise ValueError("window shorter than the SCM maximum lag")
        U = np.zeros((T, self.V))
        for t in range(L, T):
            H = np.zeros((L + 1, 1, self.V))
            for lag in range(1, L + 1):
                H[lag, 0] = z[t - lag]
            H[0, 0] = z[t]
            for j in range(self.V):
                U[t, j] = z[t, j] - self._predict_node(j, H)[0]
        dzv = {self.idx[k]: (v - self.mu[self.idx[k]]) / self.sd[self.idx[k]] for k, v in do.items()}
        cf = z.copy()
        for j, v in dzv.items():
            cf[L:, j] = v
        for t in range(L, T):
            H = np.zeros((L + 1, 1, self.V))
            for lag in range(1, L + 1):
                H[lag, 0] = cf[t - lag]
            H[0, 0] = cf[t]
            for j in self.order:
                if j in dzv:
                    cf[t, j] = dzv[j]
                else:
                    cf[t, j] = np.clip(self._predict_node(j, H)[0] + U[t, j], -Z_CLIP, Z_CLIP)
                H[0, 0, j] = cf[t, j]
        return {
            "observed": self.from_z(z)[L:],
            "counterfactual": self.from_z(cf)[L:],
            "assumption": "additive-noise SCM; abducted residuals are held fixed under the intervention",
        }

    def refit_bootstrap(self, segments: list[np.ndarray], rng: np.random.Generator, block: int = 150) -> "SCM":
        boot = []
        for seg in segments:
            n = len(seg)
            k = int(np.ceil(n / block))
            starts = rng.integers(0, max(n - block, 1), size=k)
            boot.append(np.concatenate([seg[s : s + block] for s in starts])[:n])
        clone = SCM(self.names, {self.names[j]: [(self.names[i], lag) for i, lag in ps] for j, ps in self.parents_spec.items()}, True)
        clone.parents_spec = {j: list(ps) for j, ps in self.parents_spec.items()}
        clone.maxlag, clone.order = self.maxlag, self.order
        return clone.fit(boot, mu=self.mu, sd=self.sd)


def fit_scm(ds: Dataset, parents: dict[str, list[tuple[str, int]]], use_contemporaneous: bool = False) -> SCM:
    scm = SCM(ds.columns, parents, use_contemporaneous)
    return scm.fit(ds.segments)
