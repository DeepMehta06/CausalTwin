import numpy as np
import pytest

from causaltwin.schema import ACTUATABLE, FAILURE_HORIZON, FAILURE_VAR, INDEX, NAMES, REGIMES
from causaltwin.simulator import Simulator, _truth


def test_reproducible_with_seed(sim):
    a = sim.generate("nominal", 500, seed=3)
    b = sim.generate("nominal", 500, seed=3)
    c = sim.generate("nominal", 500, seed=4)
    assert np.allclose(a.to_numpy(), b.to_numpy())
    assert not np.allclose(a.to_numpy(), c.to_numpy())


def test_variable_count_and_structure():
    assert 15 <= len(NAMES) <= 20
    assert len(ACTUATABLE) >= 3
    assert FAILURE_VAR in NAMES
    assert len(REGIMES) == 3


def test_true_links_match_equations():
    rng = np.random.default_rng(0)
    V = len(NAMES)
    h = [rng.normal(size=(1, V)) for _ in range(3)]
    zero = np.zeros((1, V))
    declared = _truth.true_edge_set()
    for regime in REGIMES:
        base = _truth.step(h[0], h[1], h[2], zero, regime)
        for lag in (1, 2, 3):
            for i, src in enumerate(NAMES):
                pert = [x.copy() for x in h]
                pert[lag - 1][0, i] += 1e-3
                out = _truth.step(pert[0], pert[1], pert[2], zero, regime)
                for j, tgt in enumerate(NAMES):
                    depends = abs(out[0, j] - base[0, j]) > 1e-9
                    assert depends == ((src, tgt, lag) in declared), (regime, src, tgt, lag)


def test_regimes_differ(sim):
    means = {r: sim.generate(r, 2000, seed=1)[FAILURE_VAR].mean() for r in REGIMES}
    assert means["high_load"] > means["nominal"] + 2.0
    assert means["degraded_cooling"] > means["nominal"]


def test_failure_rates_reasonable(sim):
    for regime, lo, hi in (("nominal", 0.03, 0.40), ("high_load", 0.30, 0.90), ("degraded_cooling", 0.15, 0.70)):
        st = [sim.initial_state(regime, s) for s in range(60)]
        rate = np.mean([sim.rollout(s, None, FAILURE_HORIZON, 1).failed[0, 0] for s in st])
        assert lo <= rate <= hi, (regime, rate)


def test_do_fixes_variable_and_propagates(sim):
    st = sim.initial_state("nominal", 5)
    res = sim.rollout(st, [{}, {"coolant_flow": 90.0}], 15, 1, return_paths=True)
    assert np.allclose(res.paths[1, 0, :, INDEX["coolant_flow"]], 90.0)
    assert not np.allclose(res.paths[0, 0, :, INDEX["coolant_flow"]], 90.0)
    assert res.paths[1, 0, -1, INDEX["machine_temp"]] < res.paths[0, 0, -1, INDEX["machine_temp"]]


def test_common_random_numbers(sim):
    st = sim.initial_state("high_load", 9)
    r = sim.rollout(st, [{}, {}], 15, 5, seed=3)
    assert np.array_equal(r.failed[0], r.failed[1])


def test_decoy_has_no_causal_effect_in_simulator(sim):
    st = sim.initial_state("high_load", 12)
    r = sim.rollout(st, [{}, {"exhaust_damper": 10.0}], 15, 400, seed=2)
    assert np.array_equal(r.failed[0], r.failed[1])


def test_unknown_variable_rejected(sim):
    with pytest.raises(KeyError):
        sim.rollout(sim.initial_state("nominal", 1), [{"nope": 1.0}], 5, 1)


def test_unknown_regime_rejected(sim):
    with pytest.raises(ValueError):
        sim.generate("moon", 100, seed=1)


def test_episode_sampling_returns_failing_states(sim):
    eps, info = sim.failure_episodes("nominal", 4, 321)
    assert len(eps) == 4 and info["acceptance"] > 0
    assert all(sim.rollout(e, None, FAILURE_HORIZON, 1).failed[0, 0] for e in eps)
