import ast
from pathlib import Path

PKG = Path(__file__).resolve().parents[1] / "causaltwin"
PRODUCTION = ["discovery.py", "scm.py", "risk.py", "optimizer.py", "confidence.py", "baselines.py", "data.py", "twin.py"]
FORBIDDEN_PREFIXES = ("causaltwin.simulator", "causaltwin.evaluation", "causaltwin.verification", "causaltwin.service")
FORBIDDEN_NAMES = {"_truth", "true_edge_set", "TRUE_LINKS", "DECOY", "REGIME_PARAMS", "Simulator"}


def imported(path: Path):
    tree = ast.parse(path.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                yield a.name
        elif isinstance(node, ast.ImportFrom):
            yield node.module or ""
            for a in node.names:
                yield f"{node.module}.{a.name}"


def test_production_modules_never_import_ground_truth():
    for name in PRODUCTION:
        mods = list(imported(PKG / name))
        bad = [m for m in mods if m.startswith(FORBIDDEN_PREFIXES)]
        assert not bad, f"{name} imports {bad}"


def test_production_modules_never_reference_truth_symbols():
    for name in PRODUCTION:
        tree = ast.parse((PKG / name).read_text())
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        assert not (names & FORBIDDEN_NAMES), f"{name}: {names & FORBIDDEN_NAMES}"


def test_truth_module_only_imported_by_simulator_and_evaluation():
    allowed = {"simulator/engine.py", "evaluation/ground_truth.py", "evaluation/harness.py"}
    for path in PKG.rglob("*.py"):
        rel = path.relative_to(PKG).as_posix()
        if any("_truth" in m.split(".") for m in imported(path)) and rel not in allowed:
            raise AssertionError(f"{rel} imports the private ground truth")
