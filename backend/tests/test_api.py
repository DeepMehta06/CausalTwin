import time

import pytest
from fastapi.testclient import TestClient

from causaltwin.api.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def wait(client, job, timeout=600):
    t = time.time()
    while time.time() - t < timeout:
        j = client.get(f"/api/jobs/{job['id']}").json()
        if j["status"] in ("done", "failed"):
            return j
        time.sleep(1.0)
    raise AssertionError("job timeout")


def test_health_and_schema(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["twin_ready"] is False
    s = client.get("/api/schema").json()
    assert "coolant_flow" in s["actuatable"] and len(s["variables"]) >= 15


def test_requires_twin_before_use(client):
    assert client.get("/api/risk/current").status_code == 409
    assert client.get("/api/graph").status_code == 409
    assert client.post("/api/verify", json={}).status_code in (409,)


def test_validation_errors(client):
    assert client.post("/api/recommend", json={"target_risk": 3}).status_code == 422
    assert client.post("/api/datasets/generate", json={"regimes": ["moon"]}).status_code == 400
    r = client.post("/api/datasets/ingest", files={"file": ("x.csv", b"a,b\n1,2\n")}, data={"name": "x"})
    assert r.status_code == 422


def test_full_workflow(client):
    job = wait(client, client.post("/api/bootstrap").json())
    assert job["status"] == "done", job
    st = client.get("/api/status").json()
    assert st["twin_ready"] and st["scenario"]["curated"] is True

    g = client.get("/api/graph").json()
    assert g["edges"] and "ground_truth" not in g
    gr = client.get("/api/graph", params={"reveal": True}).json()
    assert "ground_truth" in gr and gr["graph_metrics"]["recall"] > 0.8

    risk = client.get("/api/risk/current").json()
    assert 0 <= risk["classifier_probability"] <= 1

    w = client.post("/api/whatif", json={"interventions": {"coolant_flow": 85}, "n_paths": 200}).json()
    assert w["p_fail_intervened"] <= w["p_fail_baseline"] + 0.05
    assert client.post("/api/whatif", json={"interventions": {"coolant_flow": 9999}}).status_code == 422
    assert client.post("/api/whatif", json={"interventions": {"nope": 1}}).status_code == 422

    rec = client.post("/api/recommend", json={"target_risk": 0.25, "uncertainty_bootstrap": 4}).json()
    assert rec["needed"] and rec["changes"] and rec["confidence"]["primary"]
    assert all(c["variable"] in client.get("/api/schema").json()["actuatable"] for c in rec["changes"])

    v = client.post("/api/verify", json={"n_replicates": 30}).json()
    assert v["baseline"]["failed_matched"] is True
    assert "proposed" in v["methods"]

    cmp_ = client.post("/api/baselines/compare", json={"n_replicates": 30}).json()
    assert set(cmp_["methods"]) == {"causaltwin", "correlation", "shap", "random", "oracle"}
    assert cmp_["methods"]["correlation"]["variable"] == "exhaust_damper"

    sim = client.post("/api/simulate", json={"interventions": {"coolant_flow": 90}, "n_replicates": 20}).json()
    assert len(sim["failure_rate"]) == 2

    ev = wait(client, client.post("/api/evaluation/run", json={"n_episodes": 6, "verify_replicates": 20, "calibration_per_regime": 10, "train_steps": 1500}).json())
    assert ev["status"] == "done", ev
    latest = client.get("/api/evaluation/latest").json()
    assert latest["result"]["results"]["overall"]["n"] == 6
    assert client.get("/api/experiments").json()
    assert client.get(f"/api/experiments/{ev['result_id']}").status_code == 200

    assert client.post("/api/reset").json()["status"] == "reset"
    assert client.get("/api/status").json()["twin_ready"] is False
    seeded = client.get("/api/evaluation/latest")
    assert seeded.status_code == 200 and seeded.json()["result"]["meta"]["seeded_from_file"] is True
