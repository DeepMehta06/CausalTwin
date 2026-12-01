"""Public simulator interface.

Accepts a configuration and intervention specifications and returns observations, simulated outcomes and
execution metadata. It exposes no causal structure: the ground truth is private to simulator._truth.
Rollouts are vectorized over (interventions x replicates) and share one noise tensor across interventions
(common random numbers), so matched comparisons differ only by the intervention.
"""
import hashlib
import json
import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from causaltwin.schema import (
    FAILURE_HORIZON,
    FAILURE_THRESHOLD,
    FAILURE_VAR,
    INDEX,
    NAMES,
    REGIMES,
    SPEC,
    from_z,
    to_z,
)
from causaltwin.simulator import _truth

V = len(NAMES)
FAIL_IDX = INDEX[FAILURE_VAR]
FAIL_Z = (FAILURE_THRESHOLD - SPEC[FAILURE_VAR].mean) / SPEC[FAILURE_VAR].scale


@dataclass(frozen=True)
class SimConfig:
    noise_scale: float = 1.0
    disturbance_rate: float = 0.01
    disturbance_magnitude: float = 3.0

    def digest(self) -> str:
        return hashlib.sha256(json.dumps(self.__dict__, sort_keys=True).encode()).hexdigest()[:12]


@dataclass
class State:
    regime: str
    history: np.ndarray
    seed: int

    def latest(self) -> dict[str, float]:
        return {n: float(self.history[-1, i]) for i, n in enumerate(NAMES)}


@dataclass
class RolloutResult:
    failed: np.ndarray
    f_max: np.ndarray
    paths: np.ndarray | None
    metadata: dict = field(default_factory=dict)


class Simulator:
    def __init__(self, config: SimConfig | None = None):
        self.config = config or SimConfig()
        self._sd = _truth.noise_sd_vector() * self.config.noise_scale

    def _noise(self, rng: np.random.Generator, shape: tuple[int, ...]) -> np.ndarray:
        eps = rng.standard_normal(shape + (V,)) * self._sd
        if self.config.disturbance_rate > 0:
            shock = rng.random(shape) < self.config.disturbance_rate
            sign = rng.choice([-1.0, 1.0], size=shape)
            eps[..., INDEX["ambient_temp"]] += (
                shock * sign * self.config.disturbance_magnitude * self._sd[INDEX["ambient_temp"]]
            )
        return eps

    def generate(self, regime: str, n_steps: int, seed: int, burn: int = 200) -> pd.DataFrame:
        if regime not in REGIMES:
            raise ValueError(f"unknown regime {regime!r}")
        t0 = time.perf_counter()
        rng = np.random.default_rng(seed)
        total = n_steps + burn
        eps = self._noise(rng, (total,))
        z = np.zeros((total + 3, V))
        for t in range(3, total + 3):
            z[t] = _truth.step(z[t - 1 : t], z[t - 2 : t - 1], z[t - 3 : t - 2], eps[t - 3 : t - 2], regime)[0]
        z = z[3 + burn :]
        df = pd.DataFrame(from_z(z), columns=list(NAMES))
        df.attrs.update(
            regime=regime,
            seed=seed,
            config=self.config.digest(),
            runtime_s=time.perf_counter() - t0,
        )
        return df

    def initial_state(self, regime: str, seed: int, warmup: int = 150) -> State:
        df = self.generate(regime, 3, seed, burn=warmup)
        return State(regime=regime, history=df.to_numpy()[-3:].copy(), seed=seed)

    def rollout(
        self,
        state: State,
        interventions: list[dict[str, float]] | None = None,
        horizon: int = FAILURE_HORIZON,
        n_replicates: int = 1,
        seed: int | None = None,
        return_paths: bool = False,
    ) -> RolloutResult:
        t0 = time.perf_counter()
        ivs = interventions if interventions else [{}]
        K, R = len(ivs), n_replicates
        do = np.full((K, V), np.nan)
        for k, iv in enumerate(ivs):
            for name, value in iv.items():
                if name not in INDEX:
                    raise KeyError(f"unknown variable {name!r}")
                do[k, INDEX[name]] = to_z([value], [name])[0]
        rng = np.random.default_rng(state.seed * 7919 + 13 if seed is None else seed)
        eps = self._noise(rng, (horizon, R))
        hist = to_z(state.history)
        h = [np.tile(hist[i], (K * R, 1)) for i in (2, 1, 0)]
        do_rep = np.repeat(do, R, axis=0)
        mask = ~np.isnan(do_rep)
        do_fill = np.where(mask, do_rep, 0.0)
        f_max = np.full(K * R, -np.inf)
        paths = np.empty((K * R, horizon, V)) if return_paths else None
        for t in range(horizon):
            e = np.tile(eps[t], (K, 1))
            nxt = _truth.step(h[0], h[1], h[2], e, state.regime)
            nxt = np.where(mask, do_fill, nxt)
            f_max = np.maximum(f_max, nxt[:, FAIL_IDX])
            if paths is not None:
                paths[:, t] = nxt
            h = [nxt, h[0], h[1]]
        failed = (f_max > FAIL_Z).reshape(K, R)
        out_paths = None
        if paths is not None:
            out_paths = from_z(paths.reshape(K * R * horizon, V)).reshape(K, R, horizon, V)
        return RolloutResult(
            failed=failed,
            f_max=f_max.reshape(K, R) * SPEC[FAILURE_VAR].scale + SPEC[FAILURE_VAR].mean,
            paths=out_paths,
            metadata={
                "regime": state.regime,
                "state_seed": state.seed,
                "horizon": horizon,
                "replicates": R,
                "interventions": K,
                "config": self.config.digest(),
                "runtime_s": time.perf_counter() - t0,
            },
        )

    def baseline_failure(self, state: State, horizon: int = FAILURE_HORIZON, n_replicates: int = 1, seed: int | None = None) -> np.ndarray:
        return self.rollout(state, None, horizon, n_replicates, seed).failed[0]

    def failure_episodes(
        self,
        regime: str,
        n: int,
        seed0: int,
        horizon: int = FAILURE_HORIZON,
        max_tries: int = 5000,
    ) -> tuple[list[State], dict]:
        """Rejection-sample states whose matched baseline rollout (default noise stream) ends in failure."""
        episodes, tries = [], 0
        s = seed0
        while len(episodes) < n and tries < max_tries:
            tries += 1
            state = self.initial_state(regime, s)
            s += 1
            if self.rollout(state, None, horizon, 1).failed[0, 0]:
                episodes.append(state)
        return episodes, {"regime": regime, "tries": tries, "accepted": len(episodes), "acceptance": len(episodes) / max(tries, 1)}
