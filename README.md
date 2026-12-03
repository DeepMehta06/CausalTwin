# CausalTwin-Verified

A causal digital twin that finds why a system is failing, proposes the smallest corrective change to the variables an operator can set, and **verifies the change in a simulator whose causal structure is hidden from the model**, next to what correlation-based approaches would do.

Built for SNH'26 (SpectoV National Hackathon), AI track, statement SNH-AI-01.

> Don't just predict failures. Discover the cause, find the smallest fix, and prove it works.

Everything runs offline on a CPU. No API keys. All results shown in the app and reported here come from real computation; the evaluation behind them is reproducible from this repository.

## Pitch deck

SNH'26 submission deck in the official format (five sections plus the AI-track checklist; editable PowerPoint with native charts and shapes, speaker notes): [docs/presentation/CausalTwin-Verified-Submission.pptx](docs/presentation/CausalTwin-Verified-Submission.pptx). Every number in it is read from `backend/seed/evaluation_seed.json`; screenshots are real captures of the running app.

| | |
|---|---|
| ![Slide 1: basic information and product cover](docs/presentation/render/s1.png) | ![Slide 2: problem and context](docs/presentation/render/s2.png) |
| ![Slide 3: solution overview and architecture](docs/presentation/render/s3.png) | ![Slide 4: AI track, working product](docs/presentation/render/s4.png) |
| ![Slide 5: impact and demo summary](docs/presentation/render/s5.png) | ![Slide 6: AI track checklist](docs/presentation/render/s6.png) |

Rebuild: `python docs/presentation/build_final.py` then `python docs/presentation/make_submission.py` (needs `python-pptx`; assets in `docs/presentation/assets/`). `build_final.py` writes an intermediate `CausalTwin-Verified-Final.pptx` that `make_submission.py` edits into the Submission deck.

## Screenshots

Captured from the running application (1440 by 900) using the shipped demonstration scenario.

![Launch screen: load the demo system or bring your own data](docs/images/launch.webp)

| | |
|---|---|
| ![Failure risk: classifier and causal-model estimates, no-action forecast, SHAP drivers](docs/images/risk.webp) | ![Causal graph with the ground-truth overlay revealed: the decoy is tagged and false edges are dashed red](docs/images/graph-reveal.webp) |
| **Failure risk.** Two independent estimates, a no-action forecast and what the classifier reacts to. | **Causal graph.** Paths to failure highlighted; ground truth revealed (evaluation only) tags the decoy and marks wrong edges. |
| ![What-if simulator: sliders for the five controllable variables with forecast and downstream effects](docs/images/whatif.webp) | ![Recommendation: smallest change, predicted risk with bootstrap interval, cost, explanation](docs/images/recommend.webp) |
| **What-if simulator.** Set any controllable variable and see the interventional forecast. | **Recommendation.** Cheapest change that meets the target, with a 90% interval and the reasoning. |
| ![Verification: failure-index traces for every plan replayed with identical noise](docs/images/verify.webp) | ![Verification outcomes: failure avoided or not, failure rate over 100 noise draws, risk reduction](docs/images/verify-outcomes.webp) |
| **Verification.** Same starting state and noise for every plan. | **Outcomes.** Correlation acts on the decoy and fails; CausalTwin and the oracle avoid the failure. |
| ![Evaluation: success rates with confidence intervals by regime](docs/images/evaluation.webp) | ![Limits and confidence: live confounding status and measured detection power](docs/images/limits.webp) |
| **Evaluation.** 200 episodes, three regimes, one held out. | **Limits and confidence.** Live status of the hidden-confounding check and what it cannot show. |

The layout adapts to phones (the workflow rail becomes a horizontal scroller):

<img src="docs/images/mobile.webp" alt="Mobile layout of the failure risk view" width="260">

## Problem

Failure-prediction models say "failure likely" but not what to change. Acting on the variable that correlates with failure can do nothing (a decoy that tracks a common cause) or the wrong thing (a feedback controller that makes protective actions look harmful). Existing causal libraries supply the building blocks; they do not return a verified minimal fix.

## What it does

