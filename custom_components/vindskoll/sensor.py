"""HA output sensors for the published mould index and psychrometrics."""
from dataclasses import dataclass
from datetime import datetime, timezone
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from .const import DOMAIN
from .coordinator import HISTORY_STATES
from .model import RISKS
from .status import STATUS_ICONS


@dataclass(frozen=True)
class Definition:
    key: str
    unit: str | None = None
    device_class: SensorDeviceClass | None = None
    digits: int = 1
    icon: str = "mdi:water-percent"
    options: tuple[str, ...] | None = None


# Names, states and attribute names live in translations/*.json.
MODEL_NAME = "ASHRAE 160 / VTT"
TEMP = SensorDeviceClass.TEMPERATURE
HUM = SensorDeviceClass.HUMIDITY
DEFINITIONS = [
    Definition("status", icon="mdi:shield-check-outline", options=tuple(STATUS_ICONS)),
    Definition("input_status", icon="mdi:check-network-outline", options=("ok", "deviation")),
    Definition("risk", icon="mdi:shield-alert-outline", options=RISKS),
    Definition("mold_index", digits=3, icon="mdi:chart-line"),
    Definition("peak_mold_index", digits=3, icon="mdi:chart-line"),
    Definition("critical_rh", "%", HUM, digits=2),
    Definition("rh_margin", "%", digits=2),
    Definition("model_coverage", "%"),
    Definition("surface_temperature", "°C", TEMP, icon="mdi:thermometer"),
    Definition("surface_rh", "%", HUM),
    Definition("dew_margin", "°C", icon="mdi:thermometer-alert"),
    Definition("moisture_excess", "g/m³", digits=2),
    Definition("outdoor_rh_at_attic_temperature", "%"),
    Definition("indoor_rh_at_attic_temperature", "%"),
    Definition("history_status", icon="mdi:database-clock-outline", options=HISTORY_STATES),
]
for location in ("outdoor", "attic", "indoor"):
    DEFINITIONS += [
        Definition(f"{location}_absolute_humidity", "g/m³", digits=2),
        Definition(f"{location}_dew_point", "°C", TEMP, icon="mdi:thermometer-water"),
    ]
for days in (1, 7, 30):
    DEFINITIONS += [
        Definition(f"coverage_{days}d", "%", icon="mdi:database-check-outline"),
        Definition(f"favorable_hours_{days}d", "h", digits=2, icon="mdi:timer-outline"),
        Definition(f"saturated_hours_{days}d", "h", digits=2, icon="mdi:water-alert"),
    ]


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(VindsKollSensor(entry.runtime_data, entry.entry_id, d) for d in DEFINITIONS)


class VindsKollSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry_id, definition):
        super().__init__(coordinator)
        self.definition = definition
        self._attr_unique_id = f"{entry_id}_{definition.key}"
        self._attr_translation_key = definition.key
        self._attr_icon = definition.icon
        self._attr_native_unit_of_measurement = definition.unit
        self._attr_device_class = definition.device_class
        if definition.options:
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = list(definition.options)
        if definition.unit is not None or definition.key in {"mold_index","peak_mold_index"}:
            self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)}, name="VindsKoll", manufacturer="VindsKoll", model=MODEL_NAME)

    @property
    def icon(self):
        if self.definition.key == "status":
            return self.coordinator.data.get("status_icon", self._attr_icon)
        return self._attr_icon

    @property
    def native_value(self):
        value = self.coordinator.data.get(self.definition.key)
        return round(value, self.definition.digits) if isinstance(value, (int, float)) else value

    @property
    def available(self):
        data = self.coordinator.data
        key = self.definition.key
        if key.startswith(("favorable_hours_", "saturated_hours_")):
            suffix = key.rsplit("_", 1)[-1]
            if not data.get("observed_hours_" + suffix):
                return False
        return super().available and data.get(key) is not None

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data
        key = self.definition.key
        if key == "input_status":
            return {"inputs": data["input_diagnostics"], "deviation_count": len(data["unavailable_inputs"]),
                    "unavailable_inputs": data["unavailable_inputs"]}
        if key == "history_status":
            details = data["history_details"]
            return {"statistics_import": details.get("statistics"), "states_import": details.get("states")}
        if key == "status":
            return {
                "recommendation": data["status_advice"],
                "reasons": data["status_reasons"],
                "reason_codes": data["status_reason_codes"],
                "mold_index": data.get("mold_index"),
                "peak_mold_index": data.get("peak_mold_index"),
                "critical_rh": data.get("critical_rh"),
                "surface_rh": data.get("surface_rh"),
                "rh_margin": data.get("rh_margin"),
                "dew_margin": data.get("dew_margin"),
                "favorable_hours_7d": data["favorable_hours_7d"],
                "favorable_hours_30d": data["favorable_hours_30d"],
                "model_coverage": data["model_coverage"],
                "valid_hours": data["valid_hours"],
                "missing_hours": data["missing_hours"],
                "surface_source": data["surface_source"],
                "surface_offset": data["surface_offset"],
                "material": data["material"],
                "uncertainty_bounds": data["uncertainty_bounds"],
                "unavailable_inputs": data["unavailable_inputs"],
                "model": MODEL_NAME,
            }
        if key in {"risk", "mold_index", "peak_mold_index"}:
            start = data.get("model_start")
            return {
                "reasons": data["reasons"],
                "reason_codes": data["reason_codes"],
                "model": MODEL_NAME,
                "material": data["material"],
                "k3": 0.1,
                "model_start_utc": datetime.fromtimestamp(start, timezone.utc).isoformat() if start is not None else None,
                "initial_index": 0,
                "valid_hours": data["valid_hours"],
                "missing_hours": data["missing_hours"],
                "model_coverage": round(data["model_coverage"], 2),
                "statistics_hours": data["model_statistics_hours"],
                "state_history_hours": data["model_history_hours"],
                "live_hours": data["model_live_hours"],
                "surface_source": data["surface_source"],
                "surface_offset": data["surface_offset"],
                "reused_inputs": data["duplicate_inputs"],
                "unavailable_inputs": data["unavailable_inputs"],
                "history_status": data["history_status"],
                "criterion": data["criterion"],
            }
        if key in {"surface_temperature", "surface_rh", "dew_margin", "critical_rh", "rh_margin"}:
            return {"surface_source": data["surface_source"], "surface_offset": data["surface_offset"]}
        if any(key.endswith(f"_{d}d") for d in (1, 7, 30)):
            suffix = key.rsplit("_", 1)[-1]
            return {
                "coverage": round(data["coverage_" + suffix], 1),
                "observed_hours": data["observed_hours_" + suffix],
                "statistics_hours": data["estimated_history_hours_" + suffix],
                "state_history_hours": data["raw_history_hours_" + suffix],
                "live_hours": data["live_hours_" + suffix],
            }
        return None
