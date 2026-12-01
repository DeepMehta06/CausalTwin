import numpy as np
import pytest

from causaltwin import data as data_mod
from causaltwin.discovery import DiscoveryConfig, DomainKnowledge, discover
from causaltwin.evaluation.ground_truth import graph_metrics
from causaltwin.schema import FAILURE_VAR


def test_discovery_recovers_graph(twin, train_ds):
    m = graph_metrics(twin.discovery, list(train_ds.columns))
    assert m["recall"] >= 0.9
    assert m["precision"] >= 0.8
    assert not m["decoy_linked_to_failure"]
    assert m["shd"] == len(m["false_positives"]) + len(m["false_negatives"])


def test_edges_have_valid_lags_and_variables(twin):
    names = set(twin.discovery.variables)
    for e in twin.discovery.edges:
        assert e.source in names and e.target in names
        assert 0 <= e.lag <= twin.discovery.config["tau_max"]
        assert 0.0 <= e.pvalue <= 1.0


def test_domain_constraint_forbids_outgoing_failure_edges(twin):
    assert all(e.source != FAILURE_VAR for e in twin.discovery.edges if e.source != e.target)


def test_forbidden_edge_is_honoured(train_ds):
    cfg = DiscoveryConfig(domain=DomainKnowledge(forbidden_edges=[("coolant_flow", "machine_temp")]))
    res = discover(train_ds, cfg)
    assert not any(e.source == "coolant_flow" and e.target == "machine_temp" for e in res.edges)


def test_csv_ingestion_roundtrip(train_ds):
    csv = train_ds.frame().to_csv(index=False)
    ds = data_mod.from_csv("rt", csv)
    assert ds.n_obs == train_ds.n_obs and len(ds.segments) == 2
    assert np.allclose(ds.segments[0], train_ds.segments[0])


@pytest.mark.parametrize("bad", ["a,b\n1,2\n", "coolant_flow,failure_index\n" + "\n".join("1,2" for _ in range(10)), "coolant_flow,feed_rate,heater_power,valve_position\n" + "\n".join("1,2,3,4" for _ in range(400))])
def test_csv_ingestion_rejects_invalid(bad):
    with pytest.raises(data_mod.DatasetError):
        data_mod.from_csv("bad", bad)


def test_csv_rejects_nan(train_ds):
    df = train_ds.frame().drop(columns=["regime"])
    df.iloc[10, 3] = np.nan
    with pytest.raises(data_mod.DatasetError):
        data_mod.from_csv("nan", df.to_csv(index=False), regime_col=None)
