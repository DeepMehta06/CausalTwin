"""CausalTwin-Verified: causal discovery, minimal intervention search and simulator verification."""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

__version__ = "1.0.0"
