"""Duration and interval settings.

Writing these numbers updates the controller only. The device is written when a
run actually starts.
"""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_DURATION,
    CONF_INTERVAL,
    CONF_LOWER_LIMIT,
    CONF_SETTLE_MINUTES,
    CONF_UPPER_LIMIT,
    DEFAULT_DURATION,
    DEFAULT_INTERVAL,
    DEFAULT_LOWER_LIMIT,
    DEFAULT_SETTLE_MINUTES,
    DEFAULT_UPPER_LIMIT,
    MAX_DURATION,
    MAX_INTERVAL,
    MAX_LIMIT,
    MAX_SETTLE_MINUTES,
    MIN_DURATION,
    MIN_INTERVAL,
    MIN_LIMIT,
    MIN_SETTLE_MINUTES,
    DOMAIN,
)
from .controller import WateringController
from .entity import TuyaWateringEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the duration and interval settings."""
    controller = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            WateringSettingNumber(
                controller,
                key="duration",
                option=CONF_DURATION,
                native_min=MIN_DURATION,
                native_max=MAX_DURATION,
                native_unit=UnitOfTime.SECONDS,
                default=DEFAULT_DURATION,
                device_class=NumberDeviceClass.DURATION,
            ),
            WateringSettingNumber(
                controller,
                key="interval",
                option=CONF_INTERVAL,
                native_min=MIN_INTERVAL,
                native_max=MAX_INTERVAL,
                native_unit=UnitOfTime.HOURS,
                default=DEFAULT_INTERVAL,
                device_class=NumberDeviceClass.DURATION,
            ),
            WateringSettingNumber(
                controller,
                key="lower_limit",
                option=CONF_LOWER_LIMIT,
                native_min=MIN_LIMIT,
                native_max=MAX_LIMIT,
                native_unit=PERCENTAGE,
                default=DEFAULT_LOWER_LIMIT,
                device_class=None,
            ),
            WateringSettingNumber(
                controller,
                key="upper_limit",
                option=CONF_UPPER_LIMIT,
                native_min=MIN_LIMIT,
                native_max=MAX_LIMIT,
                native_unit=PERCENTAGE,
                default=DEFAULT_UPPER_LIMIT,
                device_class=None,
            ),
            WateringSettingNumber(
                controller,
                key="settle_minutes",
                option=CONF_SETTLE_MINUTES,
                native_min=MIN_SETTLE_MINUTES,
                native_max=MAX_SETTLE_MINUTES,
                native_unit=UnitOfTime.MINUTES,
                default=DEFAULT_SETTLE_MINUTES,
                device_class=NumberDeviceClass.DURATION,
            ),
        ]
    )


class WateringSettingNumber(TuyaWateringEntity, NumberEntity):
    """A schedule setting stored on the config entry."""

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
        default: int,
        device_class: NumberDeviceClass | None,
    ) -> None:
        """Initialize the setting."""
        self._option = option
        self._default = default
        self._attr_translation_key = key
        self._attr_device_class = device_class
        self._attr_native_min_value = native_min
        self._attr_native_max_value = native_max
        self._attr_native_unit_of_measurement = native_unit
        super().__init__(controller, key)

    @property
    def native_value(self) -> int:
        """Return the stored setting."""
        return int(self.controller.entry.options.get(self._option, self._default))

    async def async_set_native_value(self, value: float) -> None:
        """Store the setting and reschedule. This does not write the device."""
        options = {**self.controller.entry.options, self._option: int(value)}
        self.hass.config_entries.async_update_entry(self.controller.entry, options=options)
