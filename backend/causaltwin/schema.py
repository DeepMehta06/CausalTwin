"""Public system schema: variable names, units, operating ranges and actuatability.

This is operator-visible metadata that any monitoring deployment would have. It contains no causal
structure; the true graph lives only in causaltwin.simulator._truth.
"""
from dataclasses import dataclass

FAILURE_VAR = "failure_index"
FAILURE_THRESHOLD = 32.0
FAILURE_HORIZON = 15
MAX_LAG = 3


@dataclass(frozen=True)
class VariableSpec:
    name: str
    unit: str
    mean: float
    scale: float
    lo: float
    hi: float
    actuatable: bool
    description: str
    cost_weight: float = 1.0

    @property
    def span(self) -> float:
        return self.hi - self.lo


VARIABLES: tuple[VariableSpec, ...] = (
    VariableSpec("coolant_flow", "L/min", 60.0, 12.0, 25.0, 95.0, True, "Coolant circulation rate", 1.0),
    VariableSpec("feed_rate", "kg/min", 35.0, 6.0, 15.0, 55.0, True, "Material feed rate", 1.2),
    VariableSpec("heater_power", "kW", 60.0, 9.0, 35.0, 85.0, True, "Heater power setpoint", 1.0),
    VariableSpec("valve_position", "%", 50.0, 12.0, 15.0, 85.0, True, "Relief valve opening", 0.8),
    VariableSpec("ambient_temp", "degC", 28.0, 5.0, 5.0, 50.0, False, "Ambient hall temperature", 1.0),
    VariableSpec("machine_temp", "degC", 78.0, 8.0, 40.0, 120.0, False, "Core machine temperature", 1.0),
    VariableSpec("pressure", "bar", 6.5, 0.9, 3.0, 11.0, False, "Line pressure", 1.0),
    VariableSpec("vibration", "mm/s", 3.2, 0.8, 0.5, 8.0, False, "Bearing vibration", 1.0),
    VariableSpec("bearing_wear", "%", 35.0, 8.0, 5.0, 80.0, False, "Estimated bearing wear", 1.0),
    VariableSpec("oil_viscosity", "cSt", 46.0, 5.0, 25.0, 70.0, False, "Lubricant viscosity", 1.0),
    VariableSpec("power_draw", "kW", 120.0, 15.0, 60.0, 190.0, False, "Electrical power draw", 1.0),
    VariableSpec("coolant_temp_out", "degC", 42.0, 4.0, 25.0, 65.0, False, "Coolant outlet temperature", 1.0),
    VariableSpec("filter_dp", "kPa", 18.0, 3.0, 6.0, 32.0, False, "Filter pressure drop", 1.0),
    VariableSpec("exhaust_damper", "%", 40.0, 10.0, 10.0, 80.0, True, "Exhaust damper position (auto-tracks ambient)", 0.8),
    VariableSpec("humidity", "%", 55.0, 8.0, 25.0, 90.0, False, "Relative humidity", 1.0),
    VariableSpec("line_speed", "m/min", 22.0, 3.0, 10.0, 34.0, False, "Conveyor line speed", 1.0),
    VariableSpec("noise_sensor", "a.u.", 100.0, 5.0, 80.0, 120.0, False, "Auxiliary acoustic sensor", 1.0),
    VariableSpec(FAILURE_VAR, "a.u.", 20.0, 5.0, 0.0, 45.0, False, "Failure stress index (failure above threshold)", 1.0),
)

NAMES: tuple[str, ...] = tuple(v.name for v in VARIABLES)
INDEX: dict[str, int] = {n: i for i, n in enumerate(NAMES)}
SPEC: dict[str, VariableSpec] = {v.name: v for v in VARIABLES}
ACTUATABLE: tuple[str, ...] = tuple(v.name for v in VARIABLES if v.actuatable)
REGIMES: tuple[str, ...] = ("nominal", "high_load", "degraded_cooling")
HELD_OUT_REGIME = "degraded_cooling"
TRAIN_REGIMES: tuple[str, ...] = ("nominal", "high_load")


def to_z(values, names=NAMES):
    import numpy as np

    mean = np.array([SPEC[n].mean for n in names])
    scale = np.array([SPEC[n].scale for n in names])
    return (np.asarray(values, dtype=float) - mean) / scale


def from_z(values, names=NAMES):
    import numpy as np

    mean = np.array([SPEC[n].mean for n in names])
    scale = np.array([SPEC[n].scale for n in names])
    return np.asarray(values, dtype=float) * scale + mean


def schema_dict() -> list[dict]:
    return [
        {
            "name": v.name,
            "unit": v.unit,
            "mean": v.mean,
            "scale": v.scale,
            "lo": v.lo,
            "hi": v.hi,
            "actuatable": v.actuatable,
            "description": v.description,
            "cost_weight": v.cost_weight,
        }
        for v in VARIABLES
    ]
