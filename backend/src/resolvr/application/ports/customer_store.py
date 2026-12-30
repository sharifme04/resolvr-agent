"""Where a sandbox's customers are kept."""

from typing import Protocol
from uuid import UUID

from resolvr.domain.shop import Customer


class CustomerStore(Protocol):
    async def list_customers(self, sandbox_id: UUID) -> list[Customer]: ...
