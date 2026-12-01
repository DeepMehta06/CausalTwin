import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("CAUSALTWIN_DATA_DIR", tempfile.mkdtemp(prefix="ct-test-"))

import pytest

from causaltwin.evaluation.harness import training_dataset
from causaltwin.simulator import Simulator
from causaltwin.twin import build_twin


@pytest.fixture(scope="session")
def sim():
    return Simulator()


@pytest.fixture(scope="session")
def train_ds(sim):
    return training_dataset(sim, 3000, 11)


@pytest.fixture(scope="session")
def twin(train_ds):
    return build_twin(train_ds)
