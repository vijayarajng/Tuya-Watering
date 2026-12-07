"""Toggle for whether a manual run postpones the next automatic run."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_RESET_ON_MANUAL, DOMAIN
from .controller import WateringController
from .entity import TuyaWateringEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the schedule-reset switch."""
    async_add_entities([ResetOnManualSwitch(hass.data[DOMAIN][entry.entry_id])])


class ResetOnManualSwitch(TuyaWateringEntity, SwitchEntity):
    """Choose what a manual run does to the next automatic run."""

    _attr_translation_key = "reset_on_manual"
    _attr_icon = "mdi:calendar-refresh"

    def __init__(self, controller: WateringController) -> None:
        """Initialize the switch."""
        super().__init__(controller, "reset_on_manual")

    @property
    def is_on(self) -> bool:
        """Return whether manual runs restart the interval."""
        return self.controller.reset_on_manual

    async def async_turn_on(self, **kwargs) -> None:
        """Restart the interval from each manual run."""
        await self._async_set(True)

    async def async_turn_off(self, **kwargs) -> None:
        """Leave the existing automatic schedule in place."""
        await self._async_set(False)

    async def _async_set(self, value: bool) -> None:
        options = {**self.controller.entry.options, CONF_RESET_ON_MANUAL: value}
        self.hass.config_entries.async_update_entry(self.controller.entry, options=options)
