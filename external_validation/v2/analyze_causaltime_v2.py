"""Aggregate CausalTime V2 job records: per dataset and config, mean over the five folds and the full-data run where it finished within the limit."""
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1] / "results" / "v2"
rows = [json.loads(l) for l in open(ROOT / "causaltime_v2.jsonl")]
rows = [r for r in rows if r["config"] != "scalable_uncapped_contemp"]
KEYS = ("AUROC", "AUPRC", "dir_precision", "dir_recall", "dir_f1", "skel_f1", "n_est_directed", "n_true_directed")
out, md = {}, ["| dataset | config | subset | jobs ok/total | wall s (mean) | peak MB | orientation | AUROC | AUPRC | dir F1 | dir P | dir R | est/true edges |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
groups = defaultdict(list)
for r in rows:
    groups[(r["dataset"], r["config"], "folds" if r["subset"].startswith("fold") else "full")].append(r)
for (ds, cfg, sub), rs in sorted(groups.items()):
    ok = [r for r in rs if r["status"] == "ok"]
    for ori in ("H[i,j]=i->j", "transposed"):
        if not ok:
            if ori == "H[i,j]=i->j":
                md.append(f"| {ds} | {cfg} | {sub} | 0/{len(rs)} | – | – | – | timeout | – | – | – | – | – |")
            continue
        m = {k: float(np.mean([r["scores"][ori][k] for r in ok])) for k in KEYS}
        out[f"{ds}|{cfg}|{sub}|{ori}"] = {**m, "jobs_ok": len(ok), "jobs": len(rs), "wall_s_mean": float(np.mean([r["wall_s"] for r in ok])), "peak_mb_max": float(max(r["peak_mb"] for r in ok))}
        md.append(f"| {ds} | {cfg} | {sub} | {len(ok)}/{len(rs)} | {np.mean([r['wall_s'] for r in ok]):.1f} | {max(r['peak_mb'] for r in ok):.0f} | {ori} | {m['AUROC']:.3f} | {m['AUPRC']:.3f} | {m['dir_f1']:.3f} | {m['dir_precision']:.3f} | {m['dir_recall']:.3f} | {m['n_est_directed']:.0f}/{m['n_true_directed']:.0f} |")
(ROOT / "causaltime_v2_summary.json").write_text(json.dumps(out, indent=1))
(ROOT / "causaltime_v2_summary.md").write_text("\n".join(md) + "\n")
print("\n".join(md))
