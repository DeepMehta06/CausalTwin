import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for l in open(ROOT / "results" / "v2" / "cipcad_v2.jsonl"):
    r = json.loads(l)
    if r["status"] != "ok":
        print(r["dataset"], r["config"], r["status"], r.get("wall_s"))
        continue
    s = f"{r['dataset']:3s} {r['config']:18s} t={r['wall_s']:6.1f}s mem={r['peak_mb']:5.0f}MB tau={r['tau_max']} est_dir={r['n_est_directed']:3d} unor={r['n_unoriented']:2d} "
    for g, x in r["metrics"].items():
        s += f"| {g}: P{x['dir_precision']:.2f} R{x['dir_recall']:.2f} F1 {x['dir_f1']:.3f} skelF1 {x['skel_f1']:.3f} SHD {x['SHD']} (complete-graph skelF1 {x['complete_graph_skel_f1']:.2f}) "
    print(s)
