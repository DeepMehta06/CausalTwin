"""Minimal-intervention search.

Problem (per state s, estimator R):
    minimize   C(x) = sum_i w_i |x_i - s_i| / (hi_i - lo_i)  +  lambda * |{i : x_i != s_i}|
    subject to R(do(x)) <= target,  lo_i <= x_i <= hi_i,  |changed variables| <= max_vars,
over actuatable variables only. The cost normalizes each change by the variable's admissible operating
range (so a 10 L/min coolant change and a 5 kW heater change are comparable as fractions of their range),
weights it by an actuation-effort weight, and adds a small per-variable complexity penalty lambda.

Search: screen a grid of single and pair interventions in batches with common random numbers, re-evaluate
the cheapest plausible candidates at several shrink factors with fresh noise, then select the cheapest
candidate whose fresh-noise risk meets the target. The estimator is injected, so the same optimizer runs
on the learned SCM (production) and on the true simulator (oracle, evaluation only).
"""
import itertools
import time
from dataclasses import dataclass, field
from typing import Protocol

import numpy as np

from causaltwin.schema import ACTUATABLE, SPEC

COMPLEXITY_PENALTY = 0.02


class RiskEstimator(Protocol):
    names: list[str]

    def risk_batch(self, do: np.ndarray, n_paths: int, seed: int) -> np.ndarray: ...


@dataclass
class OptimizerConfig:
    target_risk: float = 0.25
    max_vars: int = 2
    single_grid: int = 41
    pair_grid: int = 15
    screen_paths: int = 64
    refine_paths: int = 400
    final_paths: int = 1000
    screen_slack: float = 0.12
    n_refine: int = 12
    n_scales: int = 8
    weights: dict[str, float] = field(default_factory=dict)
    seed: int = 0
    complexity_penalty: float = COMPLEXITY_PENALTY


@dataclass
class Recommendation:
    feasible: bool
    needed: bool
    target_risk: float
    risk_before: float
    risk_after: float
    changes: list[dict]
    cost: float
    evaluated: int
    runtime_s: float
    message: str
    alternatives: list[dict]
    explanation: str

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def change_cost(current: dict[str, float], values: dict[str, float], weights: dict[str, float], penalty: float) -> float:
    total = 0.0
    for name, v in values.items():
        spec = SPEC[name]
        d = abs(v - current[name])
        if d > 1e-9:
            total += weights.get(name, spec.cost_weight) * d / spec.span + penalty
    return total


def _candidates(current: dict[str, float], cfg: OptimizerConfig, levers: list[str]) -> list[dict[str, float]]:
    cands: list[dict[str, float]] = []
    for a in levers:
        spec = SPEC[a]
        for v in np.linspace(spec.lo, spec.hi, cfg.single_grid):
            if abs(v - current[a]) > 0.01 * spec.span:
                cands.append({a: float(v)})
    if cfg.max_vars >= 2:
        for a, b in itertools.combinations(levers, 2):
            ga = np.append(np.linspace(SPEC[a].lo, SPEC[a].hi, cfg.pair_grid), current[a])
            gb = np.append(np.linspace(SPEC[b].lo, SPEC[b].hi, cfg.pair_grid), current[b])
            for va in ga:
                for vb in gb:
                    ch_a = abs(va - current[a]) > 0.01 * SPEC[a].span
                    ch_b = abs(vb - current[b]) > 0.01 * SPEC[b].span
                    if ch_a and ch_b:
                        cands.append({a: float(va), b: float(vb)})
    return cands


def _to_matrix(cands: list[dict[str, float]], names: list[str]) -> np.ndarray:
    idx = {n: i for i, n in enumerate(names)}
    M = np.full((len(cands), len(names)), np.nan)
    for k, c in enumerate(cands):
        for n, v in c.items():
            M[k, idx[n]] = v
    return M


def _risk_chunked(est: RiskEstimator, cands: list[dict[str, float]], n_paths: int, seed: int, chunk: int = 600) -> np.ndarray:
    out = []
    for s in range(0, len(cands), chunk):
        out.append(est.risk_batch(_to_matrix(cands[s : s + chunk], est.names), n_paths, seed))
    return np.concatenate(out) if out else np.zeros(0)


