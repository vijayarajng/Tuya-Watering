"""Duration and interval settings.

Writing these numbers updates the controller only. The device is written when a
run actually starts.
"""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_DURATION,
    CONF_INTERVAL,
    MAX_DURATION,
    MAX_INTERVAL,
    MIN_DURATION,
    MIN_INTERVAL,
)
from .controller import WateringController
from .entity import TuyaWateringEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the duration and interval settings."""
    controller = hass.data["tuya_watering"][entry.entry_id]
    async_add_entities(
        [
            WateringSettingNumber(
                controller,
                key="duration",
                option=CONF_DURATION,
                native_min=MIN_DURATION,
                native_max=MAX_DURATION,
                native_unit=UnitOfTime.SECONDS,
            ),
            WateringSettingNumber(
                controller,
                key="interval",
                option=CONF_INTERVAL,
                native_min=MIN_INTERVAL,
                native_max=MAX_INTERVAL,
                native_unit=UnitOfTime.HOURS,
            ),
        ]
    )


class WateringSettingNumber(TuyaWateringEntity, NumberEntity):
    """A schedule setting stored on the config entry."""

    _attr_device_class = NumberDeviceClass.DURATION
    _attr_mode = NumberMode.BOX
    _attr_native_step = 1

    def __init__(
        self,
        controller: WateringController,
        *,
        key: str,
        option: str,
        native_min: int,
        native_max: int,
        native_unit: str,
    ) -> None:
        """Initialize the setting."""
        self._option = option
        self._attr_translation_key = key
        self._attr_native_min_value = native_min
        self._attr_native_max_value = native_max
        self._attr_native_unit_of_measurement = native_unit
        super().__init__(controller, key)

    @property
    def native_value(self) -> int:
        """Return the stored setting."""
        if self._option == CONF_DURATION:
            return self.controller.duration
        return self.controller.interval_hours

    async def async_set_native_value(self, value: float) -> None:
        """Store the setting and reschedule. This does not write the device."""
        options = {**self.controller.entry.options, self._option: int(value)}
        self.hass.config_entries.async_update_entry(self.controller.entry, options=options)
