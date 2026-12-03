"""Comparison charts for the external validation (reads results/*.json, writes figures/*.png)."""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT

R, F = ROOT / "results", ROOT / "figures"
F.mkdir(exist_ok=True)
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.25, "figure.dpi": 150, "savefig.dpi": 220})
GREEN, BLUE, AMBER, GREY, RED = "#3f8f66", "#4f7fb0", "#d79a2b", "#8a948f", "#c9503f"


def fig_cipcad():
    d = json.load(open(R / "cipcad_results.json"))["datasets"]
    panels = [("TE", "TE", "Tennessee Eastman (simulator, expert graph)"), ("UF", "UF", "Ultra-Processed Food, UF graph (real plant)"), ("UF", "UFIMD", "Ultra-Processed Food, UFIMD graph (real plant)")]
    methods = ["CausalTwin (PCMCI+)", "Correlation (Bonferroni)", "Correlation (density-matched)", "Lagged-regression Granger (Bonferroni)", "Lagged-regression Granger (density-matched)"]
    short = ["CausalTwin\nPCMCI+", "Corr.\nBonf.", "Corr.\ndens.-m.", "Granger\nBonf.", "Granger\ndens.-m."]
    cols = [GREEN, GREY, GREY, BLUE, BLUE]
    fig, axs = plt.subplots(2, 3, figsize=(12, 6.2), sharey="row")
    for c, (ds, gt, title) in enumerate(panels):
        for r, (key, lab) in enumerate((("skel_f1", "Skeleton F1 (direction ignored)"), ("dir_f1", "Directed F1 (correct direction)"))):
            ax = axs[r, c]
            vals = [d[ds]["main"][gt][m].get(key, float("nan")) for m in methods]
            vals = [0 if v != v else v for v in vals]
            ax.bar(range(len(methods)), vals, color=cols)
            rr = d[ds]["reruns"] if ds != "UF" else json.load(open(R / "cipcad_uf_segment_reruns.json"))["reruns"]
            runs = [x[gt]["CausalTwin (PCMCI+)"][key] for x in rr]
            ax.errorbar([0], [np.mean(runs)], yerr=[[np.mean(runs) - np.min(runs)], [np.max(runs) - np.mean(runs)]], fmt="none", ecolor="k", capsize=3, lw=1)
            for i, v in enumerate(vals):
                ax.text(i, v + 0.01, f"{v:.2f}", ha="center", fontsize=7.5)
            ax.set_xticks(range(len(methods)))
            ax.set_xticklabels(short, fontsize=7.5)
            ax.set_ylim(0, 1)
            if c == 0:
                ax.set_ylabel(lab)
            if r == 0:
                ax.set_title(title, fontsize=9)
    fig.suptitle("CIPCaD-Bench: discovery vs baselines (bar = full data; whisker = min-max of 10 reruns on 70% subsamples (UF: of segments))", fontsize=10)
    fig.tight_layout()
    fig.savefig(F / "fig1_cipcad_discovery.png")


def fig_causaltime():
    d = json.load(open(R / "causaltime_results.json"))
    names = list(d["datasets"])
    methods = ["Granger", "Lagged correlation"]
    cols = [BLUE, GREY]
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.9), sharey=True)
    for ax, orient in zip(axs, ["H[i,j]=i->j", "transposed"]):
        w = 0.3
        for k, m in enumerate(methods):
            vals = [d["datasets"][n]["configs"]["frozen"]["full"][orient][m]["AUROC"] for n in names]
            ax.bar(np.arange(len(names)) + (k - 0.5) * w, vals, w, color=cols[k], label=m)
            for i, v in enumerate(vals):
                ax.text(i + (k - 0.5) * w, v + 0.01, f"{v:.2f}", ha="center", fontsize=8)
        for i in range(len(names)):
            ax.text(i, 0.32, "PCMCI+: no result\n(timeout, 50 min)", ha="center", fontsize=7, color=RED)
        ax.axhline(0.5, color=RED, lw=1, ls="--")
        ax.set_xticks(range(len(names)))
        ax.set_xticklabels(names)
        ax.set_ylim(0.3, 1.05)
        ax.set_title(f"graph read as {orient}", fontsize=9)
    axs[0].set_ylabel("AUROC, 480 samples (edge score vs ground truth)")
    axs[0].legend(fontsize=8, loc="lower left", bbox_to_anchor=(0.0, 0.1))
    fig.suptitle("CausalTime (semi-synthetic): frozen PCMCI+ did not finish on any dataset; baselines shown; dashed = chance", fontsize=10)
    fig.tight_layout()
    fig.savefig(F / "fig2_causaltime_auroc.png")


