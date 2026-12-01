"""The CausalTwin pipeline: discovery -> SCM -> risk model -> confidence, plus what-if and recommendation.

Nothing in this module (or anything it imports) can see the simulator or its ground truth.
"""
import time
from dataclasses import dataclass, field

import numpy as np

from causaltwin import confidence as conf
from causaltwin.data import Dataset
from causaltwin.discovery import DiscoveryConfig, DiscoveryResult, discover, edge_stability
from causaltwin.optimizer import OptimizerConfig, Recommendation, SCMEstimator, minimal_intervention
from causaltwin.risk import RiskModel, risk_category
from causaltwin.scm import SCM, fit_scm
from causaltwin.schema import ACTUATABLE, FAILURE_HORIZON, FAILURE_VAR, SPEC


@dataclass
class Twin:
    dataset: Dataset
    discovery: DiscoveryResult
    scm: SCM
    risk_model: RiskModel
    confidence: conf.ConfidenceReport
    timings: dict = field(default_factory=dict)

    def summary(self) -> dict:
        return {
            "n_obs": self.dataset.n_obs,
            "variables": list(self.dataset.columns),
            "n_edges": len(self.discovery.edges),
            "timings": self.timings,
            "risk_model": {k: v for k, v in self.risk_model.metrics.items() if k != "reliability_test"},
            "confidence": self.confidence.to_dict(),
        }


def build_twin(ds: Dataset, cfg: DiscoveryConfig | None = None, n_bootstrap: int = 0, progress=None) -> Twin:
    cfg = cfg or DiscoveryConfig()
    timings = {}
    t = time.perf_counter()
    disc = discover(ds, cfg)
    timings["discovery_s"] = time.perf_counter() - t
    if n_bootstrap:
        t = time.perf_counter()
        edge_stability(ds, disc, cfg, n_bootstrap, progress=progress)
        timings["stability_s"] = time.perf_counter() - t
    t = time.perf_counter()
    scm = fit_scm(ds, disc.lagged_parents())
    timings["scm_fit_s"] = time.perf_counter() - t
    t = time.perf_counter()
    risk = RiskModel.fit(ds)
    timings["risk_fit_s"] = time.perf_counter() - t
    t = time.perf_counter()
    report = conf.assess(ds, scm, disc)
    timings["confidence_s"] = time.perf_counter() - t
    return Twin(ds, disc, scm, risk, report, timings)


def current_risk(twin: Twin, history: np.ndarray, n_paths: int = 400, seed: int = 0) -> dict:
    cols = twin.dataset.columns
    state = {c: float(history[-1, i]) for i, c in enumerate(cols)}
    p_cls = twin.risk_model.predict_state(state)
    p_scm = float(twin.scm.rollout(history, None, FAILURE_HORIZON, n_paths, seed)["p_fail"][0])
    return {
        "classifier_probability": p_cls,
        "scm_probability": p_scm,
        "category": risk_category(p_cls),
        "horizon_steps": FAILURE_HORIZON,
        "drivers": twin.risk_model.explain(state),
        "state": state,
    }


def what_if(twin: Twin, history: np.ndarray, interventions: dict[str, float], n_paths: int = 500, seed: int = 0, uncertainty_boot: int = 0) -> dict:
    names = twin.scm.names
    for k, v in interventions.items():
        if k not in names:
            raise KeyError(f"unknown variable {k!r}")
        spec = SPEC[k]
        if not (spec.lo <= v <= spec.hi):
            raise ValueError(f"{k}={v} outside operating range [{spec.lo}, {spec.hi}]")
    do = np.full((2, len(names)), np.nan)
    for k, v in interventions.items():
        do[1, twin.scm.idx[k]] = v
    res = twin.scm.rollout(history, do, FAILURE_HORIZON, n_paths, seed, return_paths=True)
    paths = res["paths"]
    fi = twin.scm.idx[FAILURE_VAR]
    mean_path = paths.mean(1)
    final = {n: {"baseline": float(mean_path[0, -1, j]), "intervened": float(mean_path[1, -1, j]), "change": float(mean_path[1, -1, j] - mean_path[0, -1, j])} for n, j in twin.scm.idx.items()}
    out = {
        "interventions": interventions,
        "p_fail_baseline": float(res["p_fail"][0]),
        "p_fail_intervened": float(res["p_fail"][1]),
        "failure_index": {
            "baseline_mean": mean_path[0, :, fi].tolist(),
            "intervened_mean": mean_path[1, :, fi].tolist(),
            "baseline_band": [np.quantile(paths[0, :, :, fi], q, axis=0).tolist() for q in (0.1, 0.9)],
            "intervened_band": [np.quantile(paths[1, :, :, fi], q, axis=0).tolist() for q in (0.1, 0.9)],
        },
        "downstream_change_at_horizon": final,
        "kind": "interventional prediction under do(); population-level effect, not a counterfactual for a single realisation",
    }
    if uncertainty_boot:
        out["interval"] = risk_interval(twin, history, interventions, uncertainty_boot, n_paths=300, seed=seed)
    return out


def risk_interval(twin: Twin, history: np.ndarray, interventions: dict[str, float], n_boot: int = 20, n_paths: int = 300, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed + 99)
    names = twin.scm.names
    do = np.full((1, len(names)), np.nan)
    for k, v in interventions.items():
        do[0, twin.scm.idx[k]] = v
    probs, base = [], []
    for b in range(n_boot):
        m = twin.scm.refit_bootstrap(twin.dataset.segments, rng)
        probs.append(float(m.rollout(history, do, FAILURE_HORIZON, n_paths, seed + b)["p_fail"][0]))
        base.append(float(m.rollout(history, None, FAILURE_HORIZON, n_paths, seed + b)["p_fail"][0]))
    return {
        "n_bootstrap": n_boot,
        "risk_after_p05": float(np.quantile(probs, 0.05)),
        "risk_after_p50": float(np.quantile(probs, 0.5)),
        "risk_after_p95": float(np.quantile(probs, 0.95)),
        "risk_before_p05": float(np.quantile(base, 0.05)),
        "risk_before_p95": float(np.quantile(base, 0.95)),
        "method": "SCM refit on block-bootstrap resamples with the discovered graph held fixed; captures parameter and noise uncertainty, not graph uncertainty",
    }


def recommend(twin: Twin, history: np.ndarray, cfg: OptimizerConfig | None = None, uncertainty_boot: int = 0) -> dict:
    cfg = cfg or OptimizerConfig()
    cols = twin.dataset.columns
    current = {c: float(history[-1, i]) for i, c in enumerate(cols)}
    est = SCMEstimator(twin.scm, history, FAILURE_HORIZON)
    rec = minimal_intervention(est, current, cfg, [l for l in ACTUATABLE if l in cols])
    out = rec.to_dict()
    ivs = {c["variable"]: c["to"] for c in rec.changes}
    if uncertainty_boot and ivs:
        out["interval"] = risk_interval(twin, history, ivs, uncertainty_boot, seed=cfg.seed)
    report = conf.assess(twin.dataset, twin.scm, twin.discovery, list(ivs))
    out["confidence"] = report.to_dict()
    out["reliable"] = report.primary_status() in (conf.NO_CONFOUNDING,) and rec.feasible
    return out
