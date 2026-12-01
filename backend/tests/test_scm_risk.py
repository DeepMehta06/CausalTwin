import numpy as np

from causaltwin.risk import risk_category
from causaltwin.schema import FAILURE_HORIZON, FAILURE_VAR, NAMES
from causaltwin.twin import current_risk, what_if


def _hist(st, cols):
    return st.history[:, [NAMES.index(c) for c in cols]]


def test_mechanism_kinds_capture_nonlinear_nodes(twin):
    quad = {m["variable"] for m in twin.scm.mechanism_summary() if m["kind"] == "quadratic"}
    assert FAILURE_VAR in quad or "bearing_wear" in quad or "pressure" in quad


def test_do_fixes_intervened_variable_in_scm(twin, sim):
    st = sim.initial_state("nominal", 3)
    h = _hist(st, twin.dataset.columns)
    do = np.full((1, len(twin.scm.names)), np.nan)
    do[0, twin.scm.idx["coolant_flow"]] = 88.0
    res = twin.scm.rollout(h, do, 10, 50, 1, return_paths=True)
    assert np.allclose(res["paths"][0, :, :, twin.scm.idx["coolant_flow"]], 88.0, atol=1e-6)


def test_intervention_direction_and_decoy_null(twin, sim):
    st = sim.failure_episodes("high_load", 1, 800)[0][0]
    out_c = what_if(twin, _hist(st, twin.dataset.columns), {"coolant_flow": 90.0}, 800, 1)
    out_d = what_if(twin, _hist(st, twin.dataset.columns), {"exhaust_damper": 12.0}, 800, 1)
    assert out_c["p_fail_intervened"] < out_c["p_fail_baseline"]
    assert abs(out_d["p_fail_intervened"] - out_d["p_fail_baseline"]) < 0.06


def test_scm_tracks_simulator_interventional_risk(twin, sim):
    errs = []
    for seed in range(1000, 1010):
        st = sim.initial_state("nominal", seed)
        h = _hist(st, twin.dataset.columns)
        iv = {"valve_position": 70.0}
        truth = sim.rollout(st, [iv], FAILURE_HORIZON, 300, seed=5).failed.mean()
        do = np.full((1, len(twin.scm.names)), np.nan)
        do[0, twin.scm.idx["valve_position"]] = 70.0
        est = twin.scm.rollout(h, do, FAILURE_HORIZON, 300, 5)["p_fail"][0]
        errs.append(abs(truth - est))
    assert np.mean(errs) < 0.12


def test_counterfactual_identity_and_effect(twin, sim, train_ds):
    window = train_ds.segments[0][500:540]
    cf = twin.scm.counterfactual(window, {})
    assert np.allclose(cf["observed"], cf["counterfactual"], atol=1e-6)
    cf2 = twin.scm.counterfactual(window, {"coolant_flow": 90.0})
    j = twin.scm.idx["machine_temp"]
    assert cf2["counterfactual"][-1, j] < cf2["observed"][-1, j]


def test_risk_model_quality_and_categories(twin):
    m = twin.risk_model.metrics["test_chronological"]
    assert m["auroc"] > 0.7
    assert m["ece"] < 0.12
    assert [risk_category(p) for p in (0.05, 0.2, 0.5, 0.9)] == ["low", "moderate", "high", "critical"]


def test_risk_model_ignores_ground_truth_and_failure_index(twin):
    assert FAILURE_VAR not in twin.risk_model.features


def test_current_risk_payload(twin, sim):
    st = sim.initial_state("high_load", 21)
    out = current_risk(twin, _hist(st, twin.dataset.columns))
    assert 0 <= out["classifier_probability"] <= 1 and 0 <= out["scm_probability"] <= 1
    assert out["drivers"] and out["category"] in ("low", "moderate", "high", "critical")
