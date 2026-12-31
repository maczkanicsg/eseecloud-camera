"""What the card asks for: the pictures of the alerts, and what was on them."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from aiohttp import web
from homeassistant.auth.models import User
from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.components.http import KEY_HASS, KEY_HASS_USER, HomeAssistantView
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import ALBUM_URL, DOMAIN, KINDS

if TYPE_CHECKING:
    from .coordinator import NvrCoordinator


@callback
def _camera(
    hass: HomeAssistant, nvr: NvrCoordinator, channel: int, user: User, policy: str = POLICY_READ
) -> str | None:
    """Return the camera of a channel, if this user may see it."""
    camera = er.async_get(hass).async_get_entity_id(
        Platform.CAMERA, DOMAIN, f"{nvr.info.device_id}_{channel}"
    )
    return camera if camera and user.permissions.check_entity(camera, policy) else None


@callback
def _recorder(hass: HomeAssistant, entry_id: str) -> NvrCoordinator | None:
    return next(
        (e.runtime_data for e in hass.config_entries.async_loaded_entries(DOMAIN)
         if e.entry_id == entry_id), None
    )  # fmt: skip


class AlbumView(HomeAssistantView):
    """Gives out one picture, to those who are logged in."""

    url = ALBUM_URL + "/{entry_id}/{picture}"
    name = "api:eseecloud_nvr:album"

    async def get(self, request: web.Request, entry_id: str, picture: str) -> web.Response:
        """Return the picture, small if asked for."""
        hass = request.app[KEY_HASS]
        nvr = _recorder(hass, entry_id)
        about = nvr.album.get(picture) if nvr else None
        if not about or not _camera(hass, nvr, about["channel"], request[KEY_HASS_USER]):
            return web.Response(status=HTTPStatus.NOT_FOUND)
        data = await nvr.album.read(picture, "small" in request.query)
        if data is None:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        return web.Response(
            body=data,
            content_type="image/jpeg",
            headers={"Cache-Control": "private, max-age=604800, immutable"},
        )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "eseecloud_nvr/album",
        vol.Optional("day"): str,
        vol.Optional("cameras"): [str],
    }
)
@callback
def album(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return how many pictures there are on each day, and those of one day, the newest first."""
    today = dt_util.now().date().isoformat()
    day = msg.get("day", today)
    wanted = msg.get("cameras")
    days: dict[str, int] = {today: 0}
    found: list[tuple[float, dict[str, Any]]] = []
    keeps = 0
    everything = False
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        nvr: NvrCoordinator = entry.runtime_data
        keeps = max(keeps, nvr.album.days if nvr.alerts or nvr.album.everything else 0)
        everything = everything or nvr.album.everything
        for about in nvr.album.all():
            camera = _camera(hass, nvr, about["channel"], connection.user)
            if not camera or wanted and camera not in wanted:
                continue
            at = dt_util.as_local(dt_util.utc_from_timestamp(about["at"]))
            its = at.date().isoformat()
            days[its] = days.get(its, 0) + 1
            if its == day:
                shot = {
                    "entry": entry.entry_id,
                    "id": about["id"],
                    "camera": camera,
                    "at": at.isoformat(timespec="seconds"),
                    "kind": about["kind"],
                    "what": nvr.lessons.what(about["id"]),
                    "told": about.get("told", True),
                }
                found.append((about["at"], shot))
    found.sort(key=lambda one: one[0], reverse=True)
    connection.send_result(
        msg["id"],
        {
            "today": today,
            "day": day,
            "days": sorted(days.items(), reverse=True),
            "keeps": keeps,
            "everything": everything,
            "pictures": [shot for _, shot in found],
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "eseecloud_nvr/album/what",
        vol.Required("entry"): str,
        vol.Required("picture"): str,
        vol.Required("what"): vol.Any(None, vol.In(KINDS)),
    }
)
@websocket_api.async_response
async def album_what(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Remember what was on a picture."""
    nvr = _recorder(hass, msg["entry"])
    about = nvr.album.get(msg["picture"]) if nvr else None
    if not about or not _camera(hass, nvr, about["channel"], connection.user, POLICY_CONTROL):
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "There is no such picture")
        return
    await nvr.lessons.tell(about, msg["what"])
    connection.send_result(msg["id"])


@callback
def register(hass: HomeAssistant) -> None:
    """Make all of this available."""
    hass.http.register_view(AlbumView())
    websocket_api.async_register_command(hass, album)
    websocket_api.async_register_command(hass, album_what)
