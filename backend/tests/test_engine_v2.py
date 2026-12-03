"""Engine V2 (opt-in): discovery modes, mechanism library and orientation ensemble on a small synthetic system with a known graph."""
import numpy as np

from causaltwin.data import Dataset
from causaltwin.discovery import DiscoveryResult, Edge
from causaltwin.discovery_v2 import DiscoveryConfigV2, discover_v2
from causaltwin.effects_v2 import _acyclic, orientation_ensemble
from causaltwin.scm_v2 import SCMv2


def _dataset(n=600, seed=0):
    rng = np.random.default_rng(seed)
    x = np.zeros((n, 3))
    for t in range(1, n):
        x[t, 0] = 0.6 * x[t - 1, 0] + rng.normal()
        x[t, 1] = 0.8 * x[t - 1, 0] + rng.normal() * 0.5
        x[t, 2] = rng.normal()
    return Dataset("syn", ["a", "b", "c"], [x], [None])


def test_granger_and_bounded_modes_recover_the_lagged_edge():
    ds = _dataset()
    for mode in ("granger", "bounded", "hybrid"):
        res = discover_v2(ds, DiscoveryConfigV2(mode=mode, tau_max=1, alpha=0.01, max_conds_dim=2))
        keys = {e.key() for e in res.edges}
        assert ("a", "b", 1) in keys, mode
        assert not any(e.target == "c" and e.source != "c" for e in res.edges), mode


def test_scmv2_fits_and_predicts_a_linear_mechanism():
    ds = _dataset()
    scm = SCMv2(ds.columns, {"a": [("a", 1)], "b": [("a", 1)], "c": []}, False).fit(ds.segments)
    kinds = {m.kind for m in scm.mech.values()}
    assert kinds <= {"linear", "ridge", "enet", "quad"}
    assert scm.mech[1].sigma < 0.7


def test_orientation_ensemble_is_acyclic_and_keeps_both_directions():
    res = DiscoveryResult(["x", "y", "z"], [], [Edge("x", "y", 0, 0.4, 0.0, link_type="o-o"), Edge("y", "z", 0, 0.4, 0.0, link_type="o-o")], {}, 0, 0.0)
    graphs = orientation_ensemble(res, 6, np.random.default_rng(0))
    assert graphs
    for par in graphs:
        arcs = {(["x", "y", "z"].index(s), ["x", "y", "z"].index(t)) for t, ps in par.items() for s, l in ps if l == 0}
        assert _acyclic(3, arcs)
    assert len({tuple(sorted((t, tuple(ps)) for t, ps in g.items())) for g in graphs}) > 1
