"""Opening a sandbox, and recognising its visitor again.

The visitor holds a random token; only its hash is stored, so a leaked database
opens no sandbox.
"""

import hashlib
import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Final

from resolvr.application.ports.sandbox_store import SandboxStore
from resolvr.demo.sample_shop import build_sample_shop
from resolvr.domain.limits import SANDBOX_TTL
from resolvr.domain.sandbox import Sandbox

TOKEN_BYTES: Final = 32


@dataclass(frozen=True, slots=True)
class OpenedSandbox:
    sandbox: Sandbox
    session_token: str = field(repr=False)


async def open_sandbox(store: SandboxStore) -> OpenedSandbox:
    session_token = secrets.token_urlsafe(TOKEN_BYTES)
    shop = build_sample_shop(datetime.now(UTC))
    sandbox = await store.add_sandbox(_token_hash(session_token), SANDBOX_TTL, shop)
    return OpenedSandbox(sandbox, session_token)


async def find_session_sandbox(store: SandboxStore, session_token: str) -> Sandbox | None:
    return await store.find_active_sandbox(_token_hash(session_token))


def _token_hash(session_token: str) -> bytes:
    # A fast hash is enough: the token is random, so it cannot be guessed like a password.
    return hashlib.sha256(session_token.encode()).digest()
