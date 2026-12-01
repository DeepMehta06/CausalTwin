"""FastAPI application. Heavy operations (discovery, bootstrap, evaluation) run as polled background jobs."""
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from causaltwin import __version__
from causaltwin.discovery import DiscoveryConfig, DomainKnowledge
from causaltwin.optimizer import OptimizerConfig
from causaltwin.schema import ACTUATABLE, FAILURE_HORIZON, FAILURE_THRESHOLD, FAILURE_VAR, HELD_OUT_REGIME, REGIMES, TRAIN_REGIMES, schema_dict
from causaltwin.service import ServiceError, Workspace, clean

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("causaltwin.api")
SEED_FILE = Path(__file__).resolve().parents[2] / "seed" / "evaluation_seed.json"
STARTED = time.time()


def get_ws(request: Request) -> Workspace:
    return request.app.state.ws


def import_seed(ws: Workspace) -> None:
    if ws.store.latest_experiment("evaluation") is None and SEED_FILE.exists():
        seed = json.loads(SEED_FILE.read_text())
        seed.setdefault("meta", {})["seeded_from_file"] = True
        ws.store.save_experiment("evaluation", "seeded evaluation (produced by run_evaluation, shipped with the repository)", seed.get("meta", {}).get("params", {}), seed)
        log.info("imported seeded evaluation from %s", SEED_FILE)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.ws = Workspace()
    import_seed(app.state.ws)
    yield


app = FastAPI(title="CausalTwin-Verified API", version=__version__, lifespan=lifespan, description="Causal discovery, minimal intervention search and simulator verification.")
origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(ServiceError)
async def service_error(_: Request, exc: ServiceError):
    return JSONResponse(status_code=exc.status, content={"detail": str(exc)})


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception):
    log.exception("unhandled error")
    return JSONResponse(status_code=500, content={"detail": f"{type(exc).__name__}: {exc}"})


class HealthResponse(BaseModel):
    status: str
    version: str
    uptime_s: float
    twin_ready: bool
    failure_threshold: float
    horizon: int


class JobResponse(BaseModel):
    id: str
    kind: str
    status: str
    progress: float
    message: str | None = None
    result_id: str | None = None
    error: str | None = None
    created: float
    finished: float | None = None


class GenerateRequest(BaseModel):
    regimes: list[str] = Field(default_factory=lambda: list(TRAIN_REGIMES))
    steps_per_regime: int = Field(3000, ge=400, le=20000)
    seed: int = 11
    hide_variables: list[str] = Field(default_factory=list)
    name: str | None = None


class DiscoveryRequest(BaseModel):
    dataset_id: str | None = None
    tau_max: int = Field(3, ge=1, le=6)
    alpha: float = Field(0.01, gt=0, lt=0.5)
    ci_test: str = Field("parcorr", pattern="^(parcorr|cmiknn)$")
    stability_bootstrap: int = Field(0, ge=0, le=30)
    forbidden_edges: list[tuple[str, str]] = Field(default_factory=list)
    forbid_outgoing_from: list[str] = Field(default_factory=lambda: [FAILURE_VAR])
    forbid_into: list[str] = Field(default_factory=list)


class ScenarioRequest(BaseModel):
    regime: str = "high_load"
    seed: int = 4200


class SimulateRequest(BaseModel):
    interventions: dict[str, float] = Field(default_factory=dict)
    n_replicates: int = Field(1, ge=1, le=500)
    return_paths: bool = True


class WhatIfRequest(BaseModel):
    interventions: dict[str, float]
    n_paths: int = Field(500, ge=50, le=3000)
    uncertainty_bootstrap: int = Field(0, ge=0, le=30)


class RecommendRequest(BaseModel):
    target_risk: float = Field(0.25, gt=0.0, lt=1.0)
    max_vars: int = Field(2, ge=1, le=2)
    uncertainty_bootstrap: int = Field(0, ge=0, le=30)
    weights: dict[str, float] = Field(default_factory=dict)


class VerifyRequest(BaseModel):
    interventions: dict[str, float] | None = None
    n_replicates: int = Field(100, ge=10, le=500)


class CompareRequest(BaseModel):
    target_risk: float = Field(0.25, gt=0.0, lt=1.0)
    n_replicates: int = Field(100, ge=10, le=500)


