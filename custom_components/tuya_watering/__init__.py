"""Tuya Watering schedules a LocalTuya run-duration entity."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN, SERVICE_WATER_NOW
from .controller import WateringController

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register the water-now service."""
    hass.data.setdefault(DOMAIN, {})

    async def _async_water_now(call: ServiceCall) -> None:
        controllers = _controllers_for_call(hass, call)
        for controller in controllers:
            await controller.async_water_now()

    hass.services.async_register(DOMAIN, SERVICE_WATER_NOW, _async_water_now)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up one watering controller."""
    controller = WateringController(hass, entry)
    await controller.async_setup()
    hass.data[DOMAIN][entry.entry_id] = controller
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a watering controller."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        controller: WateringController = hass.data[DOMAIN].pop(entry.entry_id)
        await controller.async_shutdown()
    return unload_ok


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


def _controllers_for_call(hass: HomeAssistant, call: ServiceCall) -> list[WateringController]:
    device_ids = call.data.get("device_id")
    controllers: dict[str, WateringController] = hass.data[DOMAIN]
    if not device_ids:
        if len(controllers) == 1:
            return list(controllers.values())
        raise ServiceValidationError(
            "Select the watering device. More than one controller is configured."
        )
    if isinstance(device_ids, str):
        device_ids = [device_ids]

    matched: list[WateringController] = []
    registry = dr.async_get(hass)
    for device_id in device_ids:
        device = registry.async_get(device_id)
        if device is None:
            continue
        for domain, identifier in device.identifiers:
            if domain == DOMAIN and identifier in controllers:
                matched.append(controllers[identifier])
    if not matched:
        raise HomeAssistantError("No Tuya Watering device matched the service call.")
    return matched
