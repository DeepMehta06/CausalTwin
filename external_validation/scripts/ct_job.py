"""One CausalTime PCMCI+ evaluation in its own process (so the runner can enforce a wall-clock budget). Sees observational data only; writes score matrices."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, edges_from_graph, make_dataset, pcmci_pvalues, to_matrices

import numpy as np

D = ROOT / "data" / "causaltime" / "ver1" / "causaltime_gen_ver1.0"


def main(name, tau, channels, lo, hi, out):
    data = np.load(D / name / "gen_data.npy").astype(float)
    n_targets = int(sys.argv[7])
    if channels == "targets":
        data = data[:, :, :n_targets]
    nv = data.shape[2]
    ds = make_dataset("ct", [f"v{i}" for i in range(nv)], [data[i] for i in range(lo, hi)])
    t0 = time.perf_counter()
    graph, pm, _ = pcmci_pvalues(ds, tau, 0.01)
    rt = time.perf_counter() - t0
    triples, und = edges_from_graph(graph, nv)
    d, u = to_matrices(triples, und, nv)
    score = -np.log10(np.clip(pm[:, :, 1:].min(axis=2), 1e-300, 1))
    np.savez(out, score=score, d=d, u=u)
    Path(out).with_suffix(".json").write_text(json.dumps({"status": "ok", "runtime_s": rt}))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), sys.argv[6])
