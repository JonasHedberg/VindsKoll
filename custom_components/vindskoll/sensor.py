"""HA output sensors for the published mould index and psychrometrics."""
from dataclasses import dataclass
from datetime import datetime, timezone
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from .const import DOMAIN


@dataclass(frozen=True)
class Definition:
    key: str
    name: str
    unit: str | None = None
    device_class: SensorDeviceClass | None = None
    digits: int = 1
    icon: str = "mdi:water-percent"
    measurement: bool = True


TEMP = SensorDeviceClass.TEMPERATURE
HUM = SensorDeviceClass.HUMIDITY
DEFINITIONS = [
    Definition("status", "Status", icon="mdi:shield-check-outline"),
    Definition("input_status", "Givarkontroll", icon="mdi:check-network-outline"),
    Definition("risk", "Riskbedömning", icon="mdi:shield-alert-outline"),
    Definition("mold_index", "Mögelindex VTT", digits=3, icon="mdi:chart-line"),
    Definition("peak_mold_index", "Högsta mögelindex VTT", digits=3, icon="mdi:chart-line"),
    Definition("critical_rh", "Kritisk RF VTT", "%", HUM, digits=2),
    Definition("rh_margin", "RF marginal till kritisk nivå", "%", digits=2),
    Definition("model_coverage", "Modellens datatäckning", "%"),
    Definition("surface_temperature", "Råspont temperatur", "°C", TEMP, icon="mdi:thermometer"),
    Definition("surface_rh", "Råspont luftfuktighet", "%", HUM),
    Definition("dew_margin", "Daggpunktsmarginal", "°C", icon="mdi:thermometer-alert"),
    Definition("moisture_excess", "Fukttillskott vind mot ute", "g/m³", digits=2),
    Definition("outdoor_rh_at_attic_temperature", "Uteluft vid vindens temperatur", "%"),
    Definition("indoor_rh_at_attic_temperature", "Bostadsluft vid vindens temperatur", "%"),
    Definition("history_status", "Historikimport", icon="mdi:database-clock-outline"),
]
for location, label in (("outdoor", "Utomhus"), ("attic", "Vind"), ("indoor", "Bostad")):
    DEFINITIONS += [
        Definition(f"{location}_absolute_humidity", f"{label} absolut luftfuktighet", "g/m³", digits=2),
        Definition(f"{location}_dew_point", f"{label} daggpunkt", "°C", TEMP, icon="mdi:thermometer-water"),
    ]
for days, label in ((1, "24 h"), (7, "7 dagar"), (30, "30 dagar")):
    DEFINITIONS += [
        Definition(f"coverage_{days}d", f"Datatäckning {label}", "%", icon="mdi:database-check-outline"),
        Definition(f"favorable_hours_{days}d", f"Timmar med tillväxtvillkor {label}", "h", digits=2, icon="mdi:timer-outline"),
        Definition(f"saturated_hours_{days}d", f"Vattenmättad yta {label}", "h", digits=2, icon="mdi:water-alert"),
    ]


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(VindsKollSensor(entry.runtime_data, entry.entry_id, d) for d in DEFINITIONS)


class VindsKollSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry_id, definition):
        super().__init__(coordinator)
        self.definition = definition
        self._attr_unique_id = f"{entry_id}_{definition.key}"
        self._attr_name = definition.name
        self._attr_icon = definition.icon
        self._attr_native_unit_of_measurement = definition.unit
        self._attr_device_class = definition.device_class
        if definition.unit is not None or definition.key in {"mold_index","peak_mold_index"}:
            self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)}, name="VindsKoll", manufacturer="VindsKoll", model="Kallvindsanalys")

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
            return {"källgivare": data["input_diagnostics"], "saknade_eller_inaktuella_givare": data["unavailable_inputs"]}
        if key == "status":
            return {
                "statuskod": data["status_code"],
                "orsaker": data["status_reasons"],
                "rekommendation": data["status_advice"],
                "mögelindex_vtt": data.get("mold_index"),
                "högsta_mögelindex_vtt": data.get("peak_mold_index"),
                "kritiskt_rf": data.get("critical_rh"),
                "råspont_rf": data.get("surface_rh"),
                "rf_marginal_procentenheter": data.get("rh_margin"),
                "dagg_frost_marginal_c": data.get("dew_margin"),
                "timmar_med_tillväxtvillkor_7d": data["favorable_hours_7d"],
                "timmar_med_tillväxtvillkor_30d": data["favorable_hours_30d"],
                "datatäckning_modell": data["model_coverage"],
                "giltiga_modelltimmar": data["valid_hours"],
                "saknade_modelltimmar": data["missing_hours"],
                "råspont_temperaturkälla": data["surface_source"],
                "råspont_offset_c": data["surface_offset"],
                "materialklass": data["material"],
                "toleransintervall": data["uncertainty_bounds"],
                "saknade_eller_inaktuella_givare": data["unavailable_inputs"],
                "modell": "ASHRAE 160 / VTT; status är vägledande åtgärdsregel",
            }
        if key in {"risk", "mold_index", "peak_mold_index"}:
            start = data.get("model_start")
            return {
                "orsaker": data["reasons"],
                "modell": "ASHRAE 160, VTT/Ojanen, timsteg",
                "materialklass": data["material"],
                "k3": 0.1,
                "modellstart_utc": datetime.fromtimestamp(start, timezone.utc).isoformat() if start is not None else None,
                "initialt_index": 0,
                "giltiga_timmar": data["valid_hours"],
                "saknade_timmar": data["missing_hours"],
                "datatäckning": round(data["model_coverage"], 2),
                "timmedel_importerade_timmar": data["model_statistics_hours"],
                "tillståndshistorik_timmar": data["model_history_hours"],
                "egna_mätningar_timmar": data["model_live_hours"],
                "råspont_temperaturkälla": data["surface_source"],
                "råspont_offset_c": data["surface_offset"],
                "råspont_antagen": data["surface_source"] != "mätt",
                "återanvända_givare": data["duplicate_inputs"],
                "saknade_eller_inaktuella_givare": data["unavailable_inputs"],
                "historikimport": data["history_status"],
                "kriterium": "M > 3 överskrider dimensioneringskriteriet, ingen besiktningsdiagnos",
            }
        if key in {"surface_temperature", "surface_rh", "dew_margin", "critical_rh", "rh_margin"}:
            return {"temperaturkälla": data["surface_source"], "offset_c": data["surface_offset"]}
        if any(key.endswith(f"_{d}d") for d in (1, 7, 30)):
            suffix = key.rsplit("_", 1)[-1]
            return {
                "datatäckning": round(data["coverage_" + suffix], 1),
                "observerade_timmar": data["observed_hours_" + suffix],
                "timmedel_importerade_timmar": data["estimated_history_hours_" + suffix],
                "tillståndshistorik_timmar": data["raw_history_hours_" + suffix],
                "egna_mätningar_timmar": data["live_hours_" + suffix],
            }
        return None
