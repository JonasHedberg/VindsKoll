"""Select existing sensors in the UI."""
from __future__ import annotations
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from .const import DOMAIN, DEFAULT_OFFSET, DEFAULT_MAX_AGE
from .model import KEYS, MATERIALS, sensor_role_errors


TEMPERATURE_SELECTOR = selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
HUMIDITY_SELECTOR = selector.EntitySelectorConfig(domain="sensor", device_class="humidity")


def schema():
    fields = {vol.Required(key): selector.EntitySelector(
        TEMPERATURE_SELECTOR if key.endswith("temperature") else HUMIDITY_SELECTOR) for key in KEYS}
    fields[vol.Optional("surface_temperature")] = selector.EntitySelector(TEMPERATURE_SELECTOR)
    fields[vol.Required("surface_offset", default=DEFAULT_OFFSET)] = selector.NumberSelector(
        selector.NumberSelectorConfig(min=0, max=15, step=0.5, mode=selector.NumberSelectorMode.BOX, unit_of_measurement="°C"))
    fields[vol.Required("max_age", default=DEFAULT_MAX_AGE)] = selector.NumberSelector(
        selector.NumberSelectorConfig(min=1, max=168, step=1, mode=selector.NumberSelectorMode.BOX, unit_of_measurement="h"))
    fields[vol.Required("material", default="very_sensitive")] = selector.SelectSelector(
        selector.SelectSelectorConfig(options=list(MATERIALS), translation_key="material",
                                      mode=selector.SelectSelectorMode.DROPDOWN))
    # Optional manufacturer-specified absolute tolerances, no invented defaults.
    for key, maximum, unit in (
        ("tolerance_attic_temperature", 5, "°C"),
        ("tolerance_attic_humidity", 20, "%"),
        ("tolerance_surface_temperature", 5, "°C"),
    ):
        fields[vol.Optional(key, default=0)] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=maximum, step=0.1,
                                         mode=selector.NumberSelectorMode.BOX, unit_of_measurement=unit))
    return vol.Schema(fields)


def identity(data):
    return f"{data['attic_temperature']}:{data['attic_humidity']}"


def field_errors(hass, data):
    """Reuse is allowed; incompatible measurement roles are not."""
    units = {}
    for key in list(KEYS) + (["surface_temperature"] if data.get("surface_temperature") else []):
        entity_id = data[key]
        state = hass.states.get(entity_id)
        units[entity_id] = state.attributes.get("unit_of_measurement") if state else None
    return sensor_role_errors(data, units)


class VindsKollConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            errors = field_errors(self.hass, user_input)
            if not errors:
                await self.async_set_unique_id(identity(user_input))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="VindsKoll", data=user_input)
        return self.async_show_form(
            step_id="user", data_schema=self.add_suggested_values_to_schema(schema(), user_input or {}), errors=errors)

    async def async_step_reconfigure(self, user_input=None):
        entry = self._get_reconfigure_entry()
        errors = {}
        if user_input is not None:
            errors = field_errors(self.hass, user_input)
            if not errors and any(x.entry_id != entry.entry_id and x.unique_id == identity(user_input)
                     for x in self._async_current_entries()):
                return self.async_abort(reason="already_configured")
            if not errors:
                return self.async_update_reload_and_abort(entry, data=user_input, unique_id=identity(user_input))
        return self.async_show_form(
            step_id="reconfigure", errors=errors,
            data_schema=self.add_suggested_values_to_schema(schema(), user_input or dict(entry.data)),
        )
