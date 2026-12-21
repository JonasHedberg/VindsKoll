"""Operational status policy; published science stays in model.py."""
from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from .model import critical_rh, pressure, saturation_pressure, number

# These labels are actions, not a standardized mould-risk scale.
STATUS_LABELS = {
    "urgent": "Kontrollera snarast",
    "investigate": "Utred",
    "watch": "Bevaka",
    "incomplete": "Otillräckliga data",
    "clear_scenario": "Inga signaler (scenario)",
    "clear": "Inga signaler",
}
STATUS_ICONS = {
    "urgent": "mdi:alert-octagon-outline",
    "investigate": "mdi:magnify-scan",
    "watch": "mdi:alert-outline",
    "incomplete": "mdi:help-circle-outline",
    "clear_scenario": "mdi:information-outline",
    "clear": "mdi:shield-check-outline",
}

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
    incomplete = not valid_surface or index is None or data.get("missing_hours", 0) > 0
    scenario = data.get("surface_source") != "mätt"
    reasons = []
    # Strong signals never hidden by a missing comparison sensor or incomplete history.
    if data.get("condensation") is True:
        reasons.append("Beräknad mättnad vid ytan: kondens eller frost möjlig.")
    if index is not None and index > 3.0:
        reasons.append("Aktuellt modellindex överskrider ASHRAE 160-kriteriet M > 3.")
    if reasons:
        code = "urgent"
        advice = "Kontrollera råsponten snarast; vid fukt eller återkommande signaler, utred orsaken."
    elif ((peak is not None and peak > 3.0) or (index is not None and index >= 1.0)):
        code = "investigate"
        if peak is not None and peak > 3.0:
            reasons.append("Tidigare simulerat index över 3; sjunkande index utesluter inte kvarvarande påväxt.")
        if index is not None and index >= 1.0:
            reasons.append("Aktuellt modellindex har nått minst 1, modellens första mikroskopiska nivå.")
        advice = "Inspektera ytorna och följ upp fuktkällor, mätgivare och modellens antaganden."
    elif data.get("favorable") is True or (bounds and (bounds["possible_favorable"] or bounds["possible_saturation"])):
        code = "watch"
        if data.get("favorable") is True:
            reasons.append("Aktuell yt-RF är över den temperaturberoende kritiska RF-nivån.")
        if bounds and bounds["possible_favorable"]:
            reasons.append("Angivna givartoleranser medger tillväxtvillkor.")
        if bounds and bounds["possible_saturation"]:
            reasons.append("Angivna givartoleranser medger kondens eller frost.")
        advice = "Följ index, timmar med tillväxtvillkor och mätvärden; kontrollera kallaste råspont vid återkommande signal."
    elif incomplete:
        code = "incomplete"
        reasons.append("Aktuell ytfukt eller en fullständig modellerad tidsserie saknas.")
        advice = "Kontrollera givarkontroll, historik och modellstart; bygg vidare på användbara data."
    elif scenario:
        code = "clear_scenario"
        reasons.append("Inga riskhöjande signaler i det antagna ytklimatet just nu.")
        advice = "Fortsätt mäta; använd en separat ytgivare för bättre bedömning."
    else:
        code = "clear"
        reasons.append("Ingen av de valda varningssignalerna indikeras i aktuella punktvärden och modellerad tidsserie.")
        advice = "Fortsätt följa utvecklingen och inspektera vinden regelbundet."
    if incomplete and code != "incomplete":
        reasons.append("Bedömningen har begränsad historik eller saknat ytklimat.")
    if scenario:
        reasons.append("Yttemperaturen är ett scenario, inte uppmätt på råsponten.")
    if bounds is None:
        reasons.append("Mätosäkerhet är inte beräknad; små marginaler måste tolkas försiktigt.")
    if data.get("unavailable_inputs"):
        reasons.append("En eller flera källgivare saknas; se Givarkontroll. Utomhus/bostad jämförs separat.")
    if data.get("duplicate_inputs"):
        reasons.append("Källgivare har återanvänts; jämförelser kan sakna oberoende mätpunkter.")
    return {"status": STATUS_LABELS[code], "status_code": code, "status_reasons": reasons,
            "status_advice": advice, "status_icon": STATUS_ICONS[code],
            "uncertainty_bounds": dict(bounds) if bounds is not None else None}
