"""Psychrometrics (WMO) and hourly mould model (ASHRAE 160, VTT)."""
from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

STEP = 900
DAYS = 30
SLOTS = DAYS * 86400 // STEP
MODEL_VERSION = 2
INITIAL_HISTORY_DAYS = 365

KEYS = (
    "outdoor_temperature", "outdoor_humidity",
    "attic_temperature", "attic_humidity",
    "indoor_temperature", "indoor_humidity",
)
TEMPERATURE_KEYS = {"outdoor_temperature", "attic_temperature", "indoor_temperature", "surface_temperature"}
Sample = list[float | str]  # surface °C, surface RH %, origin


def number(value: Any) -> float | None:
    try:
        v = float(value)
        return v if math.isfinite(v) else None
    except (ValueError, TypeError, OverflowError):
        return None


def normalize(value: Any, unit: str | None, temperature: bool) -> float | None:
    """Convert supported HA state units and reject invalid inputs."""
    v = number(value)
    if v is None:
        return None
    u = (unit or "").strip().lower()
    if temperature:
        if u in {"°f", "f", "fahrenheit"}:
            v = (v - 32) * 5 / 9
        elif u in {"k", "kelvin"}:
            v -= 273.15
        elif u not in {"", "°c", "c", "celsius"}:
            return None
        return v if -45 <= v <= 60 else None
    if u not in {"", "%"}:
        return None
    return v if 0 <= v <= 100 else None


def sensor_role_errors(data: Mapping[str, str], units: Mapping[str, str]) -> dict[str, str]:
    """Accept duplicate same-kind inputs; give field-specific mixed-unit errors."""
    errors = {}
    fields = list(KEYS) + (["surface_temperature"] if data.get("surface_temperature") else [])
    temperatures = {data[k] for k in fields if k in TEMPERATURE_KEYS}
    humidities = {data[k] for k in fields if k not in TEMPERATURE_KEYS}
    shared = temperatures & humidities
    for key in fields:
        entity_id = data[key]
        unit = str(units.get(entity_id) or "").strip().lower()
        wanted = {"", "°c", "c", "celsius", "°f", "f", "fahrenheit", "k", "kelvin"} if key in TEMPERATURE_KEYS else {"", "%"}
        if unit not in wanted:
            errors[key] = "incorrect_unit"
        elif entity_id in shared and not unit:
            errors[key] = "mixed_measurements"
    return errors


def saturation_pressure(t: float, ice: bool = False) -> float:
    # WMO Guide No. 8, Annex 4.B. Pressure enhancement factor omitted.
    if ice:
        return 6.112 * math.exp(22.46 * t / (272.62 + t))
    return 6.112 * math.exp(17.62 * t / (243.12 + t))


def pressure(t: float, rh: float) -> float:
    return saturation_pressure(t) * rh / 100


def absolute_humidity(t: float, rh: float) -> float:
    return 216.7 * pressure(t, rh) / (273.15 + t)


def dew_point(t: float, rh: float, ice: bool = False) -> float | None:
    if rh <= 0:
        return None
    log = math.log(pressure(t, rh) / 6.112)
    return (272.62 * log / (22.46 - log)) if ice else (243.12 * log / (17.62 - log))


