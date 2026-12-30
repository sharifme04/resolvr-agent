"""One visitor's private demo shop: the tenant."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Sandbox:
    id: UUID
    expires_at: datetime
