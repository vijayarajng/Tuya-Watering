"""Shared entity base for Tuya Watering."""

from __future__ import annotations

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import CONF_ENTITY_ID, DOMAIN
from .controller import WateringController


def async_device_info(hass, entry) -> DeviceInfo:
    """Build device info linked to the LocalTuya device when it can be resolved."""
    entity_id = entry.options.get(CONF_ENTITY_ID, entry.data[CONF_ENTITY_ID])
    info = DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        model="Watering controller",
    )
    registry_entry = er.async_get(hass).async_get(entity_id)
    if registry_entry is None or registry_entry.device_id is None:
        return info
    device = dr.async_get(hass).async_get(registry_entry.device_id)
    if device is None:
        return info
    if device.identifiers:
        info["via_device"] = next(iter(device.identifiers))
    if device.manufacturer:
        info["manufacturer"] = device.manufacturer
    return info


class TuyaWateringEntity(Entity):
    """Base entity attached to the controller device."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, controller: WateringController, key: str) -> None:
        """Initialize the entity."""
        self.controller = controller
        self._attr_unique_id = f"{controller.entry.entry_id}-{key}"
        self._attr_device_info = async_device_info(controller.hass, controller.entry)

    async def async_added_to_hass(self) -> None:
        """Subscribe to controller updates."""
        await super().async_added_to_hass()
        self.async_on_remove(self.controller.add_listener(self.async_write_ha_state))
