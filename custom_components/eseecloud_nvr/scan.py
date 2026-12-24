"""Find recorders on the local network, so that nobody has to look up an IP address."""

from __future__ import annotations

import asyncio
from ipaddress import IPv4Address, IPv4Network, ip_network

from homeassistant.components import network
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DEFAULT_KP2P_PORT
from .kp2p import probe

PARALLEL = 64
CONNECT_WAIT = 1.2


async def _networks(hass: HomeAssistant) -> set[IPv4Network]:
    """Return the home networks. Larger ones are cut to the /24 around our own address."""
    found: set[IPv4Network] = set()
    for adapter in await network.async_get_adapters(hass):
        if not adapter["enabled"]:
            continue
        for ipv4 in adapter["ipv4"]:
            address = IPv4Address(ipv4["address"])
            if address.is_private and not address.is_loopback and not address.is_link_local:
                prefix = max(int(ipv4["network_prefix"]), 24)
                found.add(ip_network(f"{address}/{prefix}", strict=False))
    return found


async def _port_open(host: str, port: int) -> bool:
    try:
        async with asyncio.timeout(CONNECT_WAIT):
            _, writer = await asyncio.open_connection(host, port)
    except (TimeoutError, OSError):
        return False
    writer.close()
    return True


async def async_find_recorders(hass: HomeAssistant, port: int = DEFAULT_KP2P_PORT) -> list[str]:
    """Return the addresses where a recorder answered. Takes a few seconds."""
    session = async_get_clientsession(hass)
    slots = asyncio.Semaphore(PARALLEL)

    async def check(host: str) -> str | None:
        async with slots:
            if await _port_open(host, port) and await probe(session, host, port):
                return host
        return None

    hosts = [str(host) for net in await _networks(hass) for host in net.hosts()]
    found = await asyncio.gather(*(check(host) for host in hosts))
    return sorted({host for host in found if host}, key=IPv4Address)