| Capability | Implementation |
|---|---|
| Simulate a plant with known truth | 18 variables, three regimes, feedback loop, confounded decoy control, three nonlinear mechanisms (`backend/causaltwin/simulator/`) |
| Discover the causal graph | PCMCI+ (Tigramite) with domain constraints and edge stability |
| Model and intervene | Structural causal model with `do()`, batch rollouts, counterfactuals, bootstrap uncertainty |
| Estimate failure risk | Calibrated gradient-boosted classifier with SHAP drivers |
| Recommend the smallest fix | Bounded search over actuatable variables minimizing a range-normalized cost subject to a risk target |
| Warn about weak identification | Residual-based hidden-confounding check with five explicit statuses |
| Verify | Replay in the simulator with common random numbers; baselines at matched effort; oracle |
| Evaluate | 200 seeded failure episodes, three regimes (one held out), confidence intervals, paired tests, calibration |
| Explore | Next.js dashboard: graph explorer, what-if sliders, recommendation, verification, evaluation, limits |

## Results (final application)

200 failure episodes, target risk 25%, seed 11; full detail in [docs/evaluation.md](docs/evaluation.md).

| Method | Failure avoided, matched run (95% CI) | Mean risk reduction over 100 noise draws |
|---|---|---|
| CausalTwin | 26.0% (20 to 32) | 13.2 pts |
| Correlation | 0.0% (0 to 2) | 0.0 pts |
| SHAP | 31.0% (25 to 38) | 9.2 pts |
| Random | 15.5% (11 to 21) | 0.1 pts |
| Oracle (true simulator, same optimizer) | 21.0% (16 to 27) | 13.2 pts |

* Graph recovery against the hidden truth: precision 93.2%, recall 100%, F1 0.965, SHD 3; the decoy was not linked to failure.
* The correlation baseline chose the decoy `exhaust_damper` in all 200 episodes and never avoided the failure.
* CausalTwin's risk reduction equals the oracle's. SHAP is not significantly different from CausalTwin on matched-run success (p = 0.17) because the levers here vary independently of confounders.
* **On the held-out regime CausalTwin is weaker** (13.6% matched success). No feasible fix existed for CausalTwin in 93 of 200 episodes.
* Calibration on 300 random states: classifier AUROC 0.844, Brier 0.149, ECE 0.046.

These are measurements on a synthetic plant written by the same author as the estimators. See [docs/limitations.md](docs/limitations.md).

## Quick start (Docker)

```bash
git clone https://github.com/DeepMehta06/CausalTwin.git
cd CausalTwin
docker compose up --build
```

Open http://localhost:3000, click **Load demo system** (about a minute), then follow the workflow rail from top to bottom. The API is at http://localhost:8000 (interactive docs at `/docs`).

If port 3000 or 8000 is taken, copy `.env.example` to `.env` and change `FRONTEND_PORT` / `BACKEND_PORT`; the frontend is rebuilt with the matching API address.

```bash
docker compose down        # stop, keep stored data
docker compose down -v     # stop and delete the data volume (full reset)
```

The in-app **Reset environment** button (or `POST /api/reset`) also clears stored datasets, models and experiments. The first build downloads about 1 GB of Python packages; images are 1.1 GB (backend) and 340 MB (frontend). No GPU or CUDA is used.

## Demo workflow

1. **Load demo system**: generates 6,000 simulated readings, discovers the graph, picks a failing scenario.
2. **Causal graph**: highlight paths to failure; optionally reveal ground truth (labelled evaluation only).
3. **Failure risk**: classifier and causal-model estimates, SHAP drivers, no-action forecast.
4. **What-if simulator**: drag any of the five controllable variables and watch risk and downstream effects update.
5. **Recommendation**: set a target risk, find the smallest fix, read the uncertainty interval and the explanation.
6. **Verification**: replay CausalTwin, correlation, SHAP, random and oracle plans in the simulator.
7. **Evaluation**: browse the 200-episode results by regime, or run a new evaluation.
8. **Limits and confidence**: live confounding status and the measured limits of the check.

A three-minute script is in [docs/demo-script.md](docs/demo-script.md). The demonstration scenario is selected by search so that a fix exists; the app says so, and the Evaluation view shows unselected results.

## Architecture

```mermaid
flowchart LR
    B["Browser<br/>Next.js, React Flow, Recharts"] -->|JSON over HTTP| A["FastAPI<br/>typed endpoints, job runner"]
    A --> W["Workspace<br/>dataset, fitted twin, scenario"]
    W --> DB[("SQLite and joblib<br/>Docker volume")]
    subgraph P["Production modules (no ground truth)"]
        D["discovery"] --> S["SCM"] --> O["optimizer"]
        S --> C["confidence"]
        R["risk model"]
    end
    subgraph T["Simulator"]
        E["engine (public)"] --> X["_truth (private)"]
    end
    subgraph V["Evaluation"]
        G["oracle and graph metrics"]
        H["harness and statistics"]
    end
    W --> P
    W --> E
    G --> X
    H --> G
    classDef secret fill:#3a1f1f,stroke:#e8715f,color:#fff
    class X secret
```

