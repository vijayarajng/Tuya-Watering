"""Estimated watering-state sensor."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .controller import WateringController
from .entity import TuyaWateringEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the estimated running sensor."""
    async_add_entities([WateringBinarySensor(hass.data["tuya_watering"][entry.entry_id])])


class WateringBinarySensor(TuyaWateringEntity, BinarySensorEntity):
    """On for the configured duration after a successful request.

    This follows the write, not a pump-state datapoint. The device has none.
    """

    _attr_translation_key = "watering"
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, controller: WateringController) -> None:
        """Initialize the sensor."""
        super().__init__(controller, "watering")

    @property
    def is_on(self) -> bool:
        """Return the estimated run window."""
        return self.controller.running
