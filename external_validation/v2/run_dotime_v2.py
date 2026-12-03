"""DoTime runs for the V2 development: one configuration, one split, one worker, resumable.

Splits (by episode index within each structure; every episode has its own SCM):
  orig  indices 0..99     the 900 episodes already inspected for V1 (development evidence)
  dev   indices 100..     fresh development episodes used for V2 selection
  test  indices 600..     sealed final test: run once, after the V2 configuration is frozen and hashed

The worker receives x_obs, the intervention spec and the query indices only. Ground truth is read by analyze_dotime_v2.py.
Usage: python v2/run_dotime_v2.py <config> <split> <per_struct> [offset]
"""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "v2"))

from common import make_dataset, run_pcmci  # noqa: E402

import numpy as np

from causaltwin.discovery_v2 import DiscoveryConfigV2, discover_v2
from causaltwin.effects_v2 import QueryConfig, predict_query
from causaltwin.scm import SCM
from run_dotime import predict_counterfactual, predict_interventional  # noqa: E402
from configs_v2 import CONFIGS  # noqa: E402

START = {"orig": 0, "dev": 100, "test": 600}
OUTDIR = ROOT / "results" / "v2"


def discover_for(cfg_entry, ds):
    kind = cfg_entry["disc"]
    if kind == "v1fixed":
        res, _ = run_pcmci(ds, 3, 0.01)
        return res
    return discover_v2(ds, DiscoveryConfigV2(**kind))


def episode(task, cfg_entry):
    k, x, a, onset, v, qrow, qvar, y_obs = task
    keep = np.flatnonzero(x.std(0) > 1e-9)
    xk = x[:, keep]
    names = [f"v{i}" for i in keep]
    pos = {int(c): i for i, c in enumerate(keep)}
    ds = make_dataset(f"ep{k}", names, [xk])
    t0 = time.perf_counter()
    res = discover_for(cfg_entry, ds)
    t_disc = time.perf_counter() - t0
    idx = {n: i for i, n in enumerate(names)}
    triples = sorted({(int(keep[idx[e.source]]), int(keep[idx[e.target]]), int(e.lag)) for e in res.edges if e.source != e.target})
    und = sorted({(int(keep[min(idx[e.source], idx[e.target])]), int(keep[max(idx[e.source], idx[e.target])])) for e in res.unoriented})
    out = {"k": k, "discovery_runtime_s": t_disc, "triples": triples, "unoriented": und, "disc_config": res.config, "n_obs_vars": len(keep)}
    a_, q_ = pos[a], pos[qvar]
    t0 = time.perf_counter()
    if cfg_entry["scm"] == "v1":
        scm = SCM(names, res.lagged_parents(), use_contemporaneous=cfg_entry.get("v1_contemp", True)).fit([xk])
        out["pred"] = {"int": predict_interventional(scm, xk, onset, a_, v, qrow, q_, seed=k), "cf": predict_counterfactual(scm, xk, onset, a_, v, qrow, q_)}
    else:
        q = predict_query(res, [xk], xk, onset, a_, v, qrow, q_, y_obs, QueryConfig(seed=k, **cfg_entry.get("query", {})))
        out["pred"] = q
    out["predict_runtime_s"] = time.perf_counter() - t0
    return out


def main():
    cfg_name, split, per = sys.argv[1], sys.argv[2], int(sys.argv[3])
    offset = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    cfg_entry = CONFIGS[cfg_name]
    from dotime.benchmarks import load_benchmark
    from dotime.evaluation import query_obs_levels

    os.environ.setdefault("DOTIME_CACHE", str(ROOT / "data" / "dotime_cache"))
    suite = list(load_benchmark("dot-Identifiability-v1"))
    by = {}
    for gi, ep in enumerate(suite):
        by.setdefault(ep.structure, []).append(ep)
    eps = []
    for st, lst in by.items():
        lo = START[split] + offset
        eps += [(i, e) for i, e in enumerate(lst[lo : lo + per], start=lo)]
    OUTDIR.mkdir(parents=True, exist_ok=True)
    path = OUTDIR / f"dotime_{cfg_name}_{split}.jsonl"
    done = set()
    if path.exists():
        done = {(json.loads(l)["structure"], json.loads(l)["idx"]) for l in open(path)}
    t_start = time.perf_counter()
    n_new = 0
    with open(path, "a") as f:
        for kk, (i, ep) in enumerate(eps):
            if (ep.structure, i) in done:
                continue
            a = int(ep.intervention.targets[0])
            onset = int(min(ep.intervention.times))
            task = (len(done) + n_new, ep.x_obs.numpy().astype(float), a, onset, float(np.asarray(ep.intervention.values).reshape(-1)[0]), int(ep.query_time_idx[0]), int(ep.query_target[0]), float(query_obs_levels(ep)[0]))
            row = episode(task, cfg_entry)
            row.update({"structure": ep.structure, "idx": i, "y_true": float(ep.y_true[0]), "y_obs": task[7], "graph": ep.metadata["graph"], "config": cfg_name, "split": split})
            f.write(json.dumps(row, default=float) + "\n")
            f.flush()
            n_new += 1
    print(cfg_name, split, "new", n_new, "total", len(done) + n_new, "s", round(time.perf_counter() - t_start, 1))


if __name__ == "__main__":
    main()