def slot(timestamp: float) -> int:
    return int(timestamp // STEP) * STEP


def climate(values: Mapping[str, float | None], offset: float, measured: bool) -> dict[str, Any]:
    """Instantaneous psychrometrics; leave missing measurements unknown."""
    out: dict[str, Any] = {}
    vapours: dict[str, float] = {}
    for location in ("outdoor", "attic", "indoor"):
        t, rh = values.get(location + "_temperature"), values.get(location + "_humidity")
        if t is not None and rh is not None:
            out[location + "_absolute_humidity"] = absolute_humidity(t, rh)
            out[location + "_dew_point"] = dew_point(t, rh)
            vapours[location] = pressure(t, rh)
    if {"attic", "outdoor"} <= vapours.keys():
        # Equivalent moisture concentration, both evaluated at attic temperature.
        t = values["attic_temperature"]
        out["moisture_excess"] = 216.7 * (vapours["attic"] - vapours["outdoor"]) / (273.15 + t)
        out["outdoor_rh_at_attic_temperature"] = 100 * vapours["outdoor"] / saturation_pressure(t)
    if "indoor" in vapours and values.get("attic_temperature") is not None:
        out["indoor_rh_at_attic_temperature"] = 100 * vapours["indoor"] / saturation_pressure(values["attic_temperature"])
    t = values.get("attic_temperature")
    surface = values.get("surface_temperature") if measured else (None if t is None else t - offset)
    out["surface_source"] = "measured" if measured else "estimated"
    if surface is not None:
        out["surface_temperature"] = surface
    if surface is not None and "attic" in vapours and -45 <= surface <= 60:
        # Sensor RH is assumed referenced to water, including below 0°C.
        # VTT RH is water-referenced; compare ice saturation separately for frost.
        rh = 100 * vapours["attic"] / saturation_pressure(surface)
        out["surface_rh"] = min(100.0, rh)
        dew = out["attic_dew_point"]
        if surface < 0:
            t, rh_air = values["attic_temperature"], values["attic_humidity"]
            dew = dew_point(t, rh_air, ice=True)
        if dew is not None:
            out["dew_margin"] = surface - dew
        out["condensation"] = vapours["attic"] >= saturation_pressure(surface, ice=surface < 0)
        out["saturation_type"] = "frost" if surface < 0 else "condensation"
    return out


def sample_from(data: Mapping[str, Any], source: str) -> Sample | None:
    if data.get("surface_temperature") is None or data.get("surface_rh") is None:
        return None
    return [float(data["surface_temperature"]), float(data["surface_rh"]), source]


# ASHRAE 160-2021 §6.1 (public addendum e to 160-2009), table 6.1.2:
# (k1 below index 1, k1 at/above 1, W, A, B, C).
MATERIALS = {
    "very_sensitive": (1.0, 2.0, 0.0, 1.0, 7.0, 2.0),
    "sensitive": (.578, .386, 1.0, .3, 6.0, 1.0),
    "medium_resistant": (.072, .097, 1.0, 0.0, 5.0, 1.5),
    "resistant": (.033, .014, 1.0, 0.0, 3.0, 1.0),
}
# Codes only; texts live in translations/*.json.
RISKS = ("index_above_3", "condensation_or_frost", "growth_conditions",
         "modelled_growth", "incomplete", "no_growth_conditions")
DECLINE = 0.1  # ASHRAE recommended without material-specific decline tests.


def critical_rh(t: float, material: str = "very_sensitive") -> float:
    """ASHRAE 160 equations 6-2a/6-3a; no favourable growth at T <= 0."""
    if t <= 0:
        return 100.0
    boundary, plateau = (20.0, 80.0) if material in ("very_sensitive", "sensitive") else (7.0, 85.0)
    if t > boundary:
        return plateau
    return -0.00267*t**3 + 0.160*t**2 - 3.13*t + 100.0


def favorable(t: float, rh: float, material: str = "very_sensitive") -> bool:
    return t > 0 and rh > critical_rh(t, material)


def maximum_index(t: float, rh: float, material: str) -> float | None:
    if not favorable(t, rh, material):
        return None
    _, _, _, a, b, c = MATERIALS[material]
    crit = critical_rh(t, material)
    x = (rh - crit) / (100 - crit)
    return a + b*x - c*x*x


def mold_step(index: float, decline_hours: int, t: float, rh: float,
              material: str = "very_sensitive", k3: float = DECLINE) -> tuple[float, int]:
    """One completed one-hour step: equations 6-1, 6-4a through 6-7."""
    if favorable(t, rh, material):
        low, high, w, *_ = MATERIALS[material]
        k1 = low if index < 1 else high
        mmax = maximum_index(t, rh, material)
        k2 = max(0.0, 1 - math.exp(2.3*(index - mmax)))
        delta = k1*k2 / (168 * math.exp(-.68*math.log(t) - 13.9*math.log(rh) + .14*w + 66.02))
        return min(6.0, max(0.0, index + delta)), 0
    decline_hours += 1
    delta = -.00133*k3 if decline_hours <= 6 else (0.0 if decline_hours <= 24 else -.000667*k3)
    return max(0.0, index + delta), decline_hours


def hour_snapshot(samples: Mapping[int, Sample], stamp: int) -> tuple[float, float, str] | None:
    """Require four slots; aggregate coincident approximate hourly observations."""
    vals = [samples.get(stamp + offset) for offset in range(0, 3600, STEP)]
    if not all(v is not None for v in vals):
        return None
    source = "statistics" if any(v[2] == "statistics" for v in vals) else (
        "history" if any(v[2] == "history" for v in vals) else "live")
    return sum(v[0] for v in vals)/4, sum(v[1] for v in vals)/4, source


def fresh_model() -> dict[str, Any]:
    return {"index": 0.0, "peak": 0.0, "decline_hours": 0, "start": None,
            "next_hour": None, "valid_hours": 0, "missing_hours": 0,
            "statistics_hours": 0, "history_hours": 0, "live_hours": 0,
            "decline_known": True}


def advance_model(state: dict[str, Any], samples: Mapping[int, Sample], now: float,
                  material: str = "very_sensitive") -> None:
    """Persist model over years. Skip gaps, explicitly mark index as conditional."""
    end = int(now // 3600)*3600
    if state["next_hour"] is None:
        candidates = sorted({int(k//3600)*3600 for k in samples if k < end})
        start = next((h for h in candidates if hour_snapshot(samples,h) is not None), None)
        if start is None:
            return
        state["start"] = state["next_hour"] = start
    for stamp in range(state["next_hour"], end, 3600):
        snapshot = hour_snapshot(samples, stamp)
        if snapshot is None:
            state["missing_hours"] += 1
            state["decline_known"] = False
        else:
            t, rh, source = snapshot
            state["valid_hours"] += 1
            state[source+"_hours"] += 1
            if favorable(t, rh, material):
                state["decline_known"] = True
            if state["decline_known"]:
                state["index"], state["decline_hours"] = mold_step(
                    state["index"], state["decline_hours"], t, rh, material)
            # If a gap obscures when decline began, do not invent drying.
            state["peak"] = max(state["peak"], state["index"])
        state["next_hour"] = stamp + 3600


def summarize(samples: Mapping[int, Sample], now: float, days: int,
              material: str = "very_sensitive") -> dict[str, Any]:
    end = slot(now)
    count_expected = days * 86400 // STEP
    start = end - count_expected * STEP
    s = [v for k, v in samples.items() if start <= k < end]
    return {
        "coverage": 100 * len(s) / count_expected,
        "observed_hours": len(s) * .25,
        "favorable_hours": sum(favorable(v[0], v[1], material) for v in s) * .25,
        "saturated_hours": sum(v[1] >= 100 for v in s) * .25,
        "estimated_history_hours": sum(v[2] == "statistics" for v in s) * .25,
        "raw_history_hours": sum(v[2] == "history" for v in s) * .25,
        "live_hours": sum(v[2] == "live" for v in s) * .25,
    }


def recent_coverage(samples: Mapping[int, Sample], now: float, model_start: int | None) -> float | None:
    """Observed share (%) of the last 30 days, or since the model started if later."""
    if model_start is None:
        return None
    end = slot(now)
    start = max(end - SLOTS * STEP, int(model_start))
    expected = (end - start) // STEP
    if expected <= 0:
        return None
    return 100 * sum(start <= k < end for k in samples) / expected


def assess(data: Mapping[str, Any], state: Mapping[str, Any],
           summaries: Mapping[int, dict[str, Any]], material: str = "very_sensitive") -> dict[str, Any]:
    """Separate scientific criterion, present conditions and data quality."""
    t, rh = data.get("surface_temperature"), data.get("surface_rh")
    valid = t is not None and rh is not None
    crit = critical_rh(t, material) if valid else None
    fav = favorable(t, rh, material) if valid else None
    has_model = state["valid_hours"] > 0
    index = state["index"] if has_model else None
    total = state["valid_hours"] + state["missing_hours"]
    coverage = 100*state["valid_hours"]/total if total else 0
    # A conditional model result is not certification of an existing structure.
    exceeded = index > 3.0 if index is not None else None
    incomplete = not has_model or state["missing_hours"] > 0
    reasons = []
    if exceeded:
        reasons.append("index_above_criterion")
    if data.get("condensation"):
        reasons.append("saturation")
    if fav:
        reasons.append("above_critical_rh")
    elif valid:
        reasons.append("below_growth_conditions")
    else:
        reasons.append("surface_climate_missing")
    if incomplete:
        reasons.append("incomplete_series")
    if data.get("surface_source") == "estimated":
        reasons.append("surface_assumed")
    if exceeded:
        risk = "index_above_3"
    elif data.get("condensation"):
        risk = "condensation_or_frost"
    elif fav:
        risk = "growth_conditions"
    elif index is not None and index >= 1:
        risk = "modelled_growth"
    elif not valid or incomplete:
        risk = "incomplete"
    else:
        risk = "no_growth_conditions"
    return {"risk":risk, "reason_codes":reasons, "critical_rh":crit,
            "rh_margin":crit-rh if valid else None, "favorable":fav,
            "mold_index":index, "peak_mold_index":state["peak"] if has_model else None,
            "criterion_exceeded":exceeded,
            "criterion_assessable":bool(has_model and not incomplete and data.get("surface_source") == "measured"),
            "model_coverage":coverage, "model_start":state["start"],
            "valid_hours":state["valid_hours"], "missing_hours":state["missing_hours"],
            "model_statistics_hours":state["statistics_hours"],
            "model_history_hours":state["history_hours"],
            "model_live_hours":state["live_hours"],
            "material":material, "history_complete":not incomplete}

def prune(samples: dict[int, Sample], timestamp: float) -> None:
    end = slot(timestamp)
    for k in list(samples):
        if k < end - SLOTS * STEP or k > end:
            del samples[k]


def import_hourly(hourly: Mapping[str, Mapping[int, float]], required: list[str],
                  start: int, end: int, offset: float, measured: bool) -> dict[int, Sample]:
    """Convert complete coincident hourly means to approximate quarter-hour slots."""
    result = {}
    for stamp in range(start, end, 3600):
        if not all(stamp in hourly.get(k, {}) for k in required):
            continue
        data = climate({k: hourly[k][stamp] for k in required}, offset, measured)
        if (sample := sample_from(data, "statistics")) is not None:
            for t in range(stamp, min(stamp + 3600, end), STEP):
                result[t] = sample.copy()
    return result
