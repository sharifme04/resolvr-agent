"""Limits how much one network address may do (plan §11).

Counted in memory: there is one API process, and a restart that forgets the counts is
harmless, because the daily spending cap still holds. Addresses are never stored or logged.
"""

import time
from collections import OrderedDict
from collections.abc import Callable
from http import HTTPStatus
from ipaddress import IPv6Address, ip_address, ip_network
from typing import Final

from fastapi import Request

from resolvr.api.origin_check import READING_METHODS
from resolvr.api.problem_details import ProblemError

MAX_ADDRESSES: Final = 10_000
# One household or server gets a whole /64 of IPv6 addresses.
IPV6_PREFIX: Final = 64


class RateLimit:
    """At most `maximum` uses for each address in a window of `seconds`."""

    def __init__(
        self, maximum: int, seconds: float, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._maximum = maximum
        self._seconds = seconds
        self._clock = clock
        self._windows: OrderedDict[str, tuple[float, int]] = OrderedDict()

    def allows(self, address: str) -> bool:
        now = self._clock()
        started, used = self._windows.pop(address, (now, 0))
        if now - started >= self._seconds:
            started, used = now, 0
        # Put back at the end, so the addresses that were quiet the longest go first.
        self._windows[address] = (started, used + 1)
        if len(self._windows) > MAX_ADDRESSES:
            self._windows.popitem(last=False)
        return used < self._maximum


async def limit_changes(request: Request) -> None:
    if request.method not in READING_METHODS:
        _require(request.app.state.change_limit, request)


async def limit_new_sandboxes(request: Request) -> None:
    _require(request.app.state.sandbox_limit, request)


def _require(limit: RateLimit, request: Request) -> None:
    if not limit.allows(client_network(request.client.host if request.client else "")):
        raise ProblemError(HTTPStatus.TOO_MANY_REQUESTS, "TOO_MANY_REQUESTS")


def client_network(host: str) -> str:
    try:
        address = ip_address(host)
    except ValueError:
        return host
    if isinstance(address, IPv6Address):
        return str(ip_network((address, IPV6_PREFIX), strict=False))
    return host