class EvaluationRequest(BaseModel):
    n_episodes: int = Field(200, ge=6, le=400)
    train_steps: int = Field(3000, ge=800, le=10000)
    seed: int = 11
    target_risk: float = Field(0.25, gt=0.0, lt=1.0)
    verify_replicates: int = Field(100, ge=20, le=300)
    calibration_per_regime: int = Field(100, ge=10, le=300)


@app.get("/api/health", response_model=HealthResponse, tags=["system"])
def health(request: Request):
    ws = get_ws(request)
    return HealthResponse(status="ok", version=__version__, uptime_s=time.time() - STARTED, twin_ready=ws.twin is not None, failure_threshold=FAILURE_THRESHOLD, horizon=FAILURE_HORIZON)


@app.get("/api/schema", tags=["system"])
def schema():
    return {"variables": schema_dict(), "actuatable": list(ACTUATABLE), "regimes": list(REGIMES), "train_regimes": list(TRAIN_REGIMES), "held_out_regime": HELD_OUT_REGIME, "failure_variable": FAILURE_VAR, "failure_threshold": FAILURE_THRESHOLD, "horizon": FAILURE_HORIZON}


@app.get("/api/status", tags=["system"])
def status(request: Request):
    return get_ws(request).status()


@app.post("/api/bootstrap", response_model=JobResponse, tags=["system"], summary="Load the preconfigured demonstration system (generate, discover, pick scenario)")
def bootstrap(request: Request):
    ws = get_ws(request)
    return ws.store.get_job(ws.run_job("bootstrap", ws.bootstrap))


@app.post("/api/reset", tags=["system"], summary="Reset the demonstration environment (deletes stored experiments and artifacts)")
def reset(request: Request):
    ws = get_ws(request)
    ws.reset()
    import_seed(ws)
    return {"status": "reset"}


@app.post("/api/datasets/generate", tags=["data"])
def generate(body: GenerateRequest, request: Request):
    return get_ws(request).generate_dataset(body.regimes, body.steps_per_regime, body.seed, body.hide_variables, body.name)


@app.post("/api/datasets/ingest", tags=["data"], summary="Ingest a CSV of sensor logs (optional 'regime' column splits segments)")
async def ingest(request: Request, file: UploadFile = File(...), name: str = Form("uploaded")):
    content = await file.read()
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(413, "file too large")
    return get_ws(request).ingest_csv(name or file.filename or "uploaded", content)


@app.get("/api/datasets", tags=["data"])
def datasets(request: Request):
    return get_ws(request).store.list_datasets()


@app.get("/api/datasets/{dataset_id}", tags=["data"])
def dataset_detail(dataset_id: str, request: Request, rows: int = 50):
    ws = get_ws(request)
    ds = ws.store.load_dataset(dataset_id)
    if ds is None:
        raise HTTPException(404, "dataset not found")
    return clean({**ds.summary(), "preview": ds.frame().head(rows).to_dict(orient="records")})


@app.post("/api/simulate", tags=["simulation"], summary="Run the simulator from the active scenario, optionally under an intervention")
def simulate(body: SimulateRequest, request: Request):
    ws = get_ws(request)
    st = ws.need_state()
    try:
        res = ws.sim.rollout(st, [{}, body.interventions] if body.interventions else [{}], FAILURE_HORIZON, body.n_replicates, return_paths=body.return_paths)
    except KeyError as exc:
        raise ServiceError(str(exc), 422) from exc
    out = {"failure_rate": res.failed.mean(1).tolist(), "peak_failure_index": res.f_max.mean(1).tolist(), "metadata": res.metadata, "labels": ["baseline"] + (["intervened"] if body.interventions else [])}
    if res.paths is not None:
        from causaltwin.schema import INDEX, NAMES

        out["failure_index_path"] = res.paths[:, 0, :, INDEX[FAILURE_VAR]].tolist()
        out["variables"] = list(NAMES)
    return clean(out)


