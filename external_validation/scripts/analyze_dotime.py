"""Scores the DoTime episodes: lag-resolved discovery and interventional / counterfactual prediction. Reads ground truth here, after all methods have run."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT

IN = ROOT / "results" / "dotime_episodes.jsonl"
OUT = ROOT / "results" / "dotime_summary.json"
EPS_DIR = 0.1
RNG = np.random.default_rng(0)
CT = [("CausalTwin frozen, interventional", "frozen", "int"), ("CausalTwin frozen, counterfactual", "frozen", "cf"),
      ("CausalTwin lag-0 SCM, interventional", "lag0", "int"), ("CausalTwin lag-0 SCM, counterfactual", "lag0", "cf")]
BASE = ["Zero", "Mean", "AR1", "VAR-OLS", "NaiveOLS", "Oracle"]


def boot(vals, fn, n=2000):
    v = np.asarray(vals, dtype=object)
    k = len(v)
    if k == 0:
        return [float("nan")] * 3
    est = fn(np.arange(k))
    idx = RNG.integers(0, k, size=(n, k))
    bs = np.array([fn(i) for i in idx])
    return [float(est), float(np.nanquantile(bs, 0.025)), float(np.nanquantile(bs, 0.975))]


def pred_of(r, m):
    if m[0] == "base":
        return r["baseline_pred"].get(m[1])
    variant, mode = m[1], m[2]
    p = r["pred"][variant][mode]
    if p is None:
        return None
    return p[0] if mode == "int" else p


def main():
    rows = [json.loads(l) for l in open(IN)]
    structs = sorted({r["structure"] for r in rows})
    groups = {"ALL": rows, **{s: [r for r in rows if r["structure"] == s] for s in structs}}
    summary = {"n_episodes": len(rows), "per_structure": {s: len(groups[s]) for s in structs}, "intervention": {}, "discovery": {}}
    methods = [(n, ("ct", v, m)) for n, v, m in CT] + [(b, ("base", b)) for b in BASE]
    for gname, g in groups.items():
        summary["intervention"][gname] = {}
        for mname, m in methods:
            valid = [(r, pred_of(r, m)) for r in g]
            n_missing = sum(1 for _, p in valid if p is None or not np.isfinite(p))
            valid = [(r, p) for r, p in valid if p is not None and np.isfinite(p)]
            if not valid:
                continue
            yt = np.array([r["y_true"] for r, _ in valid])
            yo = np.array([r["y_obs"] for r, _ in valid])
            yp = np.array([p for _, p in valid])
            err = yp - yt
            te = yt - yo
            pe = yp - yo
            big = np.abs(te) >= EPS_DIR
            d = {"n": len(valid), "n_missing": n_missing,
                 "rmse": boot(err, lambda i: float(np.sqrt(np.mean(err[i] ** 2)))),
                 "mae": boot(err, lambda i: float(np.mean(np.abs(err[i])))),
                 "n_effect_scored": int(big.sum())}
            if big.sum() > 0:
                eb = np.flatnonzero(big)
                hit = (np.sign(pe[eb]) == np.sign(te[eb])).astype(float)
                d["effect_direction_acc"] = boot(hit, lambda i: float(np.mean(hit[i])))
                d["effect_mae"] = boot(np.abs(pe[eb] - te[eb]), lambda i: float(np.mean(np.abs(pe[eb] - te[eb])[i])))
                nz = np.abs(pe[eb]) > 1e-9
                d["nonzero_effect_predicted_rate"] = float(nz.mean())
                d["effect_direction_acc_when_nonzero_predicted"] = float(hit[nz].mean()) if nz.any() else float("nan")
                d["n_nonzero_predicted"] = int(nz.sum())
            if m[0] == "ct" and m[2] == "int":
                cov = []
                for r, _ in valid:
                    q = r["pred"][m[1]]["int"]
                    cov.append(float(q[1] <= r["y_true"] <= q[2]))
                d["interval90_coverage"] = boot(cov, lambda i: float(np.mean(np.asarray(cov)[i])))
            summary["intervention"][gname][mname] = d
    # discovery
    def gt_triples(r):
        g = r["graph"]
        hid = set(g.get("hidden", []))
        return {(a, b, l) for a, b, l in g["edges"] if a != b and a not in hid and b not in hid}

    def counts(est, gt):
        tp = len(est & gt)
        return tp, len(est - gt), len(gt - est)

    def f1(tp, fp, fn):
        p = tp / (tp + fp) if tp + fp else float("nan")
        r = tp / (tp + fn) if tp + fn else float("nan")
        return p, r, (2 * p * r / (p + r) if p == p and r == r and p + r else (0.0 if tp + fp and tp + fn else float("nan")))

    for gname, g in groups.items():
        summary["discovery"][gname] = {}
        per = {"CausalTwin PCMCI+": [], "Lagged-regression Granger": [], "Correlation (skeleton only)": []}
        for r in g:
            gt = gt_triples(r)
            gt_pairs = {(a, b) for a, b, _ in gt}
            gt_skel = {tuple(sorted(p)) for p in gt_pairs}
            pc = {tuple(t) for t in r["triples"]}
            gr = {tuple(t) for t in r["granger"]}
            und = {tuple(sorted(p)) for p in r["unoriented"]}
            cs = {tuple(p) for p in r["corr"]}
            pc_pairs = {(a, b) for a, b, _ in pc}
            gr_pairs = {(a, b) for a, b, _ in gr}
            for name, tri, pairs, skel in (("CausalTwin PCMCI+", pc, pc_pairs, {tuple(sorted(p)) for p in pc_pairs} | und),
                                           ("Lagged-regression Granger", gr, gr_pairs, {tuple(sorted(p)) for p in gr_pairs}),
                                           ("Correlation (skeleton only)", set(), set(), cs)):
                per[name].append({
                    "lag": counts(tri, gt) if tri or name != "Correlation (skeleton only)" else (0, 0, len(gt)),
                    "dir": counts(pairs, gt_pairs), "skel": counts(skel, gt_skel),
                    "lag_exact_match": sum(1 for p in (pairs & gt_pairs) if {l for a, b, l in tri if (a, b) == p} == {l for a, b, l in gt if (a, b) == p}),
                    "dir_tp": len(pairs & gt_pairs), "runtime": r["discovery_runtime_s"]})
        for name, lst in per.items():
            def agg(key, idx):
                a = np.array([lst[i][key] for i in idx]).sum(0)
                return f1(*a)
            res = {}
            for key in ("lag", "dir", "skel"):
                if name == "Correlation (skeleton only)" and key != "skel":
                    continue
                res[key] = {m: boot(range(len(lst)), lambda i, key=key, k=m: agg(key, i)[k]) for m in (0, 1, 2)}
                res[key] = {"precision": res[key][0], "recall": res[key][1], "f1": res[key][2]}
            tp_all = sum(x["dir_tp"] for x in lst)
            res["lag_set_exact_match_rate_among_correct_directed_pairs"] = (sum(x["lag_exact_match"] for x in lst) / tp_all) if tp_all else float("nan")
            res["mean_runtime_s"] = float(np.mean([x["runtime"] for x in lst])) if name.startswith("CausalTwin") else None
            summary["discovery"][gname][name] = res
    json.dump(summary, open(OUT, "w"), indent=1, default=float)
    print("saved", OUT)


if __name__ == "__main__":
    main()
