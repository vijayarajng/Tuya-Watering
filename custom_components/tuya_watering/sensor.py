"""Schedule sensors."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import UnitOfTime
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
    """Add next-run and last-run sensors."""
    controller = hass.data["tuya_watering"][entry.entry_id]
    async_add_entities(
        [
            NextWateringSensor(controller),
            LastWateredSensor(controller),
            WateringRemainingSensor(controller),
        ]
    )


class NextWateringSensor(TuyaWateringEntity, SensorEntity):
    """When the next automatic run will be requested."""

    _attr_translation_key = "next_watering"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, controller: WateringController) -> None:
        """Initialize the sensor."""
        super().__init__(controller, "next_watering")

    @property
    def native_value(self) -> datetime | None:
        """Return the next run instant."""
        return self.controller.next_run


class LastWateredSensor(TuyaWateringEntity, SensorEntity):
    """When a watering request was last sent."""

    _attr_translation_key = "last_watered"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:history"

    def __init__(self, controller: WateringController) -> None:
        """Initialize the sensor."""
        super().__init__(controller, "last_watered")

    @property
    def native_value(self) -> datetime | None:
        """Return the last successful request, if one has been sent."""
        return self.controller.last_run


class WateringRemainingSensor(TuyaWateringEntity, SensorEntity):
    """Seconds left in the current watering run."""

    _attr_translation_key = "watering_remaining"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_suggested_display_precision = 0
    _attr_icon = "mdi:timer-sand"

    def __init__(self, controller: WateringController) -> None:
        """Initialize the sensor."""
        super().__init__(controller, "watering_remaining")

    @property
    def native_value(self) -> int | None:
        """Return the seconds left, or None when no run is in progress."""
        return self.controller.watering_remaining
