"""Evaluation harness: seeded failure episodes across three regimes, one held out, with budget-matched baselines.

Protocol
  - Discovery, SCM and the risk model are fitted on logs from the training regimes only (nominal, high_load).
  - Episodes are rejection-sampled starting states whose matched baseline rollout ends in failure; the
    held-out regime (degraded_cooling) is never seen by any fitted component.
  - For every episode each method proposes an intervention using only observed data (the oracle alone uses
    the true simulator). Baselines spend the same normalized cost as the CausalTwin recommendation.
  - Success = no failure in the matched simulator rollout (same noise stream that produced the failure).
    Independent replicates additionally estimate each method's failure rate.
Results are reported as measured, including regimes or methods where CausalTwin does not win.
"""
import time
from collections import defaultdict
from typing import Callable

import numpy as np
from scipy.stats import binomtest

from causaltwin import baselines, data as data_mod
from causaltwin.discovery import DiscoveryConfig
from causaltwin.evaluation.ground_truth import SimulatorEstimator, graph_metrics
from causaltwin.optimizer import OptimizerConfig, SCMEstimator, minimal_intervention
from causaltwin.risk import reliability_bins, score
from causaltwin.schema import ACTUATABLE, FAILURE_HORIZON, HELD_OUT_REGIME, REGIMES, SPEC, TRAIN_REGIMES
from causaltwin.simulator import SimConfig, Simulator
from causaltwin.twin import Twin, build_twin
from causaltwin.verification import verify

METHODS = ["causaltwin", "correlation", "shap", "random", "oracle"]


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    if n == 0:
        return [float("nan"), float("nan")]
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return [float(max(0.0, c - h)), float(min(1.0, c + h))]


def training_dataset(sim: Simulator, n_steps: int = 3000, seed: int = 11, regimes=TRAIN_REGIMES) -> data_mod.Dataset:
    frames = [sim.generate(r, n_steps, seed=seed + i) for i, r in enumerate(regimes)]
    return data_mod.from_frames("simulated-training", frames, list(regimes), {"source": "simulator", "seed": seed, "n_steps_per_regime": n_steps})


def _budget(changes: list[dict]) -> float:
    return float(sum(SPEC[c["variable"]].cost_weight * c["fraction_of_range"] for c in changes))


def calibration_study(sim: Simulator, twin: Twin, per_regime: int, seed0: int) -> dict:
    ys, p_cls, p_scm, regs = [], [], [], []
    for ri, reg in enumerate(REGIMES):
        for k in range(per_regime):
            st = sim.initial_state(reg, seed0 + ri * 100000 + k)
            outcome = bool(sim.rollout(st, None, FAILURE_HORIZON, 1, seed=seed0 + k).failed[0, 0])
            row = {c: float(st.history[-1, i]) for i, c in enumerate(twin.dataset.columns)}
            ys.append(int(outcome))
            p_cls.append(twin.risk_model.predict_state(row))
            p_scm.append(float(twin.scm.rollout(st.history, None, FAILURE_HORIZON, 200, 5)["p_fail"][0]))
            regs.append(reg)
    ys, p_cls, p_scm, regs = np.array(ys), np.array(p_cls), np.array(p_scm), np.array(regs)
    out = {"n_states": int(len(ys)), "note": "random (not failure-selected) states; outcome = one simulator realisation"}
    for name, p in (("classifier", p_cls), ("scm", p_scm)):
        out[name] = {"overall": {**score(ys, p), "reliability": reliability_bins(ys, p)}}
        for reg in REGIMES:
            m = regs == reg
            out[name][reg] = score(ys[m], p[m])
    return out


def mcnemar_exact(a: np.ndarray, b: np.ndarray) -> dict:
    n01 = int(((~a) & b).sum())
    n10 = int((a & (~b)).sum())
    n = n01 + n10
    p = float(binomtest(n10, n, 0.5).pvalue) if n else 1.0
    return {"ct_only_success": n10, "other_only_success": n01, "p_value": p}


def aggregate(rows: list[dict]) -> dict:
    def block(sub: list[dict]) -> dict:
        out = {"n": len(sub)}
        for m in METHODS:
            succ = np.array([r["methods"][m]["failure_avoided_matched"] for r in sub], dtype=bool)
            rates = np.array([r["methods"][m]["failure_rate"] for r in sub])
            base = np.array([r["baseline_failure_rate"] for r in sub])
            costs = np.array([r["cost"][m] for r in sub])
            out[m] = {
                "success_rate": float(succ.mean()) if len(sub) else None,
                "success_ci95": wilson(int(succ.sum()), len(sub)),
                "mean_failure_rate_replicates": float(rates.mean()) if len(sub) else None,
                "mean_risk_reduction": float((base - rates).mean()) if len(sub) else None,
                "mean_cost": float(costs.mean()) if len(sub) else None,
            }
        ct = np.array([r["methods"]["causaltwin"]["failure_avoided_matched"] for r in sub], dtype=bool)
        out["paired_vs_causaltwin"] = {
            m: mcnemar_exact(ct, np.array([r["methods"][m]["failure_avoided_matched"] for r in sub], dtype=bool)) for m in METHODS if m != "causaltwin"
        }
        out["causaltwin_infeasible"] = int(sum(1 for r in sub if not r["recommendation"]["feasible"]))
        out["causaltwin_no_intervention_needed"] = int(sum(1 for r in sub if not r["recommendation"]["needed"]))
        return out

    by_reg = defaultdict(list)
    for r in rows:
        by_reg[r["regime"]].append(r)
    result = {"overall": block(rows), "by_regime": {k: block(v) for k, v in by_reg.items()}}
    seen = [r for r in rows if r["regime"] in TRAIN_REGIMES]
    held = [r for r in rows if r["regime"] == HELD_OUT_REGIME]
    result["seen_regimes"] = block(seen)
    result["held_out_regime"] = block(held)
    return result


