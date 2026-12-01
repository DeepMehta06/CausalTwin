"""PRIVATE ground truth of the synthetic plant: structural equations, regime parameters, true graph.

Only the simulator engine and the evaluation package may import this module. Discovery, SCM, risk,
optimizer, confidence and baseline modules must never touch it (enforced by tests/test_isolation.py).
All equations operate on standardized (z-score) values.
"""
import numpy as np

from causaltwin.schema import INDEX, NAMES

NOISE_SD = {
    "ambient_temp": 0.65,
    "coolant_flow": 0.45,
    "feed_rate": 0.45,
    "heater_power": 0.45,
    "valve_position": 0.45,
    "machine_temp": 0.40,
    "pressure": 0.35,
    "vibration": 0.35,
    "bearing_wear": 0.25,
    "oil_viscosity": 0.40,
    "power_draw": 0.40,
    "coolant_temp_out": 0.40,
    "filter_dp": 0.40,
    "exhaust_damper": 0.35,
    "humidity": 0.50,
    "line_speed": 0.40,
    "noise_sensor": 0.60,
    "failure_index": 0.30,
}

REGIME_PARAMS = {
    "nominal": dict(sp={}, amb=0.0, cool_eff=1.0, wear_mult=1.0, amb_to_f=1.0),
    "high_load": dict(
        sp={"feed_rate": 0.6, "heater_power": 0.4, "valve_position": -0.3},
        amb=0.2,
        cool_eff=1.0,
        wear_mult=1.15,
        amb_to_f=1.0,
    ),
    "degraded_cooling": dict(
        sp={"coolant_flow": -0.4},
        amb=0.8,
        cool_eff=0.6,
        wear_mult=1.1,
        amb_to_f=1.0,
    ),
}

DECOY = "exhaust_damper"
HIDDEN_CONFOUNDER = "ambient_temp"
LEVER_NAMES = ("feed_rate", "heater_power", "valve_position")

TRUE_LINKS = [
    ("ambient_temp", "ambient_temp", 1),
    ("coolant_flow", "coolant_flow", 1),
    ("feed_rate", "feed_rate", 1),
    ("heater_power", "heater_power", 1),
    ("valve_position", "valve_position", 1),
    ("machine_temp", "machine_temp", 1),
    ("heater_power", "machine_temp", 1),
    ("coolant_flow", "machine_temp", 1),
    ("ambient_temp", "machine_temp", 1),
    ("feed_rate", "machine_temp", 1),
    ("pressure", "pressure", 1),
    ("feed_rate", "pressure", 1),
    ("valve_position", "pressure", 1),
    ("vibration", "vibration", 1),
    ("pressure", "vibration", 1),
    ("bearing_wear", "bearing_wear", 1),
    ("machine_temp", "bearing_wear", 1),
    ("vibration", "bearing_wear", 2),
    ("oil_viscosity", "oil_viscosity", 1),
    ("machine_temp", "oil_viscosity", 1),
    ("power_draw", "power_draw", 1),
    ("heater_power", "power_draw", 1),
    ("feed_rate", "power_draw", 1),
    ("coolant_temp_out", "coolant_temp_out", 1),
    ("machine_temp", "coolant_temp_out", 1),
    ("coolant_flow", "coolant_temp_out", 1),
    ("filter_dp", "filter_dp", 1),
    ("feed_rate", "filter_dp", 1),
    ("exhaust_damper", "exhaust_damper", 1),
    ("ambient_temp", "exhaust_damper", 1),
    ("machine_temp", "coolant_flow", 1),
    ("humidity", "humidity", 1),
    ("ambient_temp", "humidity", 1),
    ("line_speed", "line_speed", 1),
    ("feed_rate", "line_speed", 1),
    ("noise_sensor", "noise_sensor", 1),
    ("failure_index", "failure_index", 1),
    ("bearing_wear", "failure_index", 1),
    ("pressure", "failure_index", 1),
    ("ambient_temp", "failure_index", 2),
    ("machine_temp", "failure_index", 1),
]


def true_edge_set() -> set[tuple[str, str, int]]:
    return set(TRUE_LINKS)


def noise_sd_vector() -> np.ndarray:
    return np.array([NOISE_SD[n] for n in NAMES])


def step(h1: np.ndarray, h2: np.ndarray, h3: np.ndarray, eps: np.ndarray, regime: str) -> np.ndarray:
    """One structural step. h1,h2,h3 are (P,V) z-values at t-1,t-2,t-3; eps is (P,V) noise already scaled."""
    p = REGIME_PARAMS[regime]
    c = lambda name, a: a[:, INDEX[name]]
    out = np.empty_like(h1)

    def put(name, value):
        out[:, INDEX[name]] = value + eps[:, INDEX[name]]

    sp = p["sp"]
    put("ambient_temp", 0.85 * c("ambient_temp", h1) + 0.15 * p["amb"])
    for lever in LEVER_NAMES:
        put(lever, 0.8 * c(lever, h1) + 0.2 * sp.get(lever, 0.0))
    put(
        "coolant_flow",
        0.65 * c("coolant_flow", h1) + 0.30 * c("machine_temp", h1) + 0.2 * sp.get("coolant_flow", 0.0),
    )
    put("exhaust_damper", 0.5 * c("exhaust_damper", h1) + 1.0 * c("ambient_temp", h1))

    put(
        "machine_temp",
        0.5 * c("machine_temp", h1)
        + 0.45 * c("heater_power", h1)
        - 0.85 * p["cool_eff"] * c("coolant_flow", h1)
        + 0.35 * c("ambient_temp", h1)
        + 0.15 * c("feed_rate", h1),
    )
    put(
        "pressure",
        0.4 * c("pressure", h1)
        + 0.55 * c("feed_rate", h1)
        - 0.85 * c("valve_position", h1)
        + 0.10 * c("feed_rate", h1) ** 2,
    )
    put("vibration", 0.4 * c("vibration", h1) + 0.5 * c("pressure", h1))
    t1 = c("machine_temp", h1)
    put(
        "bearing_wear",
        0.70 * c("bearing_wear", h1)
        + 0.20 * t1
        + 0.10 * np.maximum(t1, 0.0) ** 2
        + 0.25 * p["wear_mult"] * c("vibration", h2),
    )
    put("oil_viscosity", 0.5 * c("oil_viscosity", h1) - 0.5 * t1)
    put("power_draw", 0.4 * c("power_draw", h1) + 0.4 * c("heater_power", h1) + 0.3 * c("feed_rate", h1))
    put(
        "coolant_temp_out",
        0.4 * c("coolant_temp_out", h1) + 0.5 * t1 - 0.4 * c("coolant_flow", h1),
    )
    put("filter_dp", 0.5 * c("filter_dp", h1) + 0.5 * c("feed_rate", h1))
    put("humidity", 0.6 * c("humidity", h1) + 0.4 * c("ambient_temp", h1))
    put("line_speed", 0.5 * c("line_speed", h1) + 0.6 * c("feed_rate", h1))
    put("noise_sensor", 0.7 * c("noise_sensor", h1))
    put(
        "failure_index",
        0.3 * c("failure_index", h1)
        + 0.28 * c("bearing_wear", h1)
        + 0.30 * c("pressure", h1)
        + 0.06 * np.maximum(c("pressure", h1), 0.0) ** 2
        + 0.15 * c("machine_temp", h1)
        + 0.30 * p["amb_to_f"] * c("ambient_temp", h2),
    )
    return out
