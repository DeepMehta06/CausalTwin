"""Profiles where PCMCI+ conditioning-set search becomes prohibitive on CausalTime medical (96 samples x 40 steps). One process per configuration under a hard wall-clock limit, one thread.

Records wall time, CPU time, peak working set, the number of conditional-independence tests and the histogram of conditioning-set sizes.
"""
import collections
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "v2" / "profile_pcmci.jsonl"
LIMIT_S = int(os.environ.get("PROFILE_LIMIT_S", 120))


def child(n_vars, tau, mcd, alpha, n_samples, mode="multiple", progress=None):
    sys.path.insert(0, str(ROOT / "scripts"))
    from common import make_dataset  # noqa: E402
    import numpy as np
    import psutil
    from tigramite import data_processing as pp
    from tigramite.independence_tests.independence_tests_base import CondIndTest
    from tigramite.independence_tests.parcorr import ParCorr
    from tigramite.pcmci import PCMCI

    hist = collections.Counter()
    orig = CondIndTest.run_test

    def counted(self, X, Y, Z=None, tau_max=0, cut_off="2xtau_max", alpha_or_thres=None):
        hist[len(Z) if Z else 0] += 1
        return orig(self, X, Y, Z, tau_max, cut_off, alpha_or_thres)

    CondIndTest.run_test = counted
    if progress:
        import threading

        def beat():
            while True:
                time.sleep(2)
                Path(progress).write_text(json.dumps({"n_tests": int(sum(hist.values())), "cond_size_hist": dict(sorted(hist.items())), "t": time.perf_counter() - T0}))

        T0 = time.perf_counter()
        threading.Thread(target=beat, daemon=True).start()
    data = np.load(ROOT / "data/causaltime/ver1/causaltime_gen_ver1.0/medical/gen_data.npy").astype(float)[:n_samples, :, :n_vars]
    names = [f"v{i}" for i in range(n_vars)]
    if mode == "multiple":
        frame = pp.DataFrame({i: data[i] for i in range(n_samples)}, analysis_mode="multiple", var_names=names)
        test = ParCorr(significance="analytic")
    else:
        steps = data.shape[1]
        stacked = data.reshape(-1, n_vars)
        mask = np.zeros(stacked.shape, bool)
        for s0 in range(0, len(stacked), steps):
            mask[s0 : s0 + tau] = True
        frame = pp.DataFrame(stacked, mask=mask, var_names=names)
        test = ParCorr(significance="analytic", mask_type="xyz")
    pcmci = PCMCI(dataframe=frame, cond_ind_test=test, verbosity=0)
    la = {j: {(i, -t): "-?>" for i in range(n_vars) for t in range(1, tau + 1)} for j in range(n_vars)}
    for j in range(n_vars):
        for i in range(j):
            la[j][(i, 0)] = "o?o"
            la[i][(j, 0)] = "o?o"
    t0, c0 = time.perf_counter(), time.process_time()
    kw = {} if mcd is None else {"max_conds_dim": mcd, "max_conds_py": mcd, "max_conds_px": mcd, "max_conds_px_lagged": mcd}
    res = pcmci.run_pcmciplus(tau_min=0, tau_max=tau, pc_alpha=alpha, link_assumptions=la, **kw)
    g = res["graph"]
    n_edges = int(sum(1 for i in range(n_vars) for j in range(n_vars) for t in range(g.shape[2]) if g[i, j, t] != "" and (t > 0 or i < j)))
    print(json.dumps({"status": "ok", "wall_s": time.perf_counter() - t0, "cpu_s": time.process_time() - c0, "peak_mb": psutil.Process().memory_info().peak_wset / 2**20,
                      "n_tests": int(sum(hist.values())), "cond_size_hist": dict(sorted(hist.items())), "n_edges": n_edges}))


def run(n_vars, tau, mcd, alpha=0.01, n_samples=96, mode="multiple"):
    cfg = {"data_mode": mode, "dataset": "medical", "n_samples": n_samples, "n_vars": n_vars, "tau_max": tau, "max_conds_dim": mcd, "alpha": alpha, "limit_s": LIMIT_S}
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    t0 = time.time()
    try:
        p = subprocess.run([sys.executable, __file__, "child", str(n_vars), str(tau), str(mcd), str(alpha), str(n_samples), mode, str(OUT.with_name("progress.json"))], capture_output=True, text=True, timeout=LIMIT_S, env=env)
        line = [l for l in p.stdout.splitlines() if l.startswith("{")]
        rec = json.loads(line[-1]) if line else {"status": "error", "stderr": p.stderr[-300:]}
    except subprocess.TimeoutExpired:
        rec = {"status": "timeout", "wall_s": time.time() - t0}
        pr = OUT.with_name("progress.json")
        if pr.exists():
            rec["progress_at_timeout"] = json.loads(pr.read_text())
    rec.update(cfg)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "a") as f:
        f.write(json.dumps(rec) + "\n")
    print({k: v for k, v in rec.items() if k != "cond_size_hist"}, flush=True)
    return rec


if __name__ == "__main__":
    if sys.argv[1] == "child":
        child(int(sys.argv[2]), int(sys.argv[3]), None if sys.argv[4] == "None" else int(sys.argv[4]), float(sys.argv[5]), int(sys.argv[6]), sys.argv[7], sys.argv[8])
    elif sys.argv[1] == "stage2":
        run(10, 3, 3, mode="masked")
        run(20, 3, 3, mode="masked")
        run(20, 3, 3, mode="multiple")
        run(20, 1, 3, mode="multiple")
    else:
        for n in (6, 10, 14, 20):
            if run(n, 1, None)["status"] != "ok":
                break
        for mcd in (2, 3):
            for n in (10, 20, 40):
                run(n, 3, mcd)
