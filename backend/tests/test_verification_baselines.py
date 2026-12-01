import numpy as np

from causaltwin import baselines
from causaltwin.schema import ACTUATABLE, FAILURE_HORIZON, SPEC
from causaltwin.verification import verify


def test_verification_baseline_matches_episode(sim):
    st = sim.failure_episodes("high_load", 1, 1500)[0][0]
    v = verify(sim, st, {"noop": {}, "strong": {"coolant_flow": 95.0, "valve_position": 85.0}}, 60)
    assert v["baseline"]["failed_matched"] is True
    assert v["methods"]["noop"]["failed_matched"] is True
    assert v["methods"]["noop"]["risk_reduction"] == 0.0
    assert v["methods"]["strong"]["failure_rate"] <= v["baseline"]["failure_rate"]
    assert v["methods"]["strong"]["peak_failure_index"] < v["baseline"]["peak_failure_index"]
    assert set(v["trace"]["failure_index"]) == {"baseline", "noop", "strong"}
    assert len(v["trace"]["failure_index"]["baseline"]) == FAILURE_HORIZON


def test_decoy_intervention_does_not_change_outcome(sim):
    st = sim.failure_episodes("nominal", 1, 2500)[0][0]
    v = verify(sim, st, {"decoy": {"exhaust_damper": 10.0}}, 80)
    assert v["methods"]["decoy"]["failed_matched"] is True
    assert v["methods"]["decoy"]["risk_reduction"] == 0.0


def test_correlation_baseline_uses_only_observed_data_and_actuatables(train_ds):
    ch = baselines.correlation_choice(train_ds)
    assert ch.variable in ACTUATABLE and ch.direction in (-1, 1)
    corr = np.corrcoef(train_ds.column(ch.variable), train_ds.column("failure_index"))[0, 1]
    assert ch.direction == (-1 if corr > 0 else 1)


def test_baseline_budget_matching_and_bounds(train_ds):
    ch = baselines.BaselineChoice("x", "coolant_flow", -1, "")
    cur = {"coolant_flow": 60.0}
    out = ch.apply(cur, 0.2)
    assert out["coolant_flow"] == 60.0 - 0.2 * SPEC["coolant_flow"].span / SPEC["coolant_flow"].cost_weight
    assert ch.apply(cur, 5.0)["coolant_flow"] == SPEC["coolant_flow"].lo


def test_shap_baseline_runs(twin, train_ds):
    cur = {c: float(train_ds.segments[0][-1, i]) for i, c in enumerate(train_ds.columns)}
    ch = baselines.shap_choice(twin.risk_model, train_ds, cur)
    assert ch.variable in ACTUATABLE


def test_random_baseline_is_seeded():
    a = baselines.random_choice(np.random.default_rng(1))
    b = baselines.random_choice(np.random.default_rng(1))
    assert (a.variable, a.direction) == (b.variable, b.direction)
