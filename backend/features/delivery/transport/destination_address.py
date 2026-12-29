import asyncio
import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

from django.conf import settings

from backend.features.connections import Destination


class UnsafeDestination(ValueError):
    pass


@dataclass(frozen=True)
class ResolvedDestination:
    url: str
    hostname: str
    headers: dict[str, str]


def public_hostname(url: str) -> str:
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError as error:
        raise UnsafeDestination("Destination has an invalid URL or port.") from error
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise UnsafeDestination("Destination must be a public HTTPS URL without credentials.")
    if parsed.fragment or port not in {None, 443}:
        raise UnsafeDestination("Destination must use port 443 and have no fragment.")
    try:
        return parsed.hostname.encode("idna").decode("ascii")
    except UnicodeError as error:
        raise UnsafeDestination("Destination hostname is invalid.") from error


async def resolve_destination(destination: Destination) -> ResolvedDestination:
    if destination.builtin_receiver in {"orders", "analytics"}:
        if not settings.INTERNAL_RECEIVER_TOKEN:
            raise UnsafeDestination("The internal receiver token is not configured.")
        url = (
            settings.INTERNAL_RECEIVER_BASE_URL.rstrip("/")
            + "/internal/receivers/"
            + destination.builtin_receiver
        )
        return ResolvedDestination(
            url, "", {"x-internal-receiver-token": settings.INTERNAL_RECEIVER_TOKEN}
        )
    hostname = public_hostname(destination.url)
    addresses = await asyncio.get_running_loop().getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)
    resolved = [ipaddress.ip_address(address[4][0]) for address in addresses]
    if not resolved or any(not address.is_global or address.is_multicast for address in resolved):
        raise UnsafeDestination("Destination resolved to a private, metadata, or reserved address.")
    address = resolved[0]
    authority = f"[{address}]" if address.version == 6 else str(address)
    parsed = urlsplit(destination.url)
    pinned = urlunsplit(("https", authority, parsed.path or "/", parsed.query, ""))
    return ResolvedDestination(pinned, hostname, {"host": hostname})
