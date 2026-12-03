"""Paired bootstrap over episodes between V1 and V2 on the sealed DoTime test, plus per-structure tables. Reads ground truth (scoring stage)."""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "v2"))
from analyze_dotime_v2 import apply_calibration, get  # noqa: E402

split = sys.argv[1]
cal = json.load(open(ROOT / "v2" / "calibration_v2.json"))
L = lambda n: [json.loads(l) for l in open(ROOT / "results" / "v2" / n)]
v1, v2 = L(f"dotime_v1_{split}.jsonl"), apply_calibration(L(f"dotime_v2_candidate_{split}.jsonl"), cal)
nv = {(r["structure"], r["idx"]): r["pred"]["NaiveOLS"] for r in L(f"dotime_baselines_{split}.jsonl")}
rng = np.random.default_rng(1)
keys = [(r["structure"], r["idx"]) for r in v1]
d1 = {(r["structure"], r["idx"]): r for r in v1}
d2 = {(r["structure"], r["idx"]): r for r in v2}


def vec(k, who):
    r = d2[k] if who == "v2" else d1[k]
    p = get(r, "int")
    return p[0] if p else np.nan


yt = np.array([d1[k]["y_true"] for k in keys])
yo = np.array([d1[k]["y_obs"] for k in keys])
p1 = np.array([vec(k, "v1") for k in keys])
p2 = np.array([vec(k, "v2") for k in keys])
pn = np.array([nv[k] for k in keys])
big = np.abs(yt - yo) >= 0.1
n = len(keys)
res = {}
for name, a, b in (("V2 vs V1", p2, p1), ("V2 vs NaiveOLS", p2, pn)):
    ea, eb = (a - yt) ** 2, (b - yt) ** 2
    diffs = []
    for _ in range(2000):
        i = rng.integers(0, n, n)
        diffs.append(np.sqrt(ea[i].mean()) - np.sqrt(eb[i].mean()))
    ha = (np.sign(a - yo) == np.sign(yt - yo))[big]
    hb = (np.sign(b - yo) == np.sign(yt - yo))[big]
    bi = np.flatnonzero(big)
    dd = []
    for _ in range(2000):
        i = rng.integers(0, len(bi), len(bi))
        dd.append(ha[i].mean() - hb[i].mean())
    res[name] = {"rmse_diff": [float(np.sqrt(ea.mean()) - np.sqrt(eb.mean())), *np.quantile(diffs, [0.025, 0.975]).tolist()], "direction_acc_diff": [float(ha.mean() - hb.mean()), *np.quantile(dd, [0.025, 0.975]).tolist()]}
per = {}
for st in sorted({k[0] for k in keys}):
    m = np.array([k[0] == st for k in keys])
    mb = m & big
    f = lambda p: (round(float(np.sqrt(np.mean((p[m] - yt[m]) ** 2))), 3), int(mb.sum()), round(float(np.mean(np.sign(p[mb] - yo[mb]) == np.sign(yt[mb] - yo[mb]))), 2) if mb.any() else None)
    per[st] = {"V1": f(p1), "V2": f(p2), "NaiveOLS": f(pn)}
res["per_structure(rmse,n_scored,dir_acc)"] = per
json.dump(res, open(ROOT / "results" / "v2" / f"paired_{split}.json", "w"), indent=1)
print(json.dumps(res, indent=1))