@app.post("/api/discovery/run", response_model=JobResponse, tags=["discovery"])
def run_discovery(body: DiscoveryRequest, request: Request):
    ws = get_ws(request)
    cfg = DiscoveryConfig(
        tau_max=body.tau_max,
        alpha=body.alpha,
        ci_test=body.ci_test,
        domain=DomainKnowledge(forbidden_edges=[tuple(e) for e in body.forbidden_edges], forbid_outgoing_from=body.forbid_outgoing_from, forbid_into=body.forbid_into),
    )
    if body.dataset_id is None and ws.dataset is None:
        raise ServiceError("no dataset: generate or ingest one first", 409)
    return ws.store.get_job(ws.run_job("discovery", lambda progress: ws.run_discovery(body.dataset_id, cfg, body.stability_bootstrap, progress)))


@app.get("/api/graph", tags=["discovery"], summary="Discovered causal graph; reveal=true adds evaluation-only ground-truth annotations")
def graph(request: Request, reveal: bool = False):
    return get_ws(request).graph(reveal)


@app.get("/api/state", tags=["scenario"])
def state(request: Request):
    return get_ws(request).scenario()


@app.post("/api/state", tags=["scenario"])
def set_state(body: ScenarioRequest, request: Request):
    return get_ws(request).set_scenario(body.regime, body.seed)


@app.post("/api/scenario/demo", tags=["scenario"], summary="Search for a demonstration scenario (disclosed as curated)")
def demo_scenario(request: Request):
    return get_ws(request).find_demo_scenario()


@app.get("/api/risk/current", tags=["risk"])
def risk(request: Request):
    return get_ws(request).risk()


@app.post("/api/whatif", tags=["intervention"])
def whatif(body: WhatIfRequest, request: Request):
    return get_ws(request).what_if(body.interventions, body.n_paths, body.uncertainty_bootstrap)


@app.post("/api/recommend", tags=["intervention"])
def recommend(body: RecommendRequest, request: Request):
    cfg = OptimizerConfig(target_risk=body.target_risk, max_vars=body.max_vars, weights=body.weights)
    return get_ws(request).recommend(cfg, body.uncertainty_bootstrap)


@app.post("/api/verify", tags=["verification"], summary="Replay an intervention (default: the last recommendation) in the simulator")
def verify_endpoint(body: VerifyRequest, request: Request):
    ws = get_ws(request)
    iv = body.interventions
    if iv is None:
        if ws.last_recommendation is None or not ws.last_recommendation.get("changes"):
            raise ServiceError("no recommendation to verify; request one first", 409)
        iv = {c["variable"]: c["to"] for c in ws.last_recommendation["changes"]}
    return ws.verify_plan(iv, body.n_replicates)


@app.post("/api/baselines/compare", tags=["verification"], summary="CausalTwin vs correlation, SHAP, random and oracle on the active scenario")
def compare(body: CompareRequest, request: Request):
    return get_ws(request).compare(body.n_replicates, body.target_risk)


@app.post("/api/evaluation/run", response_model=JobResponse, tags=["evaluation"])
def evaluation_run(body: EvaluationRequest, request: Request):
    ws = get_ws(request)
    return ws.store.get_job(ws.launch_evaluation(body.model_dump()))


@app.get("/api/evaluation/latest", tags=["evaluation"], summary="Latest evaluation without per-episode rows")
def evaluation_latest(request: Request, episodes: bool = False):
    exp = get_ws(request).store.latest_experiment("evaluation")
    if exp is None:
        raise HTTPException(404, "no evaluation stored yet")
    if not episodes:
        exp["result"].pop("episodes", None)
    return exp


@app.get("/api/experiments", tags=["evaluation"])
def experiments(request: Request, kind: str | None = None, limit: int = 50):
    return get_ws(request).store.list_experiments(kind, limit)


@app.get("/api/experiments/{experiment_id}", tags=["evaluation"])
def experiment(experiment_id: str, request: Request):
    exp = get_ws(request).store.get_experiment(experiment_id)
    if exp is None:
        raise HTTPException(404, "experiment not found")
    return exp


@app.get("/api/jobs", tags=["jobs"])
def jobs(request: Request):
    return get_ws(request).store.list_jobs()


@app.get("/api/jobs/{job_id}", response_model=JobResponse, tags=["jobs"])
def job(job_id: str, request: Request):
    j = get_ws(request).store.get_job(job_id)
    if j is None:
        raise HTTPException(404, "job not found")
    return j
