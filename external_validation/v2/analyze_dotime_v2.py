"""Scores DoTime V2 development / test runs against exact ground truth (read here only). Usage: python v2/analyze_dotime_v2.py <split> <config> [<config> ...]"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "v2"
EPS = 0.1
RNG = np.random.default_rng(0)


def boot(n, fn, reps=1000):
    if n == 0:
        return [float("nan")] * 3
    est = fn(np.arange(n))
    bs = np.array([fn(RNG.integers(0, n, n)) for _ in range(reps)])
    return [float(est), float(np.nanquantile(bs, 0.025)), float(np.nanquantile(bs, 0.975))]


def get(r, mode):
    p = r["pred"].get(mode)
    if p is None:
        return None
    if isinstance(p, dict):
        if p.get("mean") is None:
            return None
        return p["mean"], p.get("q05"), p.get("q95"), p.get("abstain")
    if mode == "int":
        return p[0], p[1], p[2], None
    return float(p), None, None, None


def counts(est, gt):
    return len(est & gt), len(est - gt), len(gt - est)


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else float("nan")
    r = tp / (tp + fn) if tp + fn else float("nan")
    f = 2 * p * r / (p + r) if p == p and r == r and p + r else (0.0 if tp + fp and tp + fn else float("nan"))
    return p, r, f


def apply_calibration(rows, cal):
    out = []
    for r in rows:
        r = json.loads(json.dumps(r))
        pi, pc = r["pred"].get("int"), r["pred"].get("cf")
        if isinstance(pi, dict) and pi.get("mean") is not None:
            med = (pi["q05"] + pi["q95"]) / 2
            pi["q05"], pi["q95"] = med + (pi["q05"] - med) * cal["interval_scale_kappa"], med + (pi["q95"] - med) * cal["interval_scale_kappa"]
            a = cal["abstention_int"]
            pi["abstain"] = not (pi["sign_agreement"] >= a["sign_agreement"] and abs(pi["effect"]) >= a["min_effect_sd"] * pi["scale"])
        if isinstance(pc, dict) and pc.get("mean") is not None:
            pc["q05"], pc["q95"] = pc["mean"] - cal["cf_halfwidth"], pc["mean"] + cal["cf_halfwidth"]
            a = cal["abstention_cf"]
            pc["abstain"] = not (pc["sign_agreement"] >= a["sign_agreement"] and abs(pc["effect"]) >= a["min_effect_sd"] * pc["scale"])
        out.append(r)
    return out


def analyze(rows, baseline=False):
    res = {"n": len(rows), "discovery": {}, "intervention": {}}
    lag, dr, sk = [], [], []
    if baseline:
        rows = [dict(r, pred={"int": [r["pred"][baseline], None, None]}) for r in rows]
    for r in ([] if baseline else rows):
        g = r["graph"]
        hid = set(g.get("hidden", []))
        gt = {(a, b, l) for a, b, l in g["edges"] if a != b and a not in hid and b not in hid}
        gp = {(a, b) for a, b, _ in gt}
        gs = {tuple(sorted(p)) for p in gp}
        tri = {tuple(t) for t in r["triples"]}
        pp = {(a, b) for a, b, _ in tri}
        und = {tuple(sorted(p)) for p in r["unoriented"]}
        es = {tuple(sorted(p)) for p in pp} | und
        lag.append(counts(tri, gt))
        dr.append(counts(pp, gp))
        sk.append(counts(es, gs))
    for name, lst in (("lag", lag), ("dir", dr), ("skel", sk)) if not baseline else ():
        a = np.array(lst)
        res["discovery"][name] = {m: boot(len(a), lambda i, k=k: prf(*a[i].sum(0))[k], 500) for k, m in enumerate(("precision", "recall", "f1"))}
    if not baseline:
        res["discovery"]["mean_runtime_s"] = float(np.mean([r["discovery_runtime_s"] for r in rows]))
        res["discovery"]["mean_predict_runtime_s"] = float(np.mean([r.get("predict_runtime_s", 0) for r in rows]))
    for mode in ("int", "cf"):
        items = [(r, get(r, mode)) for r in rows]
        items = [(r, g) for r, g in items if g is not None and np.isfinite(g[0])]
        if not items:
            continue
        yt = np.array([r["y_true"] for r, _ in items])
        yo = np.array([r["y_obs"] for r, _ in items])
        yp = np.array([g[0] for _, g in items])
        err = yp - yt
        te, pe = yt - yo, yp - yo
        big = np.flatnonzero(np.abs(te) >= EPS)
        d = {"n": len(items), "n_missing": len(rows) - len(items), "rmse": boot(len(err), lambda i: float(np.sqrt(np.mean(err[i] ** 2)))),
             "mae": boot(len(err), lambda i: float(np.mean(np.abs(err[i]))))}
        if len(big):
            hit = (np.sign(pe[big]) == np.sign(te[big])).astype(float)
            d["n_effect_scored"] = int(len(big))
            d["effect_direction_acc"] = boot(len(hit), lambda i: float(np.mean(hit[i])))
            d["effect_mae"] = boot(len(big), lambda i: float(np.mean(np.abs(pe[big] - te[big])[i])))
            ab = np.array([items[i][1][3] for i in big], dtype=object)
            if any(a is not None for a in ab):
                keep = np.array([a is False for a in ab])
                d["abstain_rate"] = float(1 - keep.mean())
                d["effect_direction_acc_selected"] = float(hit[keep].mean()) if keep.any() else float("nan")
                d["n_selected"] = int(keep.sum())
                kk = np.flatnonzero(keep)
                d["effect_direction_acc_selected_ci"] = boot(len(kk), lambda i: float(np.mean(hit[kk][i]))) if len(kk) else [float("nan")] * 3
        if items[0][1][1] is not None:
            lo = np.array([g[1] for _, g in items])
            hi = np.array([g[2] for _, g in items])
            cov = ((yt >= lo) & (yt <= hi)).astype(float)
            d["interval90_coverage"] = boot(len(cov), lambda i: float(np.mean(cov[i])))
            d["interval_median_width"] = float(np.median(hi - lo))
            d["interval_mean_width"] = float(np.mean(hi - lo))
        res["intervention"][mode] = d
    return res


def main():
    split = sys.argv[1]
    out = {}
    cal = None
    argv = [a for a in sys.argv[2:] if not a.startswith("--cal=")]
    for a in sys.argv[2:]:
        if a.startswith("--cal="):
            cal = json.load(open(a[6:]))
    for cfg in argv:
        if cfg.startswith("base_"):
            rows = [json.loads(l) for l in open(OUT / f"dotime_baselines_{split}.jsonl")]
            out[cfg] = analyze(rows, cfg[5:])
            x = out[cfg]["intervention"]["int"]
            print(f"{cfg:14s} n={out[cfg]['n']} RMSE {x['rmse'][0]:.3f} dir {x['effect_direction_acc'][0]:.3f}")
            continue
        rows = [json.loads(l) for l in open(OUT / f"dotime_{cfg}_{split}.jsonl")]
        if cal is not None and cfg == cal["config"]:
            rows = apply_calibration(rows, cal)
        out[cfg] = analyze(rows)
        o = out[cfg]
        f = lambda v: f"{v[0]:.3f}"
        di = o["discovery"]
        line = f"{cfg:14s} n={o['n']} lagF1 {f(di['lag']['f1'])} (P {f(di['lag']['precision'])} R {f(di['lag']['recall'])}) dirF1 {f(di['dir']['f1'])} skelF1 {f(di['skel']['f1'])} t_disc {di['mean_runtime_s']:.2f}s"
        for m in ("int", "cf"):
            if m in o["intervention"]:
                x = o["intervention"][m]
                line += f" | {m} RMSE {f(x['rmse'])} dir {f(x['effect_direction_acc'])}" + (f" sel {x['effect_direction_acc_selected']:.2f}@{1 - x['abstain_rate']:.2f}" if "abstain_rate" in x else "") + (f" cov {f(x['interval90_coverage'])} w {x['interval_median_width']:.2f}" if "interval90_coverage" in x else "")
        print(line)
    json.dump(out, open(OUT / f"summary_dotime_{split}{'_cal' if cal else ''}_{'_'.join(argv[:2])}_n{len(argv)}.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
