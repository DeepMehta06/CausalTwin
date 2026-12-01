# API

Base URL: `http://localhost:8000` (configurable). Interactive documentation: `/docs` (Swagger UI) and `/openapi.json`. All bodies are JSON unless noted. Errors return `{"detail": "..."}` with status 400/409/422/500.

| Method and path | Purpose | Notes |
|---|---|---|
| `GET /api/health` | Liveness, version, whether a twin is fitted | |
| `GET /api/schema` | Variables, units, ranges, actuatable set, regimes, failure definition | |
| `GET /api/status` | Active dataset, scenario, edge count, confidence status | |
| `POST /api/bootstrap` | Load the demo system (generate, discover with 6 stability reruns, pick a scenario) | returns a job |
| `POST /api/reset` | Delete stored datasets, models, experiments | |
| `POST /api/datasets/generate` | Simulate logs `{regimes, steps_per_regime, seed, hide_variables}` | `hide_variables:["ambient_temp"]` simulates an unobserved confounder |
| `POST /api/datasets/ingest` | Upload a CSV (multipart `file`, `name`) | 422 with the reason if invalid |
| `GET /api/datasets`, `/api/datasets/{id}` | List, preview | |
| `POST /api/simulate` | Roll out the simulator from the active scenario `{interventions, n_replicates}` | |
| `POST /api/discovery/run` | PCMCI+ `{tau_max, alpha, ci_test, stability_bootstrap, forbidden_edges, ...}`, fits SCM and risk model | returns a job |
| `GET /api/graph?reveal=false` | Discovered graph, confidence report; `reveal=true` adds ground-truth annotations and metrics (evaluation only) | |
| `GET /api/state`, `POST /api/state` | Read or set the active scenario `{regime, seed}` | |
| `POST /api/scenario/demo` | Search for a curated demo scenario | disclosed as curated |
| `GET /api/risk/current` | Classifier probability, SCM probability, category, SHAP drivers | |
| `POST /api/whatif` | Interventional forecast `{interventions, n_paths, uncertainty_bootstrap}` | values outside operating ranges are rejected (422) |
| `POST /api/recommend` | Minimal intervention `{target_risk, max_vars, uncertainty_bootstrap, weights}` | includes confidence statuses |
| `POST /api/verify` | Replay a plan (default: last recommendation) in the simulator | |
| `POST /api/baselines/compare` | CausalTwin vs correlation, SHAP, random, oracle on the active scenario | includes failure-index traces |
| `POST /api/evaluation/run` | Run the evaluation protocol `{n_episodes, target_risk, ...}` | returns a job |
| `GET /api/evaluation/latest?episodes=false` | Latest evaluation | seeded one on first start |
| `GET /api/experiments`, `/api/experiments/{id}` | History of stored experiments | |
| `GET /api/jobs`, `/api/jobs/{id}` | Job status, progress 0 to 1, result id, error | |

## Job lifecycle

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant W as Worker thread
    C->>A: POST /api/discovery/run
    A-->>C: job {id, status: queued}
    A->>W: submit
    loop every second
        C->>A: GET /api/jobs/{id}
        A-->>C: {status: running, progress, message}
    end
    W-->>A: result stored
    C->>A: GET /api/jobs/{id}
    A-->>C: {status: done, result_id}
```

`POST` a job endpoint, receive `{id, status:"queued"}`, poll `GET /api/jobs/{id}` until `status` is `done` or `failed`. `failed` jobs carry `error`.

## Example

```powershell
curl -X POST http://localhost:8000/api/bootstrap
curl http://localhost:8000/api/jobs/<id>
curl -X POST http://localhost:8000/api/recommend -H "Content-Type: application/json" -d '{"target_risk":0.25,"max_vars":2}'
```

## Configuration

Environment variables: `CAUSALTWIN_DATA_DIR` (default `backend/data`), `CORS_ORIGINS` (comma separated), `LOG_LEVEL`.
