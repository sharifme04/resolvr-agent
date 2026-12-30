"""The shop's customers and orders. Money is in minor units (poisha for BDT)."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class Language(StrEnum):
    ENGLISH = "en"
    GERMAN = "de"
    BANGLA = "bn"


class OrderStatus(StrEnum):
    PLACED = "placed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class Customer:
    id: UUID
    name: str
    language: Language


@dataclass(frozen=True, slots=True)
class OrderLine:
    id: UUID
    title: str
    quantity: int
    paid_minor: int
    """Paid for the whole line, not for one piece."""


@dataclass(frozen=True, slots=True)
class Order:
    id: UUID
    customer_id: UUID
    number: str
    status: OrderStatus
    currency: str
    placed_at: datetime
    delivered_at: datetime | None
    lines: tuple[OrderLine, ...]

    @property
    def paid_minor(self) -> int:
        return sum(line.paid_minor for line in self.lines)


@dataclass(frozen=True, slots=True)
class Shop:
    customers: tuple[Customer, ...]
    orders: tuple[Order, ...]
