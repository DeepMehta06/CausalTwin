"""Root-cause audit of the V1 DoTime results. Development diagnostics on the already-inspected 900 episodes (no new discovery runs)."""
import collections
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
rows = [json.loads(l) for l in open(ROOT / "results" / "dotime_episodes.jsonl")]
out = {}


def obs_edges(g):
    hid = set(g.get("hidden", []))
    return {(a, b, l) for a, b, l in g["edges"] if a != b and a not in hid and b not in hid}


lagc = collections.Counter()
stat = collections.defaultdict(lambda: collections.Counter())
for r in rows:
    gt = obs_edges(r["graph"])
    tri = {tuple(t) for t in r["triples"]}
    und = {tuple(sorted(p)) for p in r["unoriented"]}
    pairs_dir = {(a, b) for a, b, _ in tri}
    for a, b, l in gt:
        lagc[l] += 1
        key = "lag0" if l == 0 else "lag1+"
        s = stat[key]
        s["n"] += 1
        if (a, b, l) in tri:
            s["found_exact"] += 1
        if (a, b) in pairs_dir:
            s["found_dir_pair"] += 1
        elif (b, a) in pairs_dir:
            s["found_reversed"] += 1
        elif tuple(sorted((a, b))) in und:
            s["found_unoriented"] += 1
        else:
            s["missed"] += 1
out["true_observed_nonself_edges_by_lag"] = dict(lagc)
out["pcmci_recall_by_edge_type"] = {k: dict(v) for k, v in stat.items()}
out["max_true_lag"] = max(l for r in rows for _, _, l in r["graph"]["edges"])

byst = collections.defaultdict(lambda: collections.Counter())
for r in rows:
    g = r["graph"]
    s = byst[r["structure"]]
    s["n"] += 1
    s["hidden_vars"] += len(g.get("hidden", []))
    s["obs_vars"] += r["obs_vars"]
out["structures"] = {k: dict(v) for k, v in byst.items()}

path_lag0 = 0
diag = collections.Counter()
for r in rows:
    te = r["y_true"] - r["y_obs"]
    if abs(te) < 0.1:
        continue
    g = r["graph"]
    pl = g["path"][0]["direct_lags"] if g.get("path") else []
    lag0_only = pl == [0]
    diag["scored"] += 1
    diag["scored_direct_effect_lag0_only"] += int(lag0_only)
    for variant in ("frozen", "lag0"):
        for mode in ("int", "cf"):
            p = r["pred"][variant][mode]
            if p is None:
                diag[f"{variant}_{mode}_missing"] += 1
                continue
            p = p[0] if mode == "int" else p
            pe = p - r["y_obs"]
            if abs(pe) < 1e-9:
                diag[f"{variant}_{mode}_zero_effect"] += 1
                if lag0_only:
                    diag[f"{variant}_{mode}_zero_effect_when_lag0_only"] += 1
            elif np.sign(pe) == np.sign(te):
                diag[f"{variant}_{mode}_right_sign"] += 1
            else:
                diag[f"{variant}_{mode}_wrong_sign"] += 1
out["effect_episode_diagnosis"] = dict(diag)
out["query_offset_zero_share"] = float(np.mean([r["query_offset"] == 0 for r in rows]))

cover = {}
for variant in ("frozen", "lag0"):
    z, w, miss_low, miss_high = [], [], 0, 0
    for r in rows:
        p = r["pred"][variant]["int"]
        if p is None:
            continue
        m, lo, hi = p
        w.append(hi - lo)
        if r["y_true"] < lo:
            miss_low += 1
        elif r["y_true"] > hi:
            miss_high += 1
        z.append((r["y_true"] - m))
    n = len(w)
    cover[variant] = {"n": n, "coverage": 1 - (miss_low + miss_high) / n, "miss_below": miss_low / n, "miss_above": miss_high / n, "median_width": float(np.median(w)), "median_abs_err": float(np.median(np.abs(z))), "mean_err_bias": float(np.mean(z))}
out["interval_diagnosis"] = cover

nv = collections.defaultdict(list)
for r in rows:
    gt = obs_edges(r["graph"])
    tri = {tuple(t) for t in r["triples"]}
    pairs = {(a, b) for a, b, _ in tri} | {(b, a) for a, b, _ in tri}
    gp = {(a, b) for a, b, _ in gt}
    if gp:
        nv[r["obs_vars"]].append(len({p for p in gp if p in pairs}) / len(gp))
out["recall_directed_pair_by_n_obs_vars"] = {k: float(np.mean(v)) for k, v in sorted(nv.items())}
json.dump(out, open(ROOT / "results" / "audit_dotime.json", "w"), indent=1, default=float)
print(json.dumps(out, indent=1, default=float))