The production modules never import the simulator; an automated AST test enforces it. The true graph (red) is readable only by the simulator engine and the evaluation package.

```mermaid
flowchart LR
    L["Logs"] --> D["Discover graph<br/>PCMCI+"] --> M["Fit SCM"] --> R["Simulate under do(x)"] --> O["Cheapest x at or below target"] --> V["Verify in simulator"] --> B["Compare with baselines"]
    M --> W["Confidence checks"] --> O
```

See [docs/architecture.md](docs/architecture.md) for the full component, sequence and job diagrams.

## Technology

Backend: Python 3.11, FastAPI, Tigramite (PCMCI+), scikit-learn, SHAP, NumPy, SciPy, pandas, NetworkX, Numba, SQLite, joblib. Frontend: Next.js 16, TypeScript, Tailwind CSS v4, shadcn/ui, React Flow (`@xyflow/react`), Recharts, GSAP, Lenis, Vanta.js with three.js, React Bits `CountUp`. Delivery: Docker Compose.

## Repository layout

```
backend/
  causaltwin/        simulator/, discovery.py, scm.py, risk.py, optimizer.py, confidence.py,
                     baselines.py, verification.py, twin.py, service.py, store.py, evaluation/, api/
  tests/             simulator, isolation, discovery, SCM, risk, optimizer, confidence, verification, API
  scripts/run_evaluation.py
  seed/evaluation_seed.json   output of the shipped evaluation run
frontend/            Next.js app
spike/               feasibility spike (see below), preserved unchanged
docs/                architecture, methodology, algorithms, simulator, evaluation, limitations, api, demo-script
```

## Run without Docker

```powershell
conda create -n causaltwin python=3.11
conda activate causaltwin
pip install -r backend/requirements-dev.txt
cd backend; python -m pytest tests          # 49 tests
python -m uvicorn causaltwin.api.main:app --port 8000
# second terminal
cd frontend; npm install; npm run dev
```

## Evaluation methodology

Fit on `nominal` and `high_load` logs; evaluate on failing episodes from those and from the held-out `degraded_cooling` regime; every baseline spends the same normalized cost; success is judged by the simulator both on the matched noise stream and across 100 fresh draws; Wilson intervals and exact McNemar tests. Details in [docs/evaluation.md](docs/evaluation.md) and [docs/methodology.md](docs/methodology.md). Reproduce:

```powershell
python backend/scripts/run_evaluation.py --episodes 200 --seed 11 --target 0.25
```

## Earlier feasibility spike (not final-application results)

`spike/` holds the 90-minute feasibility study run before the build: a 15-variable linear-Gaussian system, PCMCI+ recovery, SCM `do()` checks, a 20-seed robustness sweep and the first version of the hidden-confounding check. Key spike findings, on that different system:

* With all variables observed: edge F1 at least 0.92 in every run, decoy never linked, `do()` effect sign correct in 80 of 80 runs.
* With the confounder hidden: the decoy was linked to failure in 78 of 80 runs while edge F1 stayed above 0.94.
* Residual-check detection of a hidden confounder: 15% / 25% / 70% / 100% at 500 / 1,000 / 2,000 / 5,000 observations; no false alarms in 80 observed runs.

Those numbers appear in the app only as labelled spike results. Raw files (`sweep20_*`, `ident20_*`) are unchanged.

## Limitations

Synthetic, author-written ground truth; edges are hypotheses; the confounding check has limited power; same-step links are excluded; weaker performance on the held-out regime; many failures have no feasible fix; no demonstrated advantage over SHAP on matched-run success. Full list: [docs/limitations.md](docs/limitations.md).

## Third-party software and data

Tigramite (GPL-3.0) for PCMCI+; scikit-learn, SHAP, NumPy, SciPy, pandas, NetworkX, Numba; FastAPI, Uvicorn, Pydantic; Next.js, React, Tailwind CSS, shadcn/ui, Base UI, `@xyflow/react`, Recharts, GSAP, Lenis, Vanta.js, three.js, Motion; React Bits (`CountUp`, from the React Bits registry); Hanken Grotesk and JetBrains Mono fonts (self-hosted via Fontsource). **No external dataset is used**: all data is generated by the included simulator. No language model or hosted AI service is used at runtime. Development was assisted by an AI coding tool; the author is responsible for explaining the code.

## License

See [LICENSE](LICENSE). Note that Tigramite is GPL-3.0; check compatibility before redistributing a combined work.
