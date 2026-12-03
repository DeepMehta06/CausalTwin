"""Post-hoc replacement of the UF run-to-run spread. The pre-registered 70% block subsampling degenerated for UF (85 of 89 segments are shorter than two 500-row blocks, so every rerun used the full data
and the spread was exactly zero). Here each rerun keeps a random 70% of the 89 segments. The original degenerate reruns stay in cipcad_results.json; this is declared as a post-hoc procedure change."""
import json
import sys
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT
from run_cipcad import evaluate_methods, load_uf

OUT = ROOT / "results" / "cipcad_uf_segment_reruns.json"
KEYS = ("dir_f1", "skel_f1", "dir_precision", "dir_recall", "skel_precision", "skel_recall", "SHD")


def one(seed):
    info = load_uf()
    rng = np.random.default_rng(1000 + seed)
    segs = info["segments"]
    keep = np.sort(rng.choice(len(segs), size=int(round(0.7 * len(segs))), replace=False))
    r, _, _ = evaluate_methods(info, [segs[i] for i in keep])
    return {g: {m: {k: v for k, v in r[g][m].items() if k in KEYS} for m in r[g]} for g in r}


if __name__ == "__main__":
    runs = Parallel(n_jobs=4, verbose=5)(delayed(one)(s) for s in range(10))
    json.dump({"procedure": "random 70% of the 89 UF segments, 10 reruns, seeds 1000..1009", "reruns": runs}, open(OUT, "w"), indent=1, default=float)
    print("saved", OUT)