def fig_dotime():
    s = json.load(open(R / "dotime_summary.json"))
    structs = sorted(s["per_structure"])
    # discovery
    fig, axs = plt.subplots(1, 3, figsize=(13, 3.8))
    meths = ["CausalTwin PCMCI+", "Lagged-regression Granger"]
    cols = [GREEN, BLUE]
    for ax, (key, lab) in zip(axs[:2], (("lag", "Lag-resolved edge F1"), ("dir", "Directed-pair F1 (lags collapsed)"))):
        x = np.arange(len(structs) + 1)
        for k, m in enumerate(meths):
            v = [s["discovery"][g][m][key]["f1"] for g in ["ALL"] + structs]
            lo = [s["discovery"][g][m][key]["f1"][0] - s["discovery"][g][m][key]["f1"][1] for g in ["ALL"] + structs]
            hi = [s["discovery"][g][m][key]["f1"][2] - s["discovery"][g][m][key]["f1"][0] for g in ["ALL"] + structs]
            ax.bar(x + (k - 0.5) * 0.38, [a[0] for a in v], 0.38, yerr=[lo, hi], color=cols[k], label=m, error_kw={"lw": 0.8, "capsize": 2})
        ax.set_xticks(x)
        ax.set_xticklabels(["ALL"] + [t.replace("_", "\n") for t in structs], fontsize=6.5)
        ax.set_ylim(0, 1)
        ax.set_title(lab, fontsize=9)
    axs[0].legend(fontsize=7)
    ax = axs[2]
    x = np.arange(3)
    for k, m in enumerate(["CausalTwin PCMCI+", "Lagged-regression Granger", "Correlation (skeleton only)"]):
        r = s["discovery"]["ALL"][m]["skel"]
        ax.bar(k, r["f1"][0], color=[GREEN, BLUE, GREY][k], yerr=[[r["f1"][0] - r["f1"][1]], [r["f1"][2] - r["f1"][0]]], capsize=3)
        ax.text(k, r["f1"][0] + 0.02, f"P {r['precision'][0]:.2f}\nR {r['recall'][0]:.2f}", ha="center", fontsize=7)
    ax.set_xticks(x)
    ax.set_xticklabels(["PCMCI+", "Granger", "Correlation"], fontsize=8)
    ax.set_ylim(0, 1)
    ax.set_title("Skeleton F1, all 900 episodes", fontsize=9)
    fig.suptitle("DoTime: lag-resolved discovery over observed variables (bars: pooled; whiskers: 95% bootstrap over episodes)", fontsize=10)
    fig.tight_layout()
    fig.savefig(F / "fig3_dotime_discovery.png")
    # intervention
    fig, axs = plt.subplots(1, 2, figsize=(13, 4))
    ms = [("CausalTwin frozen, interventional", GREEN), ("CausalTwin lag-0 SCM, interventional", "#7fbf9a"), ("CausalTwin lag-0 SCM, counterfactual", AMBER), ("Mean", GREY), ("NaiveOLS", BLUE)]
    x = np.arange(len(structs) + 1)
    for k, (m, c) in enumerate(ms):
        v = [s["intervention"][g][m]["rmse"] for g in ["ALL"] + structs]
        axs[0].bar(x + (k - 2) * 0.16, [a[0] for a in v], 0.16, color=c, label=m, yerr=[[a[0] - a[1] for a in v], [a[2] - a[0] for a in v]], error_kw={"lw": 0.6, "capsize": 1.5})
    axs[0].set_xticks(x)
    axs[0].set_xticklabels(["ALL"] + [t.replace("_", "\n") for t in structs], fontsize=6.5)
    axs[0].set_ylabel("RMSE of predicted post-intervention level")
    axs[0].legend(fontsize=6.5)
    axs[0].set_title("Level error (lower is better; Oracle = 0)", fontsize=9)
    ct = ["CausalTwin lag-0 SCM, counterfactual"]
    labels = ["All\nscored", "when a nonzero\neffect is predicted"]
    allv = s["intervention"]["ALL"]
    rows = [("CausalTwin frozen, counterfactual", GREEN), ("CausalTwin lag-0 SCM, counterfactual", AMBER), ("CausalTwin lag-0 SCM, interventional", "#7fbf9a"), ("NaiveOLS", BLUE), ("Mean", GREY)]
    for k, (m, c) in enumerate(rows):
        d = allv[m]
        axs[1].bar(k - 0.2, d["effect_direction_acc"][0], 0.38, color=c, yerr=[[d["effect_direction_acc"][0] - d["effect_direction_acc"][1]], [d["effect_direction_acc"][2] - d["effect_direction_acc"][0]]], capsize=2)
        axs[1].bar(k + 0.2, d["effect_direction_acc_when_nonzero_predicted"], 0.38, color=c, alpha=0.45, hatch="//")
        axs[1].text(k + 0.2, d["effect_direction_acc_when_nonzero_predicted"] + 0.02, f"n={d['n_nonzero_predicted']}", ha="center", fontsize=6.5)
    axs[1].axhline(0.5, color=RED, ls="--", lw=1)
    axs[1].set_xticks(range(len(rows)))
    axs[1].set_xticklabels(["CausalTwin\nfrozen CF", "CausalTwin\nlag-0 CF", "CausalTwin\nlag-0 interv.", "NaiveOLS", "Mean"], fontsize=7.5)
    axs[1].set_ylim(0, 1.1)
    axs[1].set_title("Effect-direction accuracy, 313 scored episodes (hatched = only where a nonzero effect was predicted)", fontsize=8.5)
    fig.suptitle("DoTime dot-Identifiability-v1.2.0: intervention validation (900 episodes)", fontsize=10)
    fig.tight_layout()
    fig.savefig(F / "fig4_dotime_intervention.png")


if __name__ == "__main__":
    which = sys.argv[1:] or ["cipcad", "causaltime", "dotime"]
    for w in which:
        {"cipcad": fig_cipcad, "causaltime": fig_causaltime, "dotime": fig_dotime}[w]()
    print("figures written", F)
