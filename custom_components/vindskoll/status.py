"""Operational status policy; published science stays in model.py."""
from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from .model import critical_rh, pressure, saturation_pressure, number

# These codes are actions, not a standardized mould-risk scale.
# Texts and advice live in translations/*.json.
STATUS_ICONS = {
    "urgent": "mdi:alert-octagon-outline",
    "investigate": "mdi:magnify-scan",
    "watch": "mdi:alert-outline",
    "incomplete": "mdi:help-circle-outline",
    "clear_scenario": "mdi:information-outline",
    "clear": "mdi:shield-check-outline",
}

# Practical limit, not from ASHRAE: below this recent coverage (%), gaps matter.
MIN_RECENT_COVERAGE = 95.0

TOLERANCE_KEYS = (
    "tolerance_attic_temperature",
    "tolerance_attic_humidity",
    "tolerance_surface_temperature",
)


def _crit_bounds(lo: float, hi: float, material: str) -> tuple[float, float]:
    """Extrema including polynomial stationary points and plateau discontinuity."""
    boundary = 20. if material in ("very_sensitive", "sensitive") else 7.
    candidates = [lo, hi]
    # Polynomial derivative: -0.00801T² + .32T - 3.13 = 0.
    radical = math.sqrt(.32**2 - 4*.00801*3.13)
    for t in ((.32-radical)/(2*.00801), (.32+radical)/(2*.00801), 0., boundary):
        if lo <= t <= hi and t <= boundary:
            candidates.append(t)
    if lo <= boundary < hi:
        candidates.append(math.nextafter(boundary, math.inf))
    bounds = [critical_rh(t, material) for t in candidates]
    return min(bounds), max(bounds)


def uncertainty_bounds(values: Mapping[str, float | None], measured: bool,
                       settings: Mapping[str, Any], material: str) -> dict[str, Any] | None:
    """Conservative interval propagation, not probabilistic confidence limits.

    The user must supply positive absolute error bounds from sensor specs.
    If no true surface sensor or estimates are unknown, no bounds are claimed.
    """
    if not measured:
        return None
    t, rh, ts = (values.get(k) for k in ("attic_temperature", "attic_humidity", "surface_temperature"))
    if t is None or rh is None or ts is None:
        return None
    dt, drh, dts = (number(settings.get(k)) for k in TOLERANCE_KEYS)
    if any(v is None or v <= 0 for v in (dt, drh, dts)):
        return None
    if not (-45 <= t-dt <= t+dt <= 60 and -45 <= ts-dts <= ts+dts <= 60):
        return None
    e_lo = pressure(t-dt, max(0., rh-drh))
    e_hi = pressure(t+dt, min(100., rh+drh))
    ts_lo, ts_hi = ts-dts, ts+dts
    rh_lo = min(100., 100 * e_lo / saturation_pressure(ts_hi))
    rh_hi = min(100., 100 * e_hi / saturation_pressure(ts_lo))
    crit_lo, crit_hi = _crit_bounds(ts_lo, ts_hi, material)
    margin_lo, margin_hi = crit_lo-rh_hi, crit_hi-rh_lo
    return {
        "rh_lower": rh_lo, "rh_upper": rh_hi,
        "margin_lower": margin_lo, "margin_upper": margin_hi,
        "possible_favorable": ts_hi > 0 and margin_lo < 0,
        "possible_saturation": e_hi >= saturation_pressure(ts_lo, ice=ts_lo < 0),
    }


def operational_status(data: Mapping[str, Any], bounds: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Priority-ordered monitoring actions, deliberately separate from VTT equations."""
    index, peak = data.get("mold_index"), data.get("peak_mold_index")
    valid_surface = data.get("surface_rh") is not None and data.get("surface_temperature") is not None
    # Old or few missing hours are shown in the attributes, but do not decide the status.
    recent = data.get("recent_coverage")
    significant_gaps = data.get("missing_hours", 0) > 0 and (recent is None or recent < MIN_RECENT_COVERAGE)
    incomplete = not valid_surface or index is None or significant_gaps
    scenario = data.get("surface_source") != "measured"
    reasons = []
    # Strong signals never hidden by a missing comparison sensor or incomplete history.
    if data.get("condensation") is True:
        reasons.append("saturation")
    if index is not None and index > 3.0:
        reasons.append("index_above_criterion")
    if reasons:
        code = "urgent"
    elif ((peak is not None and peak > 3.0) or (index is not None and index >= 1.0)):
        code = "investigate"
        if peak is not None and peak > 3.0:
            reasons.append("peak_above_criterion")
        if index is not None and index >= 1.0:
            reasons.append("index_at_least_1")
    elif data.get("favorable") is True or (bounds and (bounds["possible_favorable"] or bounds["possible_saturation"])):
        code = "watch"
        if data.get("favorable") is True:
            reasons.append("above_critical_rh")
        if bounds and bounds["possible_favorable"]:
            reasons.append("tolerance_allows_growth")
        if bounds and bounds["possible_saturation"]:
            reasons.append("tolerance_allows_saturation")
    elif incomplete:
        code = "incomplete"
        reasons.append("data_missing")
    elif scenario:
        code = "clear_scenario"
        reasons.append("clear_assumed_surface")
    else:
        code = "clear"
        reasons.append("clear_measured_surface")
    if incomplete and code != "incomplete":
        reasons.append("limited_basis")
    if scenario:
        reasons.append("surface_assumed")
    if bounds is None:
        reasons.append("uncertainty_unknown")
    if data.get("unavailable_inputs"):
        reasons.append("inputs_unavailable")
    if data.get("duplicate_inputs"):
        reasons.append("inputs_reused")
    return {"status": code, "status_reason_codes": reasons,
            "status_icon": STATUS_ICONS[code],
            "uncertainty_bounds": dict(bounds) if bounds is not None else None}
