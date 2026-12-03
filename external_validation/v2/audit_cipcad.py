"""Cheap observational diagnostics for CIPCaD-Bench: autocorrelation, stationarity (ADF), sampling, PCMCI+ lag usage and how many reference edges are even detectable by marginal association. Development diagnostics; ground truth is read only for the reference-graph comparison section."""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from run_cipcad import load_te, load_uf  # noqa: E402

try:
    from statsmodels.tsa.stattools import adfuller
except Exception:
    adfuller = None

out = {}
for loader in (load_te, load_uf):
    info = loader()
    segs = info["segments"]
    names = info["names"]
    longest = max(segs, key=len)
    ac1 = []
    for j in range(longest.shape[1]):
        x = longest[:, j]
        ac1.append(float(np.corrcoef(x[:-1], x[1:])[0, 1]))
    d = {"n_segments": len(segs), "n_rows": int(sum(len(s) for s in segs)), "longest_segment": int(len(longest)), "median_lag1_autocorr": float(np.nanmedian(ac1)),
         "share_vars_lag1_autocorr_gt_0.95": float(np.mean(np.array(ac1) > 0.95)), "segment_length_quantiles": [int(q) for q in np.quantile([len(s) for s in segs], [0.1, 0.5, 0.9])]}
    if adfuller is not None and len(longest) > 50:
        p = []
        for j in range(longest.shape[1]):
            try:
                p.append(adfuller(longest[:, j], maxlag=5, autolag=None)[1])
            except Exception:
                p.append(float("nan"))
        d["share_vars_nonstationary_adf_p_gt_0.05"] = float(np.nanmean(np.array(p) > 0.05))
    res = json.load(open(ROOT / "results" / "cipcad_results.json"))["datasets"][info["name"]]
    lags = [e["lag"] for e in res["pcmci_edges"]]
    d["v1_pcmci_edges_by_lag"] = {int(l): int(lags.count(l)) for l in sorted(set(lags))}
    gts = info["gts"]
    n = len(names)
    X = np.vstack(segs)
    c = np.abs(np.corrcoef(X.T))
    refs = {}
    for g, gt in gts.items():
        gt = gt & ~np.eye(n, dtype=bool)
        sk = np.triu(gt | gt.T, 1)
        iu = np.triu_indices(n, 1)
        refs[g] = {"directed_edges": int(gt.sum()), "skeleton_pairs": int(sk.sum()), "mutual_pairs": int((gt & gt.T).sum() // 2),
                   "median_abs_corr_of_reference_pairs": float(np.median(c[iu][sk[iu]])), "median_abs_corr_of_nonreference_pairs": float(np.median(c[iu][~sk[iu]]))}
    d["reference_graphs"] = refs
    out[info["name"]] = d
json.dump(out, open(ROOT / "results" / "v2" / "audit_cipcad.json", "w"), indent=1)
print(json.dumps(out, indent=1))
