# Architecture

```mermaid
flowchart TB
    subgraph Browser["Browser: Next.js, React Flow, Recharts"]
        UI["Data and discovery, Causal graph, Failure risk, What-if,<br/>Recommendation, Verification, Evaluation, Limits"]
    end
    subgraph API["FastAPI service (port 8000)"]
        EP["api/main.py: typed requests, validation, error handlers"]
        WS["service.py: Workspace, job runner (single worker thread)"]
        ST[("store.py: SQLite and joblib artifacts in /data")]
    end
    subgraph PROD["Production modules (never see ground truth)"]
        DATA["data.py: datasets, CSV ingestion"]
        DISC["discovery.py: PCMCI+, stability"]
        SCM["scm.py: SCM, do(), counterfactuals"]
        RISK["risk.py: calibrated classifier, SHAP"]
        OPT["optimizer.py: minimal-intervention search"]
        CONF["confidence.py: confounding warnings"]
        BASE["baselines.py: correlation, SHAP, random"]
    end
    subgraph SIM["Simulator"]
        ENG["engine.py: public interface"]
        TRUTH["_truth.py: PRIVATE equations and true graph"]
    end
    subgraph EVAL["Evaluation (may read ground truth)"]
        GT["ground_truth.py: graph metrics, oracle"]
        HAR["harness.py: episodes, statistics"]
        VER["verification.py: replay plans"]
    end
    UI -->|JSON over HTTP| EP
    EP --> WS
    WS <--> ST
    WS --> DATA --> DISC --> SCM
    DATA --> RISK
    SCM --> OPT
    SCM --> CONF
    WS --> ENG
    ENG --> TRUTH
    WS --> VER
    VER --> ENG
    HAR --> GT
    GT --> TRUTH
    HAR --> OPT
    HAR --> BASE
    classDef secret fill:#3a1f1f,stroke:#e8715f,color:#fff
    class TRUTH secret
```

The red node is the only place the true causal structure exists. Arrows into it come from the simulator engine and from the evaluation package only.

## Trust boundary

Everything in the left column is what a deployment on real data would contain. It receives observation logs and a public schema (variable names, ranges, which variables are actuatable, the failure definition). It never receives the simulator, the true graph, the decoy's identity or the regime parameters. The boundary is enforced by an AST test, not by convention (`backend/tests/test_isolation.py`).

The service layer sits outside the boundary because it orchestrates both sides: it generates logs from the simulator, hands them to the production modules, and later calls verification and the evaluation oracle.

## Data flow for one session

1. `POST /api/datasets/generate` (or `ingest`) creates a `Dataset`: segments per regime, validated and stored.
2. `POST /api/discovery/run` (job) runs PCMCI+, optionally stability reruns, fits the SCM, the risk model and the confidence report, and stores a `Twin`.
3. `GET /api/graph`, `/api/risk/current` read the twin; `POST /api/whatif`, `/api/recommend` run SCM rollouts from the active scenario's last three observed rows.
4. `POST /api/verify` and `/api/baselines/compare` replay plans in the simulator.
5. `POST /api/evaluation/run` (job) runs the full protocol with a freshly trained twin and stores the result.

## Concurrency

Long operations (bootstrap, discovery, evaluation) return a job id immediately and run on a single worker thread; the client polls `GET /api/jobs/{id}`. Interactive calls (what-if, recommend, compare) run in FastAPI's thread pool. BLAS and Numba thread counts are pinned to one: unpinned, parallel numerical libraries oversubscribed a 24-thread laptop and crashed it during development. Jobs interrupted by a restart are marked failed on the next start.

## Persistence

`/data` (a Docker volume; `backend/data/` locally) holds `causaltwin.sqlite` (experiments, jobs, workspace pointers, dataset index) and `artifacts/*.joblib` (datasets and fitted twins). On start the workspace restores the last twin and scenario. `POST /api/reset` deletes all of it. On first start the API imports `backend/seed/evaluation_seed.json` as an experiment, labelled as shipped with the repository.

## Frontend

Next.js (App Router, TypeScript, Tailwind v4) with shadcn/ui components. React Flow draws the causal graph from `GET /api/graph`; the layout is computed from the discovered edges only. Recharts draws the failure-index traces, calibration and success bars. GSAP and Lenis provide one entrance sequence and smooth scrolling (both disabled under `prefers-reduced-motion`); Vanta draws the launch background. Every number on screen comes from an API response; there are no hardcoded results.

## Deployment

`docker compose up --build` builds two images (Python 3.11 backend, Node 22 standalone frontend), mounts the data volume and waits for the backend health check before starting the frontend. No cloud service, API key or GPU is used.

## Sequence: recommend, then verify

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as FastAPI
    participant W as Workspace
    participant T as Twin (SCM, risk, confidence)
    participant S as Simulator
    U->>A: POST /api/recommend
    A->>W: recommend(config)
    W->>T: SCM rollouts from the last 3 observed rows
    T-->>W: cheapest feasible change, risk before and after
    W-->>U: recommendation, interval, confidence statuses
    U->>A: POST /api/baselines/compare
    W->>T: correlation and SHAP choices from observed data
    W->>S: replay all plans, shared noise (matched run)
    W->>S: replay all plans, 100 fresh noise draws
    S-->>W: failed flags, traces
    W-->>U: outcomes, failure rates, rationale per method
```

## Job lifecycle

```mermaid
stateDiagram-v2
    [*] --> queued: POST starts a job
    queued --> running: worker thread picks it up
    running --> done: result stored, progress 1.0
    running --> failed: exception recorded in error
    queued --> failed: backend restarted
    running --> failed: backend restarted
    done --> [*]
    failed --> [*]
```
