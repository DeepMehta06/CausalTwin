"""Application service: workspace state, background jobs and the operations exposed by the API.

The workspace holds one active dataset, one fitted Twin and one active scenario (a simulator state, or the
tail of an uploaded dataset). Long operations run as jobs on a single worker thread so the API stays responsive.
"""
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict

import numpy as np

from causaltwin import baselines, data as data_mod
from causaltwin import twin as twin_mod
from causaltwin.discovery import DiscoveryConfig, DomainKnowledge
from causaltwin.evaluation import harness
from causaltwin.evaluation.ground_truth import SimulatorEstimator, annotate_graph, graph_metrics
from causaltwin.optimizer import OptimizerConfig, SCMEstimator, minimal_intervention
from causaltwin.schema import ACTUATABLE, FAILURE_HORIZON, FAILURE_THRESHOLD, FAILURE_VAR, NAMES, REGIMES, SPEC, TRAIN_REGIMES, schema_dict
from causaltwin.simulator import SimConfig, Simulator, State
from causaltwin.store import Store
from causaltwin.verification import verify

log = logging.getLogger("causaltwin")


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [clean(v) for v in o]
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        v = float(o)
        return v if np.isfinite(v) else None
    if isinstance(o, float):
        return o if np.isfinite(o) else None
    return o


class ServiceError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


