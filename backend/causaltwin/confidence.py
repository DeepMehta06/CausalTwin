"""Confidence and identifiability layer.

Hidden-confounding diagnostic: after fitting the discovered lagged graph, residuals of variables that
share an unobserved cause remain cross-correlated at some lag. Significant residual cross-correlation
(Bonferroni over all ordered pairs and lags 0..tau_max, alpha=0.05) flags the pair.

Measured in the feasibility spike (linear-Gaussian system, 20 seeds per history length, hidden confounder
with coefficients 0.5-0.7): detection 15% / 25% / 70% / 100% at T = 500 / 1000 / 2000 / 5000, and no false
alarms in 80 fully observed runs. The check has weak power on short histories, was evaluated only on that
system, and an absent flag does NOT establish identifiability.
"""
from dataclasses import dataclass, field
from itertools import product

import numpy as np
from scipy.stats import norm

from causaltwin.data import Dataset
from causaltwin.discovery import DiscoveryResult
from causaltwin.scm import SCM
from causaltwin.schema import FAILURE_VAR

ALPHA = 0.05
SPIKE_DETECTION = {500: 0.15, 1000: 0.25, 2000: 0.70, 5000: 1.00}
MIN_OBS_FOR_POWER = 2000
STABILITY_FLOOR = 0.6

NO_CONFOUNDING = "no_confounding_detected"
POTENTIAL = "potential_hidden_confounding"
INSUFFICIENT = "insufficient_observations"
UNCERTAIN = "uncertain_causal_structure"
NOT_IDENTIFIABLE = "intervention_not_reliably_identifiable"


@dataclass
class ConfidenceReport:
    statuses: list[dict]
    flagged_pairs: list[dict]
    detection_power_estimate: float
    n_obs: int
    n_tests: int
    notes: list[str] = field(default_factory=list)

    def primary_status(self) -> str:
        order = [NOT_IDENTIFIABLE, POTENTIAL, UNCERTAIN, INSUFFICIENT, NO_CONFOUNDING]
        present = {s["code"] for s in self.statuses}
        return next(c for c in order if c in present)

    def to_dict(self) -> dict:
        return {
            "primary": self.primary_status(),
            "statuses": self.statuses,
            "flagged_pairs": self.flagged_pairs,
            "detection_power_estimate": self.detection_power_estimate,
            "n_obs": self.n_obs,
            "n_tests": self.n_tests,
            "notes": self.notes,
        }


def _residual_matrix(scm: SCM, ds: Dataset) -> tuple[np.ndarray, int]:
    tau = scm.maxlag
    segs = [(s - scm.mu) / scm.sd for s in ds.segments]
    cols = []
    for j in range(scm.V):
        res = []
        for Z in segs:
            rows = np.arange(tau, len(Z))
            pred = scm._design(Z, j, scm.mech[j].quad, rows) @ scm.mech[j].coef + scm.mech[j].intercept
            res.append(Z[rows, j] - pred)
        cols.append(np.concatenate(res))
    return np.column_stack(cols), tau


def residual_confounding_check(scm: SCM, ds: Dataset, tau_max: int = 3) -> tuple[list[dict], int]:
    R, _ = _residual_matrix(scm, ds)
    seg_lens = [len(s) - scm.maxlag for s in ds.segments]
    starts = np.concatenate([[0], np.cumsum(seg_lens)])
    n, m = R.shape
    tests = []
    for a, b in product(range(m), repeat=2):
        for lag in range(tau_max + 1):
            if lag == 0 and a >= b:
                continue
            if lag > 0 and a == b:
                continue
            xs, ys = [], []
            for s, e in zip(starts[:-1], starts[1:]):
                seg = R[s:e]
                xs.append(seg[: len(seg) - lag, a])
                ys.append(seg[lag:, b])
            x, y = np.concatenate(xs), np.concatenate(ys)
            r = float(np.corrcoef(x, y)[0, 1])
            z = abs(r) * np.sqrt(len(x) - 2)
            tests.append((scm.names[a], scm.names[b], lag, r, float(2 * norm.sf(z))))
    thr = ALPHA / len(tests)
    flagged = [
        {"a": a, "b": b, "lag": lag, "residual_corr": r, "p": p}
        for a, b, lag, r, p in sorted(tests, key=lambda t: t[4])
        if p < thr
    ]
    return flagged, len(tests)


def assess(
    ds: Dataset,
    scm: SCM,
    discovery: DiscoveryResult,
    recommended_vars: list[str] | None = None,
) -> ConfidenceReport:
    flagged, n_tests = residual_confounding_check(scm, ds, discovery.config.get("tau_max", 3))
    n_obs = ds.n_obs
    power = float(np.interp(n_obs, list(SPIKE_DETECTION), list(SPIKE_DETECTION.values())))
    statuses: list[dict] = []
    if flagged:
        involved = {p["a"] for p in flagged} | {p["b"] for p in flagged}
        statuses.append(
            {
                "code": POTENTIAL,
                "severity": "warning",
                "message": f"Residual cross-correlation between {len(flagged)} variable pair(s) suggests a shared unobserved cause "
                f"(involving {', '.join(sorted(involved)[:6])}). Edges touching these variables may be spurious.",
            }
        )
        recs = set(recommended_vars or [])
        if FAILURE_VAR in involved and (recs & involved or not recs):
            statuses.append(
                {
                    "code": NOT_IDENTIFIABLE,
                    "severity": "critical",
                    "message": "The failure variable shares unexplained variation with another variable; the effect of intervening on "
                    "related variables is not reliably identifiable from these observations.",
                }
            )
    if n_obs < MIN_OBS_FOR_POWER:
        statuses.append(
            {
                "code": INSUFFICIENT,
                "severity": "warning",
                "message": f"Only {n_obs} observations. In the spike study this check detected a hidden confounder in about "
                f"{power:.0%} of cases at this history length, so a clean result is weak evidence.",
            }
        )
    stab = [e.stability for e in discovery.edges if e.stability is not None and e.source != e.target]
    if stab:
        unstable = [e for e in discovery.edges if e.stability is not None and e.stability < STABILITY_FLOOR and e.source != e.target]
        if unstable:
            statuses.append(
                {
                    "code": UNCERTAIN,
                    "severity": "warning",
                    "message": f"{len(unstable)} of {len(stab)} cross-variable edges appeared in fewer than {STABILITY_FLOOR:.0%} of bootstrap rediscoveries.",
                }
            )
    if not statuses:
        statuses.append(
            {
                "code": NO_CONFOUNDING,
                "severity": "info",
                "message": "No residual cross-correlation detected. This does not prove the absence of hidden confounders: the check "
                "was validated only on a synthetic linear system and misses weak or nonlinear confounding.",
            }
        )
    notes = [
        "Spike-study detection rates (linear-Gaussian, strong confounder): 15% at T=500, 25% at T=1000, 70% at T=2000, 100% at T=5000; 0 false alarms in 80 observed runs.",
        "Absence of a warning never certifies identifiability.",
    ]
    return ConfidenceReport(statuses, flagged, power, n_obs, n_tests, notes)
