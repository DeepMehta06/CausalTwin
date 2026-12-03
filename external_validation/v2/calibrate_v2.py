"""Stage 3: fit the interval scale, the counterfactual interval half-width and the abstention thresholds on the DoTime `dev` split only. Writes v2/calibration_v2.json.

Interventional interval: nominal 5-95% interval scaled about its median by kappa = the 90% quantile of |y_true - median| / nominal half-width (split-conformal style scalar).
Counterfactual interval: median +- the 90% quantile of the absolute dev error.
Abstention: choose (sign agreement, minimum effect in outcome standard deviations) on a small grid to maximise the effect-direction accuracy of non-abstained episodes subject to answering at least 70% (interventional) or 30% (counterfactual, which abstains more because abducted effects are often exactly zero) of the scored episodes; ties go to the higher answer rate.
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
rows = [json.loads(l) for l in open(ROOT / "results" / "v2" / f"dotime_{sys.argv[1]}_dev.jsonl")]
out = {"config": sys.argv[1], "n_dev": len(rows)}

s = []
for r in rows:
    p = r["pred"]["int"]
    if p["mean"] is None:
        continue
    med = (p["q05"] + p["q95"]) / 2
    half = max((p["q95"] - p["q05"]) / 2, 1e-6)
    s.append(abs(r["y_true"] - med) / half)
out["interval_scale_kappa"] = float(np.quantile(s, 0.9))

e = [abs(r["y_true"] - r["pred"]["cf"]["mean"]) for r in rows if r["pred"]["cf"]["mean"] is not None]
out["cf_halfwidth"] = float(np.quantile(e, 0.9))

best = None
grid = []
for agree in (0.6, 0.7, 0.8, 0.9, 1.0):
    for k in (0.0, 0.1, 0.15, 0.25, 0.4):
        for mode in ("int", "cf"):
            hit, keep = [], []
            for r in rows:
                p = r["pred"][mode]
                te = r["y_true"] - r["y_obs"]
                if p["mean"] is None or abs(te) < 0.1:
                    continue
                reliable = p["sign_agreement"] >= agree and abs(p["effect"]) >= k * p["scale"]
                keep.append(reliable)
                hit.append(np.sign(p["effect"]) == np.sign(te))
            keep, hit = np.array(keep), np.array(hit)
            if keep.sum():
                grid.append({"mode": mode, "sign_agreement": agree, "min_effect_sd": k, "answer_rate": float(keep.mean()), "accuracy_answered": float(hit[keep].mean()), "accuracy_all": float(hit.mean()), "n": int(len(hit))})
out["abstention_grid"] = grid
for mode in ("int", "cf"):
    ok = [g for g in grid if g["mode"] == mode and g["answer_rate"] >= (0.7 if mode == "int" else 0.3)]
    b = max(ok, key=lambda g: (round(g["accuracy_answered"], 3), g["answer_rate"]))
    out[f"abstention_{mode}"] = {k: b[k] for k in ("sign_agreement", "min_effect_sd", "answer_rate", "accuracy_answered", "accuracy_all")}
json.dump(out, open(ROOT / "v2" / "calibration_v2.json", "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != "abstention_grid"}, indent=1))
