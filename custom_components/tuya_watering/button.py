"""Water-now button."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from .const import DOMAIN
from .controller import WateringController
from .entity import TuyaWateringEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the water-now button."""
    async_add_entities([WaterNowButton(hass.data[DOMAIN][entry.entry_id])])


class WaterNowButton(TuyaWateringEntity, ButtonEntity):
    """Start one watering run."""

    _attr_translation_key = "water_now"
    _attr_icon = "mdi:watering-can"

    def __init__(self, controller: WateringController) -> None:
        """Initialize the button."""
        super().__init__(controller, "water_now")

    @property
    def available(self) -> bool:
        """Accept a press when the device is online and a run is not in progress."""
        if self.controller.running:
            return False
        state = self.hass.states.get(self.controller.entity_id)
        return state is not None and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)

    async def async_added_to_hass(self) -> None:
        """Grey the button out while the LocalTuya entity is unavailable."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_state_change_event(
                self.hass, [self.controller.entity_id], self._async_source_changed
            )
        )

    @callback
    def _async_source_changed(self, _event) -> None:
        self.async_write_ha_state()

    async def async_press(self) -> None:
        """Start one run and reset the interval from now."""
        await self.controller.async_water_now()