class Workspace:
    def __init__(self, store: Store | None = None):
        self.store = store or Store()
        self.store.fail_stale_jobs()
        self.sim = Simulator(SimConfig())
        self.lock = threading.RLock()
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ct-job")
        self.dataset = None
        self.dataset_id: str | None = None
        self.twin = None
        self.twin_id: str | None = None
        self.state: State | None = None
        self.scenario_meta: dict = {}
        self.last_recommendation: dict | None = None
        self._restore()

    def _restore(self) -> None:
        tid = self.store.kv_get("twin_id")
        did = self.store.kv_get("dataset_id")
        if tid and did:
            twin, ds = self.store.load_twin(tid), self.store.load_dataset(did)
            if twin is not None and ds is not None:
                self.twin, self.twin_id, self.dataset, self.dataset_id = twin, tid, ds, did
        sc = self.store.kv_get("scenario")
        if sc and sc.get("source") == "simulator":
            self.state = self.sim.initial_state(sc["regime"], sc["seed"])
            self.scenario_meta = sc

    def run_job(self, kind: str, fn) -> str:
        jid = self.store.create_job(kind)

        def work():
            self.store.update_job(jid, status="running", message="running")
            try:
                def progress(stage, done, total):
                    self.store.update_job(jid, progress=float(done) / max(total, 1), message=f"{stage} {done}/{total}")

                result_id = fn(progress)
                self.store.update_job(jid, status="done", progress=1.0, message="done", result_id=result_id, finished=time.time())
            except Exception as exc:
                log.exception("job %s failed", kind)
                self.store.update_job(jid, status="failed", error=f"{type(exc).__name__}: {exc}", message="failed", finished=time.time())

        self.pool.submit(work)
        return jid

    def need_twin(self):
        if self.twin is None:
            raise ServiceError("no fitted twin; run discovery or load the demo system first", 409)
        return self.twin

    def need_state(self) -> State:
        if self.state is None:
            raise ServiceError("no active scenario; set one first", 409)
        return self.state

    def history(self) -> np.ndarray:
        st = self.need_state()
        cols = self.need_twin().dataset.columns
        return st.history[:, [NAMES.index(c) for c in cols]]

    def generate_dataset(self, regimes: list[str], steps: int, seed: int, hide: list[str] | None = None, name: str | None = None) -> dict:
        for r in regimes:
            if r not in REGIMES:
                raise ServiceError(f"unknown regime {r!r}")
        ds = harness.training_dataset(self.sim, steps, seed, tuple(regimes))
        if hide:
            bad = [h for h in hide if h not in ds.columns or h == FAILURE_VAR]
            if bad:
                raise ServiceError(f"cannot hide {bad}")
            ds = ds.drop(hide)
        ds.name = name or ds.name
        did = self.store.save_dataset(ds)
        self.dataset, self.dataset_id = ds, did
        self.store.kv_set("dataset_id", did)
        return {"dataset_id": did, **ds.summary()}

    def ingest_csv(self, name: str, content: bytes) -> dict:
        try:
            ds = data_mod.from_csv(name, content)
        except data_mod.DatasetError as exc:
            raise ServiceError(str(exc), 422) from exc
        did = self.store.save_dataset(ds)
        self.dataset, self.dataset_id = ds, did
        self.store.kv_set("dataset_id", did)
        return {"dataset_id": did, **ds.summary()}

    def run_discovery(self, dataset_id: str | None, cfg: DiscoveryConfig, n_bootstrap: int, progress=None) -> str:
        ds = self.store.load_dataset(dataset_id) if dataset_id else self.dataset
        if ds is None:
            raise ServiceError("no dataset available", 409)
        did = dataset_id or self.dataset_id
        tw = twin_mod.build_twin(ds, cfg, n_bootstrap, progress=(lambda d, n: progress("stability", d, n)) if progress else None)
        tid = self.store.save_twin(tw)
        with self.lock:
            self.twin, self.twin_id, self.dataset, self.dataset_id = tw, tid, ds, did
            self.last_recommendation = None
        self.store.kv_set("twin_id", tid)
        self.store.kv_set("dataset_id", did)
        return self.store.save_experiment("discovery", f"discovery on {ds.name}", {"dataset_id": did, "n_bootstrap": n_bootstrap, **tw.discovery.config}, {"discovery": tw.discovery.to_dict(), "summary": tw.summary()})

    def set_scenario(self, regime: str, seed: int, curated: bool = False, note: str | None = None) -> dict:
        if regime not in REGIMES:
            raise ServiceError(f"unknown regime {regime!r}")
        self.state = self.sim.initial_state(regime, seed)
        self.scenario_meta = {"source": "simulator", "regime": regime, "seed": seed, "curated": curated, "note": note}
        self.last_recommendation = None
        self.store.kv_set("scenario", self.scenario_meta)
        return self.scenario()

    def scenario(self) -> dict:
        st = self.need_state()
        baseline_fail = bool(self.sim.rollout(st, None, FAILURE_HORIZON, 1).failed[0, 0])
        return {
            **self.scenario_meta,
            "regime_seen_in_training": self.scenario_meta.get("regime") in (self.dataset.regimes if self.dataset else TRAIN_REGIMES),
            "baseline_fails_matched": baseline_fail,
            "values": {c: float(st.history[-1, i]) for i, c in enumerate(NAMES)},
        }

    def risk(self) -> dict:
        tw = self.need_twin()
        out = twin_mod.current_risk(tw, self.history())
        out["failure_threshold"] = FAILURE_THRESHOLD
        return clean(out)

    def what_if(self, interventions: dict[str, float], n_paths: int, uncertainty_boot: int) -> dict:
        try:
            return clean(twin_mod.what_if(self.need_twin(), self.history(), interventions, n_paths, 0, uncertainty_boot))
        except (KeyError, ValueError) as exc:
            raise ServiceError(str(exc), 422) from exc

    def recommend(self, cfg: OptimizerConfig, uncertainty_boot: int) -> dict:
        out = twin_mod.recommend(self.need_twin(), self.history(), cfg, uncertainty_boot)
        with self.lock:
            self.last_recommendation = out
        self.store.save_experiment("recommendation", "recommendation", {"target_risk": cfg.target_risk, "max_vars": cfg.max_vars, "scenario": self.scenario_meta}, clean(out))
        return clean(out)

    def compare(self, n_replicates: int, target_risk: float) -> dict:
        tw, st = self.need_twin(), self.need_state()
        cols = tw.dataset.columns
        hist = self.history()
        current = {c: float(hist[-1, i]) for i, c in enumerate(cols)}
        cfg = OptimizerConfig(target_risk=target_risk)
        rec = minimal_intervention(SCMEstimator(tw.scm, hist, FAILURE_HORIZON), current, cfg)
        budget = harness._budget(rec.changes)
        choices = {
            "correlation": baselines.correlation_choice(tw.dataset),
            "shap": baselines.shap_choice(tw.risk_model, tw.dataset, current),
            "random": baselines.random_choice(np.random.default_rng(st.seed)),
        }
        plans = {"causaltwin": {c["variable"]: c["to"] for c in rec.changes}}
        for m, ch in choices.items():
            plans[m] = ch.apply(current, budget)
        orec = minimal_intervention(SimulatorEstimator(self.sim, st, FAILURE_HORIZON), current, cfg)
        plans["oracle"] = {c["variable"]: c["to"] for c in orec.changes}
        v = verify(self.sim, st, plans, n_replicates)
        for m, ch in choices.items():
            v["methods"][m]["rationale"] = ch.rationale
            v["methods"][m]["variable"] = ch.variable
        v["methods"]["causaltwin"]["rationale"] = rec.explanation
        v["methods"]["oracle"]["rationale"] = "Same optimizer driven by the true simulator; an evaluation-only reference, not an upper bound on matched-run success."
        v["recommendation"] = rec.to_dict()
        v["oracle_recommendation"] = orec.to_dict()
        v["budget"] = budget
        v["scenario"] = self.scenario_meta
        self.store.save_experiment("verification", "baseline comparison", {"scenario": self.scenario_meta, "target_risk": target_risk}, clean(v))
        return clean(v)

    def verify_plan(self, interventions: dict[str, float], n_replicates: int) -> dict:
        st = self.need_state()
        plans = {"proposed": interventions}
        return clean(verify(self.sim, st, plans, n_replicates))

    def find_demo_scenario(self, max_seeds: int = 80, target_risk: float = 0.25) -> dict:
        tw = self.need_twin()
        cols = tw.dataset.columns
        tried = 0
        for k in range(max_seeds):
            reg = ("high_load", "nominal")[k % 2]
            seed = 4200 + k
            st = self.sim.initial_state(reg, seed)
            if not self.sim.rollout(st, None, FAILURE_HORIZON, 1).failed[0, 0]:
                continue
            hist = st.history[:, [NAMES.index(c) for c in cols]]
            p = tw.risk_model.predict_state({c: float(hist[-1, i]) for i, c in enumerate(cols)})
            if p < 0.55:
                continue
            tried += 1
            current = {c: float(hist[-1, i]) for i, c in enumerate(cols)}
            rec = minimal_intervention(SCMEstimator(tw.scm, hist, FAILURE_HORIZON), current, OptimizerConfig(target_risk=target_risk))
            if not (rec.feasible and rec.needed):
                continue
            v = verify(self.sim, st, {"causaltwin": {c["variable"]: c["to"] for c in rec.changes}}, 60, trace=False)
            if v["methods"]["causaltwin"]["failure_avoided_matched"]:
                return self.set_scenario(reg, seed, True, f"Curated by search: baseline fails, classifier risk {p:.0%}, CausalTwin fix verified. Candidates examined: {tried}. Unselected results are in the Evaluation view.")
        raise ServiceError("no demo scenario found within the search budget", 404)

    def bootstrap(self, progress=None) -> str:
        notify = progress or (lambda *_: None)
        notify("generating data", 0, 4)
        self.generate_dataset(list(TRAIN_REGIMES), 3000, 11, None, "demo-system")
        notify("causal discovery", 1, 4)
        exp = self.run_discovery(self.dataset_id, DiscoveryConfig(), 6, progress)
        notify("demo scenario", 2, 4)
        self.find_demo_scenario()
        notify("seeding evaluation", 3, 4)
        return exp

    def launch_evaluation(self, params: dict) -> str:
        def fn(progress):
            opt = OptimizerConfig(target_risk=params.get("target_risk", 0.25))
            res = harness.run_evaluation(
                n_episodes=params.get("n_episodes", 200),
                train_steps=params.get("train_steps", 3000),
                seed=params.get("seed", 11),
                opt=opt,
                verify_replicates=params.get("verify_replicates", 100),
                calibration_per_regime=params.get("calibration_per_regime", 100),
                progress=progress,
            )
            res["meta"] = {"created": time.time(), "source": "run_evaluation", "params": params}
            return self.store.save_experiment("evaluation", f"evaluation ({res['config']['n_episodes']} episodes)", params, clean(res))

        return self.run_job("evaluation", fn)

    def graph(self, reveal: bool = False) -> dict:
        tw = self.need_twin()
        out = {
            "variables": [
                {**{k: v for k, v in s.items()}, "is_failure": s["name"] == FAILURE_VAR}
                for s in schema_dict()
                if s["name"] in tw.dataset.columns
            ],
            "edges": [e for e in tw.discovery.to_dict()["edges"]],
            "unoriented": tw.discovery.to_dict()["unoriented"],
            "config": tw.discovery.config,
            "warnings": tw.discovery.warnings,
            "n_obs": tw.discovery.n_obs,
            "runtime_s": tw.discovery.runtime_s,
            "confidence": tw.confidence.to_dict(),
        }
        if reveal:
            out["ground_truth"] = annotate_graph(tw.discovery)
            out["graph_metrics"] = graph_metrics(tw.discovery, list(tw.dataset.columns))
        return clean(out)

    def reset(self) -> None:
        self.store.reset()
        self.dataset = self.twin = self.state = None
        self.dataset_id = self.twin_id = None
        self.scenario_meta = {}
        self.last_recommendation = None

    def status(self) -> dict:
        return clean(
            {
                "twin_ready": self.twin is not None,
                "dataset": self.dataset.summary() if self.dataset else None,
                "dataset_id": self.dataset_id,
                "scenario": self.scenario_meta or None,
                "has_recommendation": self.last_recommendation is not None,
                "discovery_edges": len(self.twin.discovery.edges) if self.twin else 0,
                "confidence_primary": self.twin.confidence.primary_status() if self.twin else None,
            }
        )
