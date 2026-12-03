"""Freezes the V2 configuration before the sealed DoTime test run: hashes the V2 engine files, the configuration registry and the dev-fitted calibration."""
import hashlib
import json
import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACK = ROOT.parent / "backend" / "causaltwin"
files = [BACK / "discovery_v2.py", BACK / "scm_v2.py", BACK / "effects_v2.py", ROOT / "v2" / "configs_v2.py", ROOT / "v2" / "calibration_v2.json", ROOT / "v2" / "run_dotime_v2.py", ROOT / "v2" / "analyze_dotime_v2.py"]
cal = json.load(open(ROOT / "v2" / "calibration_v2.json"))
out = {
    "frozen_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
    "note": "written after development on DoTime dev (540 episodes) and before any sealed test, TE, UF or CausalTime V2 result",
    "selected_config": "v2_candidate",
    "selected_on": "DoTime dev split only (episode indices 100 to 159 of each structure)",
    "discovery": {"mode": "bounded PCMCI+", "tau_max": "auto (pooled VAR BIC, cap 3)", "alpha": 0.10, "max_conds_dim": 4, "ci_test": "parcorr"},
    "scm": {"library": ["linear", "ridge", "enet", "quad"], "selection": "expanding-window blocked CV, one-standard-error rule", "graph_ensemble_max": 6, "bootstrap_refits": 8},
    "calibration_from_dev": {k: v for k, v in cal.items() if k != "abstention_grid"},
    "ablation_chain_on_test": ["v1", "v1_tauauto", "bounded_a10", "scmv2_v1disc", "v2_candidate"],
    "test_split": "DoTime indices 600 to 699 of each structure (900 episodes)",
    "sha256": {str(f.relative_to(ROOT.parent)).replace("\\", "/"): hashlib.sha256(f.read_bytes()).hexdigest() for f in files},
}
json.dump(out, open(ROOT / "v2" / "frozen_config_v2.json", "w"), indent=1)
print(json.dumps(out["sha256"], indent=1))
