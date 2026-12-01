"""Observation datasets: validated multi-segment time series with optional regime labels and failure labels."""
import io
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from causaltwin.schema import FAILURE_HORIZON, FAILURE_THRESHOLD, FAILURE_VAR, NAMES, SPEC

MIN_SEGMENT_ROWS = 300


class DatasetError(ValueError):
    pass


@dataclass
class Dataset:
    name: str
    columns: list[str]
    segments: list[np.ndarray]
    regimes: list[str | None]
    meta: dict = field(default_factory=dict)

    @property
    def n_obs(self) -> int:
        return int(sum(len(s) for s in self.segments))

    def frame(self) -> pd.DataFrame:
        parts = []
        for seg, reg in zip(self.segments, self.regimes):
            d = pd.DataFrame(seg, columns=self.columns)
            d["regime"] = reg
            parts.append(d)
        return pd.concat(parts, ignore_index=True)

    def drop(self, names: list[str]) -> "Dataset":
        keep = [i for i, c in enumerate(self.columns) if c not in set(names)]
        return Dataset(
            name=self.name,
            columns=[self.columns[i] for i in keep],
            segments=[s[:, keep] for s in self.segments],
            regimes=list(self.regimes),
            meta={**self.meta, "dropped": list(names)},
        )

    def subset_regimes(self, regimes: list[str]) -> "Dataset":
        idx = [i for i, r in enumerate(self.regimes) if r in set(regimes)]
        return Dataset(
            name=self.name,
            columns=list(self.columns),
            segments=[self.segments[i] for i in idx],
            regimes=[self.regimes[i] for i in idx],
            meta=dict(self.meta),
        )

    def column(self, name: str) -> np.ndarray:
        j = self.columns.index(name)
        return np.concatenate([s[:, j] for s in self.segments])

    def failure_labels(self, horizon: int = FAILURE_HORIZON, threshold: float = FAILURE_THRESHOLD):
        j = self.columns.index(FAILURE_VAR)
        xs, ys, segs = [], [], []
        for si, seg in enumerate(self.segments):
            over = seg[:, j] > threshold
            n = len(seg) - horizon
            future = np.array([over[t + 1 : t + 1 + horizon].any() for t in range(n)])
            xs.append(seg[:n])
            ys.append(future.astype(int))
            segs.append(np.full(n, si))
        return np.vstack(xs), np.concatenate(ys), np.concatenate(segs)

    def summary(self) -> dict:
        j = self.columns.index(FAILURE_VAR)
        rate = float(np.mean(np.concatenate([s[:, j] for s in self.segments]) > FAILURE_THRESHOLD))
        return {
            "name": self.name,
            "n_obs": self.n_obs,
            "n_segments": len(self.segments),
            "regimes": [r for r in self.regimes],
            "segment_lengths": [len(s) for s in self.segments],
            "columns": list(self.columns),
            "exceedance_rate": rate,
            "meta": self.meta,
        }


def from_frames(name: str, frames: list[pd.DataFrame], regimes: list[str | None], meta: dict | None = None) -> Dataset:
    cols = [c for c in NAMES if c in frames[0].columns]
    return validate(
        Dataset(
            name=name,
            columns=cols,
            segments=[f[cols].to_numpy(dtype=float) for f in frames],
            regimes=regimes,
            meta=meta or {},
        )
    )


def validate(ds: Dataset) -> Dataset:
    if FAILURE_VAR not in ds.columns:
        raise DatasetError(f"column {FAILURE_VAR!r} is required")
    if len(ds.columns) < 4:
        raise DatasetError("at least 4 variables are required")
    for i, seg in enumerate(ds.segments):
        if seg.ndim != 2 or seg.shape[1] != len(ds.columns):
            raise DatasetError(f"segment {i} has inconsistent shape {seg.shape}")
        if len(seg) < MIN_SEGMENT_ROWS:
            raise DatasetError(f"segment {i} has {len(seg)} rows; at least {MIN_SEGMENT_ROWS} required")
        if not np.isfinite(seg).all():
            raise DatasetError(f"segment {i} contains NaN or infinite values")
    return ds


def from_csv(name: str, content: bytes | str, regime_col: str | None = "regime") -> Dataset:
    text = content.decode("utf-8") if isinstance(content, bytes) else content
    try:
        df = pd.read_csv(io.StringIO(text))
    except Exception as exc:
        raise DatasetError(f"could not parse CSV: {exc}") from exc
    known = [c for c in df.columns if c in SPEC]
    ignored = [c for c in df.columns if c not in SPEC and c != regime_col]
    if not known:
        raise DatasetError(f"no recognised columns; expected some of {list(NAMES)}")
    missing_numeric = [c for c in known if not pd.api.types.is_numeric_dtype(df[c])]
    if missing_numeric:
        raise DatasetError(f"non-numeric columns: {missing_numeric}")
    frames, regimes = [], []
    if regime_col and regime_col in df.columns:
        run_id = (df[regime_col] != df[regime_col].shift()).cumsum()
        for _, grp in df.groupby(run_id, sort=False):
            frames.append(grp[known].reset_index(drop=True))
            regimes.append(str(grp[regime_col].iloc[0]))
    else:
        frames.append(df[known].reset_index(drop=True))
        regimes.append(None)
    return from_frames(name, frames, regimes, meta={"source": "csv", "ignored_columns": ignored})