def run_evaluation(
    n_episodes: int = 200,
    train_steps: int = 3000,
    seed: int = 11,
    opt: OptimizerConfig | None = None,
    verify_replicates: int = 100,
    calibration_per_regime: int = 100,
    progress: Callable[[str, int, int], None] | None = None,
    twin: Twin | None = None,
    sim_config: SimConfig | None = None,
) -> dict:
    t_all = time.perf_counter()
    opt = opt or OptimizerConfig()
    sim = Simulator(sim_config)
    notify = progress or (lambda *_: None)
    notify("training", 0, 1)
    ds = training_dataset(sim, train_steps, seed)
    if twin is None:
        twin = build_twin(ds, DiscoveryConfig())
    gm = graph_metrics(twin.discovery, list(ds.columns))
    notify("calibration", 0, 1)
    calib = calibration_study(sim, twin, calibration_per_regime, seed0=777000)
    per = {r: n_episodes // 3 for r in REGIMES}
    per[REGIMES[0]] += n_episodes - sum(per.values())
    episodes = []
    sampling = []
    for ri, reg in enumerate(REGIMES):
        eps, info = sim.failure_episodes(reg, per[reg], seed0=500000 + ri * 100000)
        episodes += eps
        sampling.append(info)
    corr = baselines.correlation_choice(ds)
    rows = []
    for k, st in enumerate(episodes):
        notify("episodes", k, len(episodes))
        t0 = time.perf_counter()
        current = {c: float(st.history[-1, i]) for i, c in enumerate(ds.columns)}
        ocfg = OptimizerConfig(**{**opt.__dict__, "seed": opt.seed + k})
        rec = minimal_intervention(SCMEstimator(twin.scm, st.history, FAILURE_HORIZON), current, ocfg)
        t_ct = time.perf_counter() - t0
        budget = _budget(rec.changes)
        plans = {"causaltwin": {c["variable"]: c["to"] for c in rec.changes}}
        choices = {
            "correlation": corr,
            "shap": baselines.shap_choice(twin.risk_model, ds, current, seed=k),
            "random": baselines.random_choice(np.random.default_rng(900000 + k)),
        }
        for m, ch in choices.items():
            plans[m] = ch.apply(current, budget)
        t1 = time.perf_counter()
        orec = minimal_intervention(SimulatorEstimator(sim, st, FAILURE_HORIZON), current, ocfg)
        t_or = time.perf_counter() - t1
        plans["oracle"] = {c["variable"]: c["to"] for c in orec.changes}
        v = verify(sim, st, plans, verify_replicates, trace=False)
        cost = {m: float(sum(SPEC[n].cost_weight * abs(val - current[n]) / SPEC[n].span for n, val in plans[m].items())) for m in METHODS}
        rows.append(
            {
                "episode": k,
                "regime": st.regime,
                "seed": st.seed,
                "baseline_failure_rate": v["baseline"]["failure_rate"],
                "recommendation": {
                    "feasible": rec.feasible,
                    "needed": rec.needed,
                    "risk_before": rec.risk_before,
                    "risk_after_predicted": rec.risk_after,
                    "changes": rec.changes,
                    "runtime_s": t_ct,
                },
                "oracle_feasible": orec.feasible,
                "choices": {m: {"variable": c.variable, "direction": c.direction, "rationale": c.rationale} for m, c in choices.items()},
                "methods": v["methods"],
                "cost": cost,
                "runtime": {"causaltwin_s": t_ct, "oracle_s": t_or},
            }
        )
    notify("episodes", len(episodes), len(episodes))
    result = {
        "config": {
            "n_episodes": len(episodes),
            "train_steps_per_regime": train_steps,
            "train_regimes": list(TRAIN_REGIMES),
            "held_out_regime": HELD_OUT_REGIME,
            "seed": seed,
            "verify_replicates": verify_replicates,
            "horizon": FAILURE_HORIZON,
            "optimizer": {k: v for k, v in opt.__dict__.items() if k != "weights"},
            "target_risk": opt.target_risk,
            "budget_matching": "baselines move one variable by the same normalized cost CausalTwin spent",
        },
        "episode_sampling": sampling,
        "graph": gm,
        "risk_model": {k: v for k, v in twin.risk_model.metrics.items()},
        "calibration": calib,
        "confidence": twin.confidence.to_dict(),
        "results": aggregate(rows),
        "runtime": {
            "total_s": time.perf_counter() - t_all,
            "discovery_s": twin.timings.get("discovery_s"),
            "causaltwin_mean_s": float(np.mean([r["runtime"]["causaltwin_s"] for r in rows])),
            "oracle_mean_s": float(np.mean([r["runtime"]["oracle_s"] for r in rows])),
        },
        "episodes": rows,
    }
    return result
