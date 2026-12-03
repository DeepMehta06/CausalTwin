"""Named V2 development configurations. Discovery settings are DiscoveryConfigV2 keyword arguments, or "v1fixed" for the frozen V1 call."""

B = dict(mode="bounded", tau_max="auto", tau_cap=3, max_conds_dim=4, stack_segments=False)
CONFIGS = {
    "v1": {"disc": "v1fixed", "scm": "v1"},
    "v1_tauauto": {"disc": dict(mode="v1", tau_max="auto", tau_cap=3, alpha=0.01), "scm": "v1"},
    "bounded_a01": {"disc": {**B, "alpha": 0.01}, "scm": "v1"},
    "bounded_a05": {"disc": {**B, "alpha": 0.05}, "scm": "v1"},
    "bounded_a10": {"disc": {**B, "alpha": 0.10}, "scm": "v1"},
    "hybrid_a05": {"disc": {**B, "mode": "hybrid", "alpha": 0.05}, "scm": "v1"},
    "sparsevar": {"disc": {**B, "mode": "sparse_var", "alpha": 0.05}, "scm": "v1", "v1_contemp": False},
    "granger_mv": {"disc": {**B, "mode": "granger", "alpha": 0.05}, "scm": "v1", "v1_contemp": False},
    "scmv2_a05": {"disc": {**B, "alpha": 0.05}, "scm": "v2"},
    "scmv2_a10": {"disc": {**B, "alpha": 0.10}, "scm": "v2"},
}
Q = {"query": {}}
CONFIGS.update({
    "scmv2_a05_nograph": {"disc": {**B, "alpha": 0.05}, "scm": "v2", "query": {"max_graphs": 1}},
    "scmv2_a05_linear": {"disc": {**B, "alpha": 0.05}, "scm": "v2", "query": {"library": ("linear",)}},
    "scmv2_a05_gam": {"disc": {**B, "alpha": 0.05}, "scm": "v2", "query": {"library": ("linear", "ridge", "enet", "quad", "gam")}},
    "scmv2_a05_gbm": {"disc": {**B, "alpha": 0.05}, "scm": "v2", "query": {"library": ("linear", "ridge", "enet", "quad", "gbm")}},
    "scmv2_v1disc": {"disc": "v1fixed", "scm": "v2"},
    "scmv2_hybrid": {"disc": {**B, "mode": "hybrid", "alpha": 0.05}, "scm": "v2"},
})
CONFIGS["v2_candidate"] = {"disc": {**B, "alpha": 0.10}, "scm": "v2"}