def minimal_intervention(est: RiskEstimator, current: dict[str, float], cfg: OptimizerConfig | None = None, levers: list[str] | None = None) -> Recommendation:
    cfg = cfg or OptimizerConfig()
    levers = [l for l in (levers or list(ACTUATABLE)) if l in est.names]
    t0 = time.perf_counter()
    base_risk = float(est.risk_batch(_to_matrix([{}], est.names), cfg.final_paths, cfg.seed + 1)[0])
    if base_risk <= cfg.target_risk:
        return Recommendation(True, False, cfg.target_risk, base_risk, base_risk, [], 0.0, 0, time.perf_counter() - t0,
                              "Failure risk is already at or below the target; no intervention needed.", [], "No change recommended.")
    cands = _candidates(current, cfg, levers)
    cost = np.array([change_cost(current, c, cfg.weights, cfg.complexity_penalty) for c in cands])
    r1 = _risk_chunked(est, cands, cfg.screen_paths, cfg.seed + 2)
    evaluated = len(cands)
    plausible = np.where(r1 <= cfg.target_risk + cfg.screen_slack)[0]
    if len(plausible) == 0:
        pick = np.argsort(r1)[: cfg.n_refine]
    else:
        per_set: dict[tuple, int] = {}
        uniq = []
        for k in plausible[np.argsort(cost[plausible])]:
            key = tuple(sorted(cands[k]))
            if per_set.get(key, 0) < 3:
                per_set[key] = per_set.get(key, 0) + 1
                uniq.append(k)
            if len(uniq) >= cfg.n_refine:
                break
        pick = np.array(uniq)
    refined: list[dict[str, float]] = []
    for k in pick:
        for s in np.linspace(0.35, 1.0, cfg.n_scales):
            refined.append({n: current[n] + s * (v - current[n]) for n, v in cands[k].items()})
    r2 = _risk_chunked(est, refined, cfg.refine_paths, cfg.seed + 3)
    evaluated += len(refined)
    pool = refined + [cands[k] for k in pick]
    pool_r = np.concatenate([r2, _risk_chunked(est, [cands[k] for k in pick], cfg.refine_paths, cfg.seed + 3)])
    pool_c = np.array([change_cost(current, c, cfg.weights, cfg.complexity_penalty) for c in pool])
    order = np.argsort(pool_c)
    final_risks = {}
    chosen = None
    checked = 0
    for k in order:
        if pool_r[k] > cfg.target_risk + 0.05:
            continue
        r = float(est.risk_batch(_to_matrix([pool[k]], est.names), cfg.final_paths, cfg.seed + 4)[0])
        final_risks[k] = r
        checked += 1
        evaluated += 1
        if r <= cfg.target_risk:
            chosen = k
            break
        if checked >= 25:
            break
    feasible = chosen is not None
    if not feasible:
        cand_k = int(np.argmin(pool_r))
        r = float(est.risk_batch(_to_matrix([pool[cand_k]], est.names), cfg.final_paths, cfg.seed + 4)[0])
        chosen, final_risks[chosen] = cand_k, r
    sel = pool[chosen]
    risk_after = final_risks[chosen]
    changes = [
        {
            "variable": n,
            "from": float(current[n]),
            "to": float(v),
            "delta": float(v - current[n]),
            "unit": SPEC[n].unit,
            "fraction_of_range": float(abs(v - current[n]) / SPEC[n].span),
            "cost": float(cfg.weights.get(n, SPEC[n].cost_weight) * abs(v - current[n]) / SPEC[n].span + cfg.complexity_penalty),
        }
        for n, v in sel.items()
    ]
    total_cost = float(pool_c[chosen])
    alts = []
    best_by_set: dict[tuple, tuple[float, int]] = {}
    for k in range(len(pool)):
        if pool_r[k] <= cfg.target_risk + 0.05:
            key = tuple(sorted(pool[k]))
            if key not in best_by_set or pool_c[k] < best_by_set[key][0]:
                best_by_set[key] = (pool_c[k], k)
    for key, (c, k) in sorted(best_by_set.items(), key=lambda kv: kv[1][0])[:5]:
        alts.append({"variables": list(key), "cost": float(c), "risk_screen": float(pool_r[k]), "values": {n: float(v) for n, v in pool[k].items()}})
    names = ", ".join(f"{c['variable']} {c['from']:.1f}->{c['to']:.1f} {c['unit']}" for c in changes)
    if feasible:
        msg = f"Smallest feasible intervention found: {names}."
        why = (
            f"Among {evaluated} candidate settings of {len(levers)} actuatable variables, this is the cheapest "
            f"whose re-simulated failure risk ({risk_after:.0%}) is at or below the {cfg.target_risk:.0%} target. "
            f"Cost {total_cost:.3f} = sum of range-normalized, effort-weighted changes plus {cfg.complexity_penalty} per changed variable."
        )
    else:
        msg = f"No intervention within bounds reaches the {cfg.target_risk:.0%} target; best effort is {names} (risk {risk_after:.0%})."
        why = "Infeasible under the actuator bounds and the fitted model; the returned setting is the lowest-risk candidate found."
    return Recommendation(feasible, True, cfg.target_risk, base_risk, risk_after, changes, total_cost, evaluated, time.perf_counter() - t0, msg, alts, why)


class SCMEstimator:
    def __init__(self, scm, history: np.ndarray, horizon: int):
        self.scm, self.history, self.horizon = scm, history, horizon
        self.names = scm.names

    def risk_batch(self, do: np.ndarray, n_paths: int, seed: int) -> np.ndarray:
        return self.scm.rollout(self.history, do, self.horizon, n_paths, seed)["p_fail"]
