import numpy as np
import pytest

from causaltwin import confidence as conf
from causaltwin.optimizer import OptimizerConfig, change_cost, minimal_intervention
from causaltwin.schema import ACTUATABLE, NAMES, SPEC
from causaltwin.evaluation.harness import training_dataset
from causaltwin.twin import build_twin


class ToyEstimator:
    """risk = base - 1.2 * (coolant increase, fraction of range) - 0.4 * (heater decrease, fraction of range)."""

    def __init__(self, base=0.8, coolant_gain=1.2, heater_gain=0.4):
        self.names = list(NAMES)
        self.base, self.cg, self.hg = base, coolant_gain, heater_gain
        self.current = {n: SPEC[n].mean for n in NAMES}

    def risk_batch(self, do, n_paths, seed):
        out = np.full(len(do), self.base)
        for n, gain, sign in (("coolant_flow", self.cg, 1.0), ("heater_power", self.hg, -1.0)):
            col = do[:, self.names.index(n)]
            moved = np.where(np.isnan(col), 0.0, sign * (col - self.current[n]) / SPEC[n].span)
            out = out - gain * np.maximum(moved, 0.0)
        return np.clip(out, 0.0, 1.0)


def test_cost_normalisation_is_range_based():
    cur = {n: SPEC[n].mean for n in NAMES}
    a = change_cost(cur, {"coolant_flow": cur["coolant_flow"] + 0.1 * SPEC["coolant_flow"].span}, {}, 0.0)
    b = change_cost(cur, {"heater_power": cur["heater_power"] + 0.1 * SPEC["heater_power"].span}, {}, 0.0)
    assert a == pytest.approx(0.1 * SPEC["coolant_flow"].cost_weight)
    assert b == pytest.approx(0.1 * SPEC["heater_power"].cost_weight)
    assert change_cost(cur, {"coolant_flow": cur["coolant_flow"]}, {}, 0.02) == 0.0


def test_optimizer_picks_the_efficient_lever_and_respects_bounds():
    est = ToyEstimator()
    cur = est.current
    rec = minimal_intervention(est, cur, OptimizerConfig(target_risk=0.5, max_vars=1, single_grid=21))
    assert rec.feasible and rec.needed
    assert [c["variable"] for c in rec.changes] == ["coolant_flow"]
    for c in rec.changes:
        assert SPEC[c["variable"]].lo - 1e-9 <= c["to"] <= SPEC[c["variable"]].hi + 1e-9
        assert c["variable"] in ACTUATABLE
    assert rec.risk_after <= 0.5 + 1e-9


def test_optimizer_reports_no_intervention_needed():
    rec = minimal_intervention(ToyEstimator(base=0.1), ToyEstimator().current, OptimizerConfig(target_risk=0.3))
    assert not rec.needed and rec.changes == [] and rec.cost == 0.0


def test_optimizer_handles_infeasible_case():
    est = ToyEstimator(base=0.95, coolant_gain=0.05, heater_gain=0.0)
    rec = minimal_intervention(est, est.current, OptimizerConfig(target_risk=0.1, max_vars=2, single_grid=11, pair_grid=7))
    assert not rec.feasible and "No intervention" in rec.message


def test_optimizer_only_touches_actuatable_variables(twin, sim):
    from causaltwin.optimizer import SCMEstimator

    st = sim.failure_episodes("high_load", 1, 900)[0][0]
    hist = st.history[:, [NAMES.index(c) for c in twin.dataset.columns]]
    cur = {c: float(hist[-1, i]) for i, c in enumerate(twin.dataset.columns)}
    rec = minimal_intervention(SCMEstimator(twin.scm, hist, 15), cur, OptimizerConfig(target_risk=0.05, single_grid=21, pair_grid=9))
    assert all(c["variable"] in ACTUATABLE for c in rec.changes)
    assert len(rec.changes) <= 2
    assert rec.explanation and rec.evaluated > 0


def test_confidence_no_false_alarm_on_observed(twin):
    codes = {s["code"] for s in twin.confidence.statuses}
    assert conf.POTENTIAL not in codes
    assert conf.NO_CONFOUNDING in codes


def test_confidence_flags_hidden_confounder(sim):
    ds = training_dataset(sim, 3500, 21).drop(["ambient_temp"])
    tw = build_twin(ds)
    codes = {s["code"] for s in tw.confidence.statuses}
    assert conf.POTENTIAL in codes
    assert tw.confidence.flagged_pairs


def test_confidence_reports_insufficient_observations(sim):
    ds = training_dataset(sim, 400, 5)
    tw = build_twin(ds)
    assert conf.INSUFFICIENT in {s["code"] for s in tw.confidence.statuses}
    assert tw.confidence.detection_power_estimate <= 0.25
    assert tw.confidence.primary_status() != conf.NO_CONFOUNDING
