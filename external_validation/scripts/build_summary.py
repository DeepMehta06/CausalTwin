"""Builds the markdown result tables (results/summary_tables.md) and the compact seed JSON served by the app (backend/seed/external_validation.json) from the raw result files."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT

R = ROOT / "results"
SEED = ROOT / "results" / "summary_seed.json"


def f(x, d=3):
    return "n/a" if x is None or (isinstance(x, float) and x != x) else f"{x:.{d}f}"


def ci(v, d=3):
    return f"{f(v[0], d)} [{f(v[1], d)}, {f(v[2], d)}]"


def cipcad_tables():
    r = json.load(open(R / "cipcad_results.json"))["datasets"]
    uf_re = json.load(open(R / "cipcad_uf_segment_reruns.json"))["reruns"] if (R / "cipcad_uf_segment_reruns.json").exists() else None
    out, rows = [], {}
    meths = ["CausalTwin (PCMCI+)", "Correlation (Bonferroni)", "Correlation (density-matched)", "Lagged-regression Granger (Bonferroni)", "Lagged-regression Granger (density-matched)", "Random graph, same skeleton size (expected value)"]
    for ds, gts in (("TE", ["TE"]), ("UF", ["UF", "UFIMD"])):
        for g in gts:
            out.append(f"\n**{ds}, ground truth `{g}`** (full data)\n\n| Method | TP | R | FP | FN | Dir. P | Dir. R | Dir. F1 | Skel. P | Skel. R | Skel. F1 | SHD |\n|---|---|---|---|---|---|---|---|---|---|---|---|")
            for m in meths:
                x = r[ds]["main"][g][m]
                out.append(f"| {m} | {x.get('TP', '')} | {x.get('R', '')} | {x.get('FP', '')} | {x.get('FN', '')} | {f(x.get('dir_precision'), 2)} | {f(x.get('dir_recall'), 2)} | {f(x.get('dir_f1'), 2)} | {f(x.get('skel_precision'), 2)} | {f(x.get('skel_recall'), 2)} | {f(x.get('skel_f1'), 2)} | {x.get('SHD', '')} |")
            ct = r[ds]["main"][g]["CausalTwin (PCMCI+)"]
            rr = r[ds]["reruns"]
            if ds == "UF":
                rr = uf_re
            if rr:
                d = [x[g]["CausalTwin (PCMCI+)"]["dir_f1"] for x in rr]
                s = [x[g]["CausalTwin (PCMCI+)"]["skel_f1"] for x in rr]
                lab = "10 reruns on random 70% subsets of segments (post-hoc procedure)" if ds == "UF" else "10 reruns on random 70% block subsamples"
                out.append(f"\nCausalTwin spread, {lab}: directed F1 mean {np.mean(d):.3f} (min {np.min(d):.3f}, max {np.max(d):.3f}); skeleton F1 mean {np.mean(s):.3f} (min {np.min(s):.3f}, max {np.max(s):.3f}).")
            out.append("\nSensitivity (CausalTwin directed F1; not used to choose the headline): " + "; ".join(f"{k}: {v[g]['dir_f1']:.3f}" for k, v in r[ds]["sensitivity"].items()))
            rows[(ds, g)] = {"ct": ct, "gr": r[ds]["main"][g]["Lagged-regression Granger (Bonferroni)"], "co": r[ds]["main"][g]["Correlation (Bonferroni)"], "rand": r[ds]["main"][g][meths[-1]]}
    return "\n".join(out), rows


def dotime_tables():
    s = json.load(open(R / "dotime_summary.json"))
    A = s["discovery"]["ALL"]
    out = ["\n**Discovery, pooled over 900 episodes** (95% bootstrap interval over episodes)\n\n| Method | Level | Precision | Recall | F1 |\n|---|---|---|---|---|"]
    for m, lv in (("CausalTwin PCMCI+", "lag"), ("Lagged-regression Granger", "lag"), ("CausalTwin PCMCI+", "dir"), ("Lagged-regression Granger", "dir"), ("CausalTwin PCMCI+", "skel"), ("Lagged-regression Granger", "skel"), ("Correlation (skeleton only)", "skel")):
        x = A[m][lv]
        name = {"lag": "lag-resolved edge", "dir": "directed pair (lags collapsed)", "skel": "skeleton"}[lv]
        out.append(f"| {m} | {name} | {ci(x['precision'], 2)} | {ci(x['recall'], 2)} | {ci(x['f1'], 2)} |")
    out.append(f"\nAmong correctly found directed pairs, the exact lag set matched in {A['CausalTwin PCMCI+']['lag_set_exact_match_rate_among_correct_directed_pairs'] * 100:.0f}% (PCMCI+) and {A['Lagged-regression Granger']['lag_set_exact_match_rate_among_correct_directed_pairs'] * 100:.0f}% (Granger) of cases. Mean PCMCI+ runtime per episode: {A['CausalTwin PCMCI+']['mean_runtime_s']:.1f} s.")
    I = s["intervention"]["ALL"]
    out.append("\n**Intervention, pooled over 900 episodes** (RMSE of the predicted post-intervention level; effect direction on the 313 episodes with |true effect| >= 0.1)\n\n| Method | RMSE | Effect MAE | Effect-direction acc. | Nonzero effect predicted | Acc. when nonzero | 90% interval coverage |\n|---|---|---|---|---|---|---|")
    for m in ["CausalTwin frozen, interventional", "CausalTwin frozen, counterfactual", "CausalTwin lag-0 SCM, interventional", "CausalTwin lag-0 SCM, counterfactual", "Zero", "Mean", "AR1", "VAR-OLS", "NaiveOLS", "Oracle"]:
        x = I[m]
        out.append(f"| {m} | {ci(x['rmse'])} | {ci(x['effect_mae']) if 'effect_mae' in x else 'n/a'} | {ci(x['effect_direction_acc'], 2) if 'effect_direction_acc' in x else 'n/a'} | {f(x.get('nonzero_effect_predicted_rate'), 2)} | {f(x.get('effect_direction_acc_when_nonzero_predicted'), 2)} | {ci(x['interval90_coverage'], 2) if 'interval90_coverage' in x else '-'} |")
    out.append("\n**Per structure, RMSE** (frozen interventional / lag-0 interventional / lag-0 counterfactual / Mean / NaiveOLS)\n\n| Structure | n | Frozen int. | Lag-0 int. | Lag-0 CF | Mean | NaiveOLS |\n|---|---|---|---|---|---|---|")
    for g in sorted(s["per_structure"]):
        x = s["intervention"][g]
        out.append(f"| {g} | {s['per_structure'][g]} | " + " | ".join(f(x[m]["rmse"][0]) for m in ["CausalTwin frozen, interventional", "CausalTwin lag-0 SCM, interventional", "CausalTwin lag-0 SCM, counterfactual", "Mean", "NaiveOLS"]) + " |")
    return "\n".join(out), s


def causaltime_tables():
    p = R / "causaltime_results.json"
    if not p.exists():
        return "\n(CausalTime results not available.)", None
    d = json.load(open(p))
    out = []
    summary = {}
    for orient in ["H[i,j]=i->j", "transposed"]:
        out.append(f"\n**Graph read as `{orient}`: AUROC / AUPRC on all 480 samples** (PCMCI+ cell shows `timeout` where the run did not finish within {d['budget_s_per_pcmci_job']} s)\n\n| Dataset | Config | PCMCI+ | Granger | Lagged corr. | Random (AUROC / AUPRC) |\n|---|---|---|---|---|---|")
        for name, dd in d["datasets"].items():
            for cfg, c in dd["configs"].items():
                e = c["full"][orient]
                cell = lambda m: ("not finished" if e[m].get("status") != "ok" else f"{e[m]['AUROC']:.3f} / {e[m]['AUPRC']:.3f}")
                out.append(f"| {name} | {cfg} | {cell('PCMCI+')} | {cell('Granger')} | {cell('Lagged correlation')} | {e['Random (expected)']['AUROC']:.2f} / {e['Random (expected)']['AUPRC']:.3f} |")
                summary[(name, cfg, orient)] = e
    out.append("\n**Fold spread** (AUROC mean, min to max over the 5 folds of 96 samples that finished; graph read as `H[i,j]=i->j`)\n\n| Dataset | Config | PCMCI+ | Granger | Lagged corr. |\n|---|---|---|---|---|")
    for name, dd in d["datasets"].items():
        for cfg, c in dd["configs"].items():
            cells = []
            for m in ["PCMCI+", "Granger", "Lagged correlation"]:
                v = [c[f"fold{k}"]["H[i,j]=i->j"][m] for k in range(5)]
                ok = [x["AUROC"] for x in v if x.get("status") == "ok"]
                cells.append(f"{np.mean(ok):.3f} ({np.min(ok):.3f} to {np.max(ok):.3f}), {len(ok)}/5 finished" if ok else "0/5 finished")
            out.append(f"| {name} | {cfg} | " + " | ".join(cells) + " |")
    return "\n".join(out), d


def main():
    ct, crow = cipcad_tables()
    dt, ds = dotime_tables()
    cz, cd = causaltime_tables()
    text = "<!-- generated by scripts/build_summary.py -->\n\n### CIPCaD-Bench\n" + ct + "\n\n### CausalTime\n" + cz + "\n\n### DoTime\n" + dt + "\n"
    (R / "summary_tables.md").write_text(text, encoding="utf-8")
    print("saved", R / "summary_tables.md")
    A = ds["discovery"]["ALL"]
    I = ds["intervention"]["ALL"]
    bench = [
        {"name": "Tennessee Eastman", "source": "CIPCaD-Bench", "nature": "process simulator, expert graph", "task": "discovery", "metric": "skeleton F1", "causaltwin": crow[("TE", "TE")]["ct"]["skel_f1"],
         "baselines": [{"name": "Correlation", "value": crow[("TE", "TE")]["co"]["skel_f1"]}, {"name": "Granger", "value": crow[("TE", "TE")]["gr"]["skel_f1"]}], "note": f"Directed F1 {crow[('TE', 'TE')]['ct']['dir_f1']:.2f}: direction is mostly wrong or missing."},
        {"name": "Ultra-Processed Food", "source": "CIPCaD-Bench", "nature": "real plant, expert graph", "task": "discovery", "metric": "directed F1 (UFIMD graph)", "causaltwin": crow[("UF", "UFIMD")]["ct"]["dir_f1"],
         "baselines": [{"name": "Granger", "value": crow[("UF", "UFIMD")]["gr"]["dir_f1"]}], "note": "Precise but sparse; Granger recovers more of the expert graph."},
        {"name": "DoTime Identifiability", "source": "dot-Identifiability-v1 1.2.0", "nature": "synthetic temporal SCMs", "task": "discovery", "metric": "lag-resolved edge F1", "causaltwin": A["CausalTwin PCMCI+"]["lag"]["f1"][0],
         "baselines": [{"name": "Granger", "value": A["Lagged-regression Granger"]["lag"]["f1"][0]}], "note": f"Precision {A['CausalTwin PCMCI+']['lag']['precision'][0]:.2f}, recall {A['CausalTwin PCMCI+']['lag']['recall'][0]:.2f}; same-step edges are missed."},
        {"name": "DoTime Identifiability", "source": "dot-Identifiability-v1 1.2.0", "nature": "synthetic temporal SCMs", "task": "intervention (900 episodes)", "metric": "RMSE of post-intervention level, lower is better", "causaltwin": I["CausalTwin lag-0 SCM, interventional"]["rmse"][0],
         "baselines": [{"name": "Mean", "value": I["Mean"]["rmse"][0]}, {"name": "NaiveOLS", "value": I["NaiveOLS"]["rmse"][0]}], "note": f"Effect-direction accuracy {I['CausalTwin lag-0 SCM, interventional']['effect_direction_acc'][0]:.2f}; NaiveOLS reaches {I['NaiveOLS']['effect_direction_acc'][0]:.2f}. 90% intervals cover {I['CausalTwin lag-0 SCM, interventional']['interval90_coverage'][0]:.2f}."},
    ]
    if cd:
        for name, dd in cd["datasets"].items():
            e = dd["configs"]["frozen"]["full"]["H[i,j]=i->j"]
            ok = e["PCMCI+"].get("status") == "ok"
            bench.append({"name": f"CausalTime {name}", "source": "CausalTime", "nature": "semi-synthetic from real data", "task": "discovery", "metric": "AUROC (frozen config)", "causaltwin": e["PCMCI+"]["AUROC"] if ok else None,
                          "baselines": [{"name": "Granger", "value": e["Granger"]["AUROC"]}, {"name": "Lagged corr.", "value": e["Lagged correlation"]["AUROC"]}], "note": "" if ok else "PCMCI+ did not finish within the compute budget."})
    seed = {"title": "Independent external validation", "frozen_config": "external_validation/frozen_config.json", "document": "docs/external-validation.md", "benchmarks": bench,
            "caveats": ["Discovery results on these benchmarks are not evidence of real-world intervention effectiveness.", "The min-intervention optimizer was not evaluated externally: no benchmark defines actuatable variables, bounds, costs and a failure target.", "Ground truth was used for scoring only; all hyperparameters were frozen before any external result was seen."]}
    SEED.write_text(json.dumps(seed, indent=1, default=float), encoding="utf-8")
    print("saved", SEED)


if __name__ == "__main__":
    main()
