"""Where sandboxes are kept."""

from datetime import timedelta
from typing import Protocol

from resolvr.domain.sandbox import Sandbox
from resolvr.domain.shop import Shop


class SandboxStore(Protocol):
    async def add_sandbox(self, token_hash: bytes, lifetime: timedelta, shop: Shop) -> Sandbox:
        """Saves the sandbox and its shop together, or neither."""
        ...

    async def find_active_sandbox(self, token_hash: bytes) -> Sandbox | None: ...
