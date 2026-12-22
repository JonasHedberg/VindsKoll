from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from .const import DOMAIN

KEYS = ("condensation", "favorable", "criterion_exceeded")


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(VindsKollBinary(entry.runtime_data, entry.entry_id, key) for key in KEYS)


class VindsKollBinary(CoordinatorEntity, BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator, entry_id, key):
        super().__init__(coordinator)
        self.key = key
        self._attr_unique_id = f"{entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)}, name="VindsKoll", manufacturer="VindsKoll", model="ASHRAE 160 / VTT")

    @property
    def is_on(self):
        data = self.coordinator.data
        value = data.get(self.key)
        # A non-exceedance is not reliable with missing hours; expose unavailable.
        if self.key == "criterion_exceeded" and value is False and data["missing_hours"] > 0:
            return None
        return value

    @property
    def available(self):
        return super().available and self.is_on is not None
