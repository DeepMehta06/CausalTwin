"""Observational baseline recommenders, all budget-matched to the CausalTwin intervention.

Each baseline names one actuatable variable and a direction using only observed data (never the true graph),
then moves it by the same normalized cost the CausalTwin recommendation spent.
  correlation : actuatable variable with the largest |corr| with the failure index; move against the sign.
  shap        : actuatable variable with the largest mean |SHAP| in the failure classifier; direction by the
                classifier's own response to a small move.
  random      : uniformly random actuatable variable and direction.
"""
from dataclasses import dataclass

import numpy as np

from causaltwin.data import Dataset
from causaltwin.risk import RiskModel
from causaltwin.schema import ACTUATABLE, FAILURE_VAR, SPEC


@dataclass
class BaselineChoice:
    method: str
    variable: str
    direction: int
    rationale: str

    def apply(self, current: dict[str, float], budget: float) -> dict[str, float]:
        spec = SPEC[self.variable]
        delta = self.direction * budget * spec.span / spec.cost_weight
        value = float(np.clip(current[self.variable] + delta, spec.lo, spec.hi))
        return {self.variable: value}


def correlation_choice(ds: Dataset, levers: list[str] | None = None) -> BaselineChoice:
    levers = [l for l in (levers or ACTUATABLE) if l in ds.columns]
    f = ds.column(FAILURE_VAR)
    corrs = {l: float(np.corrcoef(ds.column(l), f)[0, 1]) for l in levers}
    best = max(corrs, key=lambda k: abs(corrs[k]))
    return BaselineChoice("correlation", best, -1 if corrs[best] > 0 else 1, f"corr({best}, {FAILURE_VAR}) = {corrs[best]:+.2f}, the largest among actuatable variables")


def shap_choice(model: RiskModel, ds: Dataset, current: dict[str, float], levers: list[str] | None = None, sample: int = 600, seed: int = 0) -> BaselineChoice:
    levers = [l for l in (levers or ACTUATABLE) if l in model.features]
    rng = np.random.default_rng(seed)
    X = np.vstack(ds.segments)
    X = X[rng.choice(len(X), size=min(sample, len(X)), replace=False)]
    cols = [ds.columns.index(c) for c in model.features]
    imp = model.global_importance(X[:, cols])
    best = max(levers, key=lambda l: imp[l])
    spec = SPEC[best]
    base = model.predict_state(current)
    step = 0.1 * spec.span
    up = model.predict_state({**current, best: min(spec.hi, current[best] + step)})
    down = model.predict_state({**current, best: max(spec.lo, current[best] - step)})
    direction = 1 if up < down else -1
    return BaselineChoice("shap", best, direction, f"mean |SHAP| = {imp[best]:.3f}, the largest among actuatable variables (classifier risk {base:.2f}; up {up:.2f}, down {down:.2f})")


def random_choice(rng: np.random.Generator, levers: list[str] | None = None) -> BaselineChoice:
    levers = list(levers or ACTUATABLE)
    v = str(rng.choice(levers))
    d = int(rng.choice([-1, 1]))
    return BaselineChoice("random", v, d, "uniformly random actuatable variable and direction")
