"""Observational failure-risk model: calibrated probability that failure occurs within the horizon.

It is trained on logs only and maps an observed state to a probability. It cannot answer interventional
questions (a classifier fitted on observational data inherits confounding); those go through the SCM.
"""
from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

from causaltwin.data import Dataset
from causaltwin.schema import FAILURE_HORIZON, FAILURE_THRESHOLD, FAILURE_VAR

CATEGORIES = [(0.15, "low"), (0.40, "moderate"), (0.70, "high"), (1.01, "critical")]


def risk_category(p: float) -> str:
    return next(label for bound, label in CATEGORIES if p < bound)


def expected_calibration_error(y: np.ndarray, p: np.ndarray, bins: int = 10) -> float:
    edges = np.linspace(0, 1, bins + 1)
    ece = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (p >= lo) & (p < hi if hi < 1 else p <= hi)
        if m.any():
            ece += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(ece)


def reliability_bins(y: np.ndarray, p: np.ndarray, bins: int = 10) -> list[dict]:
    edges = np.linspace(0, 1, bins + 1)
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (p >= lo) & (p < hi if hi < 1 else p <= hi)
        if m.any():
            out.append({"bin_lo": float(lo), "bin_hi": float(hi), "n": int(m.sum()), "mean_pred": float(p[m].mean()), "observed": float(y[m].mean())})
    return out


def score(y: np.ndarray, p: np.ndarray) -> dict:
    p = np.clip(p, 1e-4, 1 - 1e-4)
    out = {"n": int(len(y)), "base_rate": float(y.mean()), "brier": float(brier_score_loss(y, p)), "ece": expected_calibration_error(y, p)}
    out["log_loss"] = float(log_loss(y, p, labels=[0, 1]))
    out["auroc"] = float(roc_auc_score(y, p)) if 0 < y.sum() < len(y) else None
    return out


@dataclass
class RiskModel:
    features: list[str]
    base: GradientBoostingClassifier
    calibrator: IsotonicRegression
    metrics: dict
    horizon: int
    threshold: float

    @classmethod
    def fit(cls, ds: Dataset, horizon: int = FAILURE_HORIZON, threshold: float = FAILURE_THRESHOLD, seed: int = 0) -> "RiskModel":
        features = [c for c in ds.columns if c != FAILURE_VAR]
        fidx = [ds.columns.index(c) for c in features]
        X, y, seg = ds.failure_labels(horizon, threshold)
        X = X[:, fidx]
        pos = np.zeros(len(y), dtype=float)
        for s in np.unique(seg):
            idx = np.where(seg == s)[0]
            pos[idx] = np.linspace(0, 1, len(idx), endpoint=False)
        tr, ca, te = pos < 0.6, (pos >= 0.6) & (pos < 0.8), pos >= 0.8
        base = GradientBoostingClassifier(n_estimators=150, max_depth=3, learning_rate=0.08, subsample=0.8, random_state=seed)
        base.fit(X[tr], y[tr])
        cal = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
        cal.fit(base.predict_proba(X[ca])[:, 1], y[ca])
        model = cls(features, base, cal, {}, horizon, threshold)
        model.metrics = {
            "test_chronological": score(y[te], model.predict_matrix(X[te])),
            "train": score(y[tr], model.predict_matrix(X[tr])),
            "reliability_test": reliability_bins(y[te], model.predict_matrix(X[te])),
            "features": features,
            "n_train": int(tr.sum()),
            "n_calibration": int(ca.sum()),
            "n_test": int(te.sum()),
        }
        return model

    def predict_matrix(self, X: np.ndarray) -> np.ndarray:
        raw = self.base.predict_proba(X)[:, 1]
        return np.clip(self.calibrator.predict(raw), 0.0, 1.0)

    def predict_state(self, state: dict[str, float]) -> float:
        row = np.array([[state[f] for f in self.features]])
        return float(self.predict_matrix(row)[0])

    def explain(self, state: dict[str, float], top: int = 6) -> list[dict]:
        import shap

        row = np.array([[state[f] for f in self.features]])
        values = shap.TreeExplainer(self.base).shap_values(row)
        values = np.asarray(values).reshape(-1)
        order = np.argsort(-np.abs(values))[:top]
        return [{"feature": self.features[i], "value": float(row[0, i]), "shap_logodds": float(values[i])} for i in order]

    def global_importance(self, X_rows: np.ndarray) -> dict[str, float]:
        import shap

        values = np.asarray(shap.TreeExplainer(self.base).shap_values(X_rows))
        mean_abs = np.abs(values).mean(0)
        return {f: float(v) for f, v in zip(self.features, mean_abs)}

    def evaluate(self, ds: Dataset) -> dict:
        fidx = [ds.columns.index(c) for c in self.features]
        X, y, _ = ds.failure_labels(self.horizon, self.threshold)
        p = self.predict_matrix(X[:, fidx])
        return {**score(y, p), "reliability": reliability_bins(y, p)}
