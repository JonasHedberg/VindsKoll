"""Periodic local evaluation, persistence, and best effort history import."""
from __future__ import annotations

import hashlib
import json
import logging
from bisect import bisect_right
from datetime import datetime, timedelta, timezone

from homeassistant.helpers.storage import Store
from homeassistant.helpers.translation import async_get_translations
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import DOMAIN, DEFAULT_OFFSET, DEFAULT_MAX_AGE
from .status import operational_status, uncertainty_bounds, TOLERANCE_KEYS
from .model import (
    DAYS, STEP, KEYS, TEMPERATURE_KEYS, MODEL_VERSION, INITIAL_HISTORY_DAYS,
    advance_model, fresh_model, MATERIALS,
    assess, climate, import_hourly, normalize, prune, recent_coverage, sample_from, slot, summarize,
)

_LOGGER = logging.getLogger(__name__)

HISTORY_STATES = ("statistics_and_states", "statistics", "states", "nothing_new",
                  "recorder_missing", "failed")


def history_state(statistics, states):
    """Combine the outcome of the two recorder sources into one state."""
    if statistics == states == "unavailable":
        return "failed"
    return {(True, True): "statistics_and_states", (True, False): "statistics",
            (False, True): "states", (False, False): "nothing_new"}[
                (statistics == "imported", states == "imported")]


class VindsKollCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=timedelta(minutes=5))
        self.config = dict(entry.data)
        self.offset = float(self.config.get("surface_offset", DEFAULT_OFFSET))
        self.max_age = float(self.config.get("max_age", DEFAULT_MAX_AGE)) * 3600
        self.measured = bool(self.config.get("surface_temperature")) and self.config.get("surface_temperature") != self.config["attic_temperature"]
        self.material = self.config.get("material", "very_sensitive")
        if self.material not in MATERIALS:
            self.material = "very_sensitive"
        self.model = fresh_model()
        self.keys = list(KEYS) + (["surface_temperature"] if self.measured else [])
        self.model_keys = ["attic_temperature", "attic_humidity"] + (["surface_temperature"] if self.measured else [])
        signature = {"model": MODEL_VERSION, "config": {k:v for k,v in self.config.items() if k not in TOLERANCE_KEYS}}
        self.signature = hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.samples = {}
        self.history_status = "nothing_new"
        self.history_details = {}

    def _storage_payload(self):
        return {"signature": self.signature, "samples": {str(k): v for k, v in self.samples.items()}, "model": self.model}

    async def async_save(self):
        await self.store.async_save(self._storage_payload())

    def _valid_sample(self, value):
        try:
            return (len(value) == 3 and isinstance(value[0], (float, int))
                    and isinstance(value[1], (float, int)) and -80 <= value[0] <= 80
                    and 0 <= value[1] <= 100 and value[2] in {"live", "statistics", "history"})
        except (TypeError, IndexError, KeyError):
            return False

    async def async_initialize(self):
        saved = await self.store.async_load()
        if isinstance(saved, dict) and saved.get("signature") == self.signature:
            if isinstance(saved.get("model"), dict) and fresh_model().keys() <= saved["model"].keys():
                self.model = saved["model"]
            for k, v in saved.get("samples", {}).items():
                try:
                    stamp = int(k)
                except (ValueError, TypeError):
                    continue
                if stamp % STEP == 0 and self._valid_sample(v):
                    self.samples[stamp] = v
        now = dt_util.utcnow()
        prune(self.samples, now.timestamp())
        if "recorder" not in self.hass.config.components:
            self.history_status = "recorder_missing"
            return
        try:
            from homeassistant.components.recorder import get_instance
            imported, details = await get_instance(self.hass).async_add_executor_job(
                self._import_history, now, set(self.samples))
            for stamp, value in imported.items():
                self.samples.setdefault(stamp, value)
            self.history_details = details
            self.history_status = history_state(**details)
        except Exception as exc:  # Recorder APIs may differ by HA release.
            self.history_status = "failed"
            _LOGGER.warning("Could not import history: %s", exc)
        advance_model(self.model, self.samples, now.timestamp(), self.material)
        prune(self.samples, now.timestamp())

    def _import_history(self, now, existing):
        """Read in recorder executor; cap requests, do not invent missing history."""
        result = {}
        details = {"statistics": "no_match", "states": "nothing_new"}
        end_hour = int(now.timestamp() // 3600) * 3600
        days = INITIAL_HISTORY_DAYS if self.model["next_hour"] is None else DAYS
        if self.model["next_hour"] is not None:
            days = min(INITIAL_HISTORY_DAYS, max(days, (end_hour - self.model["next_hour"])//86400 + 1))
        start_hour = end_hour - days * 86400
        start_dt = datetime.fromtimestamp(start_hour, timezone.utc)
        end_dt = datetime.fromtimestamp(end_hour, timezone.utc)
        mapping = {k: self.config[k] for k in self.model_keys}
        if end_hour > start_hour:
            try:
                from homeassistant.components.recorder.statistics import statistics_during_period
                rows = statistics_during_period(
                    self.hass, start_dt, end_dt, set(mapping.values()), "hour",
                    {"temperature": "°C"}, {"mean"})
                hourly = {}
                for key, eid in mapping.items():
                    hourly[key] = {}
                    for row in rows.get(eid, []):
                        value = normalize(row.get("mean"), "°C" if key in TEMPERATURE_KEYS else "%", key in TEMPERATURE_KEYS)
                        timestamp = row.get("start")
                        if isinstance(timestamp, datetime):
                            timestamp = timestamp.timestamp()
                        if value is not None and isinstance(timestamp, (float, int)):
                            hourly[key][int(timestamp)] = value
                result = import_hourly(hourly, self.model_keys, start_hour, end_hour,
                                       self.offset, self.measured)
                if result:
                    details["statistics"] = "imported"
            except Exception as exc:
                _LOGGER.debug("Hourly statistics: %s", exc)
                details["statistics"] = "unavailable"
        # Prefer actual quarter-hour snapshots in the recent window over hourly averages.
        # Limit the fallback query to 7 days, not the entire database.
        raw_start = slot(now.timestamp()) - 7 * 86400
        raw_end = slot(now.timestamp())
        missing = [k for k in range(raw_start, raw_end, STEP) if k not in existing]
        if missing:
            try:
                from homeassistant.components.recorder.history import get_significant_states
                begin = datetime.fromtimestamp(raw_start, timezone.utc)
                end = datetime.fromtimestamp(raw_end, timezone.utc)
                rows = get_significant_states(
                    self.hass, begin, end, list(set(mapping.values())), None,
                    include_start_time_state=False, significant_changes_only=False,
                    minimal_response=False, no_attributes=False)
                series = {}
                for key, eid in mapping.items():
                    points = []
                    for state in rows.get(eid, []):
                        timestamp = state.last_updated.timestamp()
                        value = normalize(state.state, state.attributes.get("unit_of_measurement"), key in TEMPERATURE_KEYS)
                        points.append((timestamp, value))
                    points.sort(key=lambda x: x[0])
                    series[key] = ([x[0] for x in points], [x[1] for x in points])
                raw_count = 0
                for stamp in missing:
                    values = {}
                    for key, (times, vals) in series.items():
                        pos = bisect_right(times, stamp) - 1
                        if pos >= 0 and stamp - times[pos] <= self.max_age:
                            values[key] = vals[pos]
                    if (sample := sample_from(climate(values, self.offset, self.measured), "history")) is not None:
                        result[stamp] = sample
                        raw_count += 1
                if raw_count:
                    details["states"] = "imported"
            except Exception as exc:
                _LOGGER.debug("State history: %s", exc)
                details["states"] = "unavailable"
        return result, details

    def _read_live(self, now):
        values, unavailable, diagnostics = {}, [], {}
        for key in self.keys:
            entity_id = self.config[key]
            state = self.hass.states.get(entity_id)
            value = None
            check = "missing"
            age = None
            unit = None
            if state is not None:
                last = getattr(state, "last_reported", None) or state.last_updated
                age = (now - last).total_seconds()
                unit = state.attributes.get("unit_of_measurement")
                if state.state in ("unknown", "unavailable"):
                    check = "unavailable"
                elif age > self.max_age:
                    check = "too_old"
                else:
                    value = normalize(state.state, unit, key in TEMPERATURE_KEYS)
                    check = "ok" if value is not None else "invalid"
            values[key] = value
            diagnostics[key] = {"entity_id": entity_id, "state": state.state if state else None,
                                "unit": unit, "age_h": round(age/3600,2) if age is not None else None,
                                "check": check}
            if value is None:
                unavailable.append(entity_id)
        return values, unavailable, diagnostics

    async def _async_add_texts(self, data):
        """Add explanations in the system language; codes stay language neutral."""
        prefix = f"component.{DOMAIN}.common."
        texts = await async_get_translations(self.hass, self.hass.config.language, "common", {DOMAIN})

        def text(key):
            return texts.get(prefix + key, key)

        data["reasons"] = [text(f"reason_{code}") for code in data["reason_codes"]]
        data["status_reasons"] = [text(f"reason_{code}") for code in data["status_reason_codes"]]
        data["status_advice"] = text(f"advice_{data['status']}")
        data["criterion"] = text("criterion")
        for item in data["input_diagnostics"].values():
            item["description"] = text(f"check_{item['check']}")

    async def _async_update_data(self):
        now = dt_util.utcnow()
        stamp = slot(now.timestamp())
        values, unavailable, diagnostics = self._read_live(now)
        data = climate(values, self.offset, self.measured)
        sample = sample_from(data, "live")
        # At most one observation per slot. If first measurement is invalid,
        # later valid reading can fill it; no fill-forward across missing slots.
        if sample is not None and (stamp not in self.samples or self.samples[stamp][2] != "live"):
            self.samples[stamp] = sample
        advance_model(self.model, self.samples, now.timestamp(), self.material)
        prune(self.samples, now.timestamp())
        summary = {days: summarize(self.samples, now.timestamp(), days, self.material) for days in (1, 7, 30)}
        data["recent_coverage"] = recent_coverage(self.samples, now.timestamp(), self.model["start"])
        data.update(assess(data, self.model, summary, self.material))
        for days, metrics in summary.items():
            for key, value in metrics.items():
                data[f"{key}_{days}d"] = value
        data["unavailable_inputs"] = unavailable
        data["history_status"] = self.history_status
        data["history_details"] = self.history_details
        data["last_evaluation"] = now.isoformat()
        data["surface_offset"] = None if self.measured else self.offset
        data["duplicate_inputs"] = len(set(self.config[k] for k in KEYS)) != len(KEYS)
        data["input_diagnostics"] = diagnostics
        data["input_status"] = "deviation" if unavailable else "ok"
        bounds = uncertainty_bounds(values, self.measured, self.config, self.material)
        data.update(operational_status(data, bounds))
        await self._async_add_texts(data)
        self.store.async_delay_save(self._storage_payload, 30)
        return data
