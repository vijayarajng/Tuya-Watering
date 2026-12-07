"""Config flow for Tuya Watering."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
)

from .const import (
    CONF_DURATION,
    CONF_ENTITY_ID,
    CONF_INTERVAL,
    CONF_NAME,
    CONF_RESET_ON_MANUAL,
    DEFAULT_DURATION,
    DEFAULT_INTERVAL,
    DEFAULT_NAME,
    DEFAULT_RESET_ON_MANUAL,
    DOMAIN,
    LOCALTUYA_DOMAIN,
    MAX_DURATION,
    MAX_INTERVAL,
    MIN_DURATION,
    MIN_INTERVAL,
)

_ENTITY_SELECTOR = EntitySelector(
    EntitySelectorConfig(domain="number", integration=LOCALTUYA_DOMAIN)
)


def _duration_selector() -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=MIN_DURATION,
            max=MAX_DURATION,
            step=1,
            mode=NumberSelectorMode.BOX,
            unit_of_measurement="s",
        )
    )


def _interval_selector() -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=MIN_INTERVAL,
            max=MAX_INTERVAL,
            step=1,
            mode=NumberSelectorMode.BOX,
            unit_of_measurement="h",
        )
    )


def _settings_schema() -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_ENTITY_ID): _ENTITY_SELECTOR,
            vol.Required(CONF_DURATION, default=DEFAULT_DURATION): _duration_selector(),
            vol.Required(CONF_INTERVAL, default=DEFAULT_INTERVAL): _interval_selector(),
            vol.Required(
                CONF_RESET_ON_MANUAL, default=DEFAULT_RESET_ON_MANUAL
            ): BooleanSelector(),
        }
    )


def _validate(hass, user_input: dict[str, Any], current_entry_id: str | None) -> dict[str, str]:
    """Return form errors for the selected LocalTuya entity."""
    entity_id = user_input[CONF_ENTITY_ID]
    errors: dict[str, str] = {}
    registry_entry = er.async_get(hass).async_get(entity_id)
    if registry_entry is None or registry_entry.domain != "number":
        errors[CONF_ENTITY_ID] = "unknown"
        return errors
    if registry_entry.platform != LOCALTUYA_DOMAIN:
        errors[CONF_ENTITY_ID] = "not_localtuya"
        return errors
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.entry_id == current_entry_id:
            continue
        configured = entry.options.get(CONF_ENTITY_ID, entry.data.get(CONF_ENTITY_ID))
        if configured == entity_id:
            errors[CONF_ENTITY_ID] = "already_in_use"
            return errors
    return errors


def _options_from_input(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_ENTITY_ID: user_input[CONF_ENTITY_ID],
        CONF_DURATION: int(user_input[CONF_DURATION]),
        CONF_INTERVAL: int(user_input[CONF_INTERVAL]),
        CONF_RESET_ON_MANUAL: bool(user_input[CONF_RESET_ON_MANUAL]),
    }


class TuyaWateringConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Tuya Watering."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        """Collect the LocalTuya entity and the initial schedule."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate(self.hass, user_input, None)
            if not errors:
                entity_id = user_input[CONF_ENTITY_ID]
                await self.async_set_unique_id(entity_id)
                self._abort_if_unique_id_configured()
                name = (user_input.get(CONF_NAME) or "").strip() or DEFAULT_NAME
                return self.async_create_entry(
                    title=name,
                    data={CONF_ENTITY_ID: entity_id},
                    options=_options_from_input(user_input),
                )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME, default=DEFAULT_NAME): TextSelector(),
                    vol.Required(CONF_ENTITY_ID): _ENTITY_SELECTOR,
                    vol.Required(CONF_DURATION, default=DEFAULT_DURATION): _duration_selector(),
                    vol.Required(CONF_INTERVAL, default=DEFAULT_INTERVAL): _interval_selector(),
                    vol.Required(
                        CONF_RESET_ON_MANUAL, default=DEFAULT_RESET_ON_MANUAL
                    ): BooleanSelector(),
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> TuyaWateringOptionsFlow:
        """Return the options flow."""
        return TuyaWateringOptionsFlow()


class TuyaWateringOptionsFlow(OptionsFlow):
    """Change the source entity or the schedule without writing the device."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        """Edit duration, interval, and the LocalTuya entity."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate(self.hass, user_input, self.config_entry.entry_id)
            if not errors:
                return self.async_create_entry(data=_options_from_input(user_input))

        options = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                _settings_schema(),
                {
                    CONF_ENTITY_ID: options.get(
                        CONF_ENTITY_ID, self.config_entry.data.get(CONF_ENTITY_ID)
                    ),
                    CONF_DURATION: options.get(CONF_DURATION, DEFAULT_DURATION),
                    CONF_INTERVAL: options.get(CONF_INTERVAL, DEFAULT_INTERVAL),
                    CONF_RESET_ON_MANUAL: options.get(
                        CONF_RESET_ON_MANUAL, DEFAULT_RESET_ON_MANUAL
                    ),
                },
            ),
            errors=errors,
        )
