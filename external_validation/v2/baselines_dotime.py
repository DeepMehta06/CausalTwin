"""Package baselines (Zero, Mean, AR1, VAR-OLS, NaiveOLS, Oracle) on the same episode indices as run_dotime_v2.py. Usage: python v2/baselines_dotime.py <split> <per_struct>"""
import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
START = {"orig": 0, "dev": 100, "test": 600}

if __name__ == "__main__":
    split, per = sys.argv[1], int(sys.argv[2])
    os.environ.setdefault("DOTIME_CACHE", str(ROOT / "data" / "dotime_cache"))
    from dotime import baselines as B
    from dotime.benchmarks import load_benchmark
    from dotime.evaluation import query_obs_levels

    by = {}
    for ep in load_benchmark("dot-Identifiability-v1"):
        by.setdefault(ep.structure, []).append(ep)
    names = ["Zero", "Mean", "AR1", "VAR-OLS", "NaiveOLS", "Oracle"]
    bl = {n: B.get(n) for n in names}
    out = ROOT / "results" / "v2" / f"dotime_baselines_{split}.jsonl"
    with open(out, "w") as f:
        for st, lst in by.items():
            for i, ep in enumerate(lst[START[split] : START[split] + per], start=START[split]):
                row = {"structure": st, "idx": i, "y_true": float(ep.y_true[0]), "y_obs": float(query_obs_levels(ep)[0]), "graph": ep.metadata["graph"], "pred": {n: float(b.predict(ep).reshape(-1)[0]) for n, b in bl.items()}}
                f.write(json.dumps(row, default=float) + "\n")
    print("saved", out)
