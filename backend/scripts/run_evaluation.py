"""Run the full evaluation protocol and write backend/seed/evaluation_seed.json (the file the API imports on first start)."""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from causaltwin.evaluation.harness import run_evaluation
from causaltwin.optimizer import OptimizerConfig
from causaltwin.service import clean


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", type=int, default=200)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--target", type=float, default=0.25)
    ap.add_argument("--replicates", type=int, default=100)
    ap.add_argument("--out", default=str(ROOT / "seed" / "evaluation_seed.json"))
    a = ap.parse_args()
    t0 = time.time()
    last = [0.0]

    def progress(stage, done, total):
        if time.time() - last[0] > 20 or done == total:
            last[0] = time.time()
            print(f"[{time.time() - t0:6.0f}s] {stage} {done}/{total}", flush=True)

    params = {"n_episodes": a.episodes, "seed": a.seed, "target_risk": a.target, "verify_replicates": a.replicates, "train_steps": 3000, "calibration_per_regime": 100}
    res = run_evaluation(n_episodes=a.episodes, seed=a.seed, opt=OptimizerConfig(target_risk=a.target), verify_replicates=a.replicates, calibration_per_regime=100, progress=progress)
    res["meta"] = {"created": time.time(), "source": "backend/scripts/run_evaluation.py", "params": params, "runtime_s": time.time() - t0}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(clean(res)))
    print("wrote", a.out, f"({Path(a.out).stat().st_size / 1e6:.1f} MB) in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
