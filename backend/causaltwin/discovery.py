"""Causal discovery with PCMCI+ (Tigramite).

Discovered edges are statistical hypotheses under causal sufficiency, faithfulness and the assumptions of
the chosen conditional independence test. They are not proven causal relationships.
"""
import time
from dataclasses import asdict, dataclass, field

import numpy as np

from causaltwin.data import Dataset
from causaltwin.schema import FAILURE_VAR, MAX_LAG


@dataclass
class DomainKnowledge:
    forbidden_edges: list[tuple[str, str]] = field(default_factory=list)
    forbid_outgoing_from: list[str] = field(default_factory=lambda: [FAILURE_VAR])
    forbid_into: list[str] = field(default_factory=list)

    def allows(self, src: str, tgt: str) -> bool:
        if (src, tgt) in set(map(tuple, self.forbidden_edges)):
            return False
        if src in self.forbid_outgoing_from and src != tgt:
            return False
        if tgt in self.forbid_into and src != tgt:
            return False
        return True


@dataclass
class DiscoveryConfig:
    tau_max: int = MAX_LAG
    alpha: float = 0.01
    ci_test: str = "parcorr"
    domain: DomainKnowledge = field(default_factory=DomainKnowledge)
    max_cmi_samples: int = 2500


@dataclass
class Edge:
    source: str
    target: str
    lag: int
    strength: float
    pvalue: float
    stability: float | None = None
    link_type: str = "-->"

    def key(self) -> tuple[str, str, int]:
        return (self.source, self.target, self.lag)


@dataclass
class DiscoveryResult:
    variables: list[str]
    edges: list[Edge]
    unoriented: list[Edge]
    config: dict
    n_obs: int
    runtime_s: float
    warnings: list[str] = field(default_factory=list)

    def lagged_parents(self) -> dict[str, list[tuple[str, int]]]:
        parents: dict[str, list[tuple[str, int]]] = {v: [] for v in self.variables}
        for e in self.edges:
            parents[e.target].append((e.source, e.lag))
        return parents

    def to_dict(self) -> dict:
        return {
            "variables": self.variables,
            "edges": [asdict(e) for e in self.edges],
            "unoriented": [asdict(e) for e in self.unoriented],
            "config": self.config,
            "n_obs": self.n_obs,
            "runtime_s": self.runtime_s,
            "warnings": self.warnings,
        }


def _link_assumptions(names: list[str], tau_max: int, dk: DomainKnowledge) -> dict:
    n = len(names)
    la: dict[int, dict] = {j: {} for j in range(n)}
    for j, tgt in enumerate(names):
        for i, src in enumerate(names):
            if not dk.allows(src, tgt):
                continue
            for tau in range(1, tau_max + 1):
                la[j][(i, -tau)] = "-?>"
    for j, tgt in enumerate(names):
        for i, src in enumerate(names):
            if i >= j:
                continue
            fwd, bwd = dk.allows(src, tgt), dk.allows(tgt, src)
            if fwd and bwd:
                la[j][(i, 0)] = "o?o"
                la[i][(j, 0)] = "o?o"
            elif fwd:
                la[j][(i, 0)] = "-?>"
            elif bwd:
                la[i][(j, 0)] = "-?>"
    return la


def _ci_test(cfg: DiscoveryConfig):
    from tigramite.independence_tests.cmiknn import CMIknn
    from tigramite.independence_tests.parcorr import ParCorr

    if cfg.ci_test == "cmiknn":
        return CMIknn(significance="shuffle_test", knn=0.1, shuffle_neighbors=5, transform="ranks", sig_samples=200)
    return ParCorr(significance="analytic")


def discover(ds: Dataset, cfg: DiscoveryConfig | None = None) -> DiscoveryResult:
    from tigramite import data_processing as pp
    from tigramite.pcmci import PCMCI

    cfg = cfg or DiscoveryConfig()
    t0 = time.perf_counter()
    names = list(ds.columns)
    warnings: list[str] = []
    segments = ds.segments
    if cfg.ci_test == "cmiknn":
        cap = cfg.max_cmi_samples
        total = sum(len(s) for s in segments)
        if total > cap:
            step = int(np.ceil(total / cap))
            segments = [s[::step] for s in segments]
            warnings.append(f"CMIknn: series thinned by {step}x to {sum(len(s) for s in segments)} rows for tractability")
    data = {i: np.asarray(seg, dtype=float) for i, seg in enumerate(segments)}
    frame = pp.DataFrame(data, analysis_mode="multiple", var_names=names)
    pcmci = PCMCI(dataframe=frame, cond_ind_test=_ci_test(cfg), verbosity=0)
    la = _link_assumptions(names, cfg.tau_max, cfg.domain)
    res = pcmci.run_pcmciplus(tau_min=0, tau_max=cfg.tau_max, pc_alpha=cfg.alpha, link_assumptions=la)
    graph, val, pm = res["graph"], res["val_matrix"], res["p_matrix"]
    edges: list[Edge] = []
    unoriented: list[Edge] = []
    for i in range(len(names)):
        for j in range(len(names)):
            for tau in range(graph.shape[2]):
                g = graph[i, j, tau]
                if g == "":
                    continue
                e = Edge(names[i], names[j], tau, float(val[i, j, tau]), float(pm[i, j, tau]), None, g)
                if tau > 0:
                    if g == "-->":
                        edges.append(e)
                elif g == "-->":
                    edges.append(e)
                elif g in ("o-o", "x-x", "o->"):
                    if i < j:
                        unoriented.append(e)
    if unoriented:
        warnings.append(f"{len(unoriented)} contemporaneous link(s) could not be oriented; they are excluded from the SCM")
    return DiscoveryResult(
        variables=names,
        edges=edges,
        unoriented=unoriented,
        config={
            "tau_max": cfg.tau_max,
            "alpha": cfg.alpha,
            "ci_test": cfg.ci_test,
            "forbid_outgoing_from": cfg.domain.forbid_outgoing_from,
            "forbid_into": cfg.domain.forbid_into,
            "forbidden_edges": [list(p) for p in cfg.domain.forbidden_edges],
        },
        n_obs=ds.n_obs,
        runtime_s=time.perf_counter() - t0,
        warnings=warnings,
    )


def block_subsample(ds: Dataset, rng: np.random.Generator, block: int = 150, frac: float = 0.7) -> Dataset:
    """Keep a random fraction of contiguous blocks without replacement; each kept block is its own segment."""
    segs, regs = [], []
    for seg, reg in zip(ds.segments, ds.regimes):
        n_blocks = len(seg) // block
        keep = np.sort(rng.choice(n_blocks, size=max(2, int(round(frac * n_blocks))), replace=False))
        for b in keep:
            segs.append(seg[b * block : (b + 1) * block])
            regs.append(reg)
    return Dataset(ds.name, list(ds.columns), segs, regs, dict(ds.meta))


def edge_stability(ds: Dataset, base: DiscoveryResult, cfg: DiscoveryConfig, n_boot: int = 8, seed: int = 0, progress=None) -> DiscoveryResult:
    rng = np.random.default_rng(seed)
    counts: dict[tuple[str, str, int], int] = {}
    for b in range(n_boot):
        r = discover(block_subsample(ds, rng), cfg)
        for e in r.edges:
            counts[e.key()] = counts.get(e.key(), 0) + 1
        if progress:
            progress(b + 1, n_boot)
    for e in base.edges:
        e.stability = counts.get(e.key(), 0) / n_boot
    base.warnings.append(f"edge stability: share of {n_boot} rediscoveries on random 70% subsamples of 150-step blocks in which the edge reappears")
    return base
