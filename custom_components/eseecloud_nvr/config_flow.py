"""Setup dialogs."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from .const import (
    CONF_DEVICE_ID,
    DEFAULT_KP2P_PORT,
    DEFAULT_USERNAME,
    DOMAIN,
    OPT_H264,
    OPT_IMAGE_QUALITY,
    OPT_LIVE_QUALITY,
    QUALITY_HD,
    QUALITY_SD,
)
from .coordinator import async_is_same_recorder, client_for
from .kp2p import probe
from .netsdk import NvrAuthError, NvrConnectionError, NvrError
from .scan import async_find_recorders

MANUAL = "manual"
PASSWORD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
QUALITY = SelectSelector(
    SelectSelectorConfig(
        options=[QUALITY_SD, QUALITY_HD],
        translation_key="quality",
        mode=SelectSelectorMode.DROPDOWN,
    )
)


def _clean_host(value: str) -> str:
    return value.strip().removeprefix("http://").removeprefix("https://").split("/")[0]


class EseeCloudConfigFlow(ConfigFlow, domain=DOMAIN):
    """Find the recorder, ask for its password, done."""

    VERSION = 1

    def __init__(self) -> None:
        self._host = ""
        self._found: list[str] | None = None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Offer the recorders found on the network."""
        if user_input is not None:
            if user_input[CONF_HOST] == MANUAL:
                return await self.async_step_manual()
            self._host = user_input[CONF_HOST]
            return await self.async_step_password()
        if self._found is None:
            used = {entry.data[CONF_HOST] for entry in self._async_current_entries()}
            self._found = [h for h in await async_find_recorders(self.hass) if h not in used]
        if not self._found:
            return await self.async_step_manual()
        options = [SelectOptionDict(value=host, label=host) for host in self._found]
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default=self._found[0]): SelectSelector(
                        SelectSelectorConfig(
                            options=[*options, SelectOptionDict(value=MANUAL, label=MANUAL)],
                            translation_key="recorder",
                            mode=SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
        )

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the address."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self._host = _clean_host(user_input[CONF_HOST])
            if await self._probe(self._host):
                return await self.async_step_password()
            errors["base"] = "cannot_connect"
        return self.async_show_form(
            step_id="manual",
            data_schema=vol.Schema({vol.Required(CONF_HOST, default=self._host): TextSelector()}),
            errors=errors,
        )

    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> ConfigFlowResult:
        """The router just gave an address to a recorder."""
        host = discovery_info.ip
        self._async_abort_entries_match({CONF_HOST: host})
        await self.async_set_unique_id(discovery_info.macaddress)
        self._abort_if_unique_id_configured()
        if not await self._probe(host):
            return self.async_abort(reason="not_supported")
        for entry in self._async_current_entries():
            if await async_is_same_recorder(self.hass, entry, host):
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_HOST: host}, reason="already_configured"
                )
        self._host = host
        self.context["title_placeholders"] = {"name": host}
        return await self.async_step_password()

    async def async_step_password(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the recorder's own password."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {CONF_HOST: self._host, **user_input}
            errors, device_id, title = await self._check(data)
            if device_id:
                await self.async_set_unique_id(device_id, raise_on_progress=False)
                self._abort_if_unique_id_configured(updates={CONF_HOST: self._host})
                return self.async_create_entry(
                    title=title, data={**data, CONF_DEVICE_ID: device_id}
                )
        return self.async_show_form(
            step_id="password",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {
                        vol.Optional(CONF_PASSWORD, default=""): PASSWORD,
                        vol.Required(CONF_USERNAME, default=DEFAULT_USERNAME): TextSelector(),
                    }
                ),
                {CONF_USERNAME: (user_input or {}).get(CONF_USERNAME, DEFAULT_USERNAME)},
            ),
            description_placeholders={"host": self._host},
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The password was changed on the recorder."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the new password."""
        entry = self._get_reauth_entry()
        return await self._change(entry, "reauth_confirm", {}, user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address or the password."""
        entry = self._get_reconfigure_entry()
        host = {vol.Required(CONF_HOST, default=entry.data[CONF_HOST]): TextSelector()}
        return await self._change(entry, "reconfigure", host, user_input)

    async def _change(
        self, entry: ConfigEntry, step: str, fields: dict, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if CONF_HOST in user_input:
                user_input[CONF_HOST] = _clean_host(user_input[CONF_HOST])
            errors, device_id, _ = await self._check({**entry.data, **user_input})
            if device_id:
                await self.async_set_unique_id(device_id, raise_on_progress=False)
                self._abort_if_unique_id_mismatch(reason="wrong_recorder")
                assert self.source in (SOURCE_REAUTH, SOURCE_RECONFIGURE)
                return self.async_update_reload_and_abort(entry, data_updates=user_input)
        return self.async_show_form(
            step_id=step,
            data_schema=vol.Schema({**fields, vol.Optional(CONF_PASSWORD, default=""): PASSWORD}),
            description_placeholders={"host": entry.data[CONF_HOST]},
            errors=errors,
        )

    async def _probe(self, host: str) -> bool:
        return await probe(async_get_clientsession(self.hass), host, DEFAULT_KP2P_PORT)

    async def _check(self, data: dict[str, Any]) -> tuple[dict[str, str], str | None, str]:
        """Try the settings: (errors, id of the recorder, title)."""
        client = client_for(self.hass, data)
        try:
            info = await client.info()
            cameras = await client.cameras()
        except NvrAuthError:
            return {"base": "invalid_auth"}, None, ""
        except NvrConnectionError:
            return {"base": "cannot_connect"}, None, ""
        except NvrError:
            return {"base": "not_supported"}, None, ""
        if not cameras:
            return {"base": "no_cameras"}, None, ""
        return {}, info.device_id, f"EseeCloud {info.model}"

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options dialog."""
        return EseeCloudOptionsFlow()


class EseeCloudOptionsFlow(OptionsFlow):
    """Picture quality."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        now = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        OPT_IMAGE_QUALITY, default=now.get(OPT_IMAGE_QUALITY, QUALITY_HD)
                    ): QUALITY,
                    vol.Required(
                        OPT_LIVE_QUALITY, default=now.get(OPT_LIVE_QUALITY, QUALITY_SD)
                    ): QUALITY,
                    vol.Required(OPT_H264, default=now.get(OPT_H264, True)): BooleanSelector(),
                }
            ),
        )
