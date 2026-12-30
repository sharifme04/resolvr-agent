"""The invented shop that every sandbox starts with.

Each customer exists to show one kind of support case. Dates count back from the
moment the sandbox opens, so the cases never go stale.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final
from uuid import uuid4

from resolvr.domain.shop import Customer, Language, Order, OrderLine, OrderStatus, Shop

CURRENCY: Final = "BDT"
FIRST_ORDER_NUMBER: Final = 1001
DELIVERY_DAYS: Final = 3


@dataclass(frozen=True, slots=True)
class _SampleOrder:
    status: OrderStatus
    placed_days_ago: int
    lines: tuple[tuple[str, int, int], ...]
    """Title, quantity, and poisha paid for the line."""


@dataclass(frozen=True, slots=True)
class _SampleCustomer:
    name: str
    language: Language
    orders: tuple[_SampleOrder, ...]


_DELIVERED, _SHIPPED, _PLACED = OrderStatus.DELIVERED, OrderStatus.SHIPPED, OrderStatus.PLACED

_CUSTOMERS: Final = (
    # Small refunds, and an order still on its way.
    _SampleCustomer(
        "Nadia Rahman",
        Language.BANGLA,
        (
            _SampleOrder(_DELIVERED, 5, (("Earbuds", 1, 145_000), ("Phone case", 1, 35_000))),
            _SampleOrder(_SHIPPED, 2, (("Desk lamp", 1, 120_000),)),
        ),
    ),
    # A refund above the automatic limit, and one outside the refund window.
    _SampleCustomer(
        "Tanvir Hasan",
        Language.ENGLISH,
        (
            _SampleOrder(_DELIVERED, 6, (("Smart watch", 1, 890_000),)),
            _SampleOrder(_DELIVERED, 28, (("Backpack", 1, 180_000),)),
        ),
    ),
    # An order that can still be cancelled, and a refund for part of a quantity.
    _SampleCustomer(
        "Farhana Akter",
        Language.BANGLA,
        (
            _SampleOrder(_PLACED, 0, (("Rice cooker", 1, 320_000),)),
            _SampleOrder(_DELIVERED, 4, (("Coffee mug", 3, 135_000),)),
        ),
    ),
    # Refunds that are each small but together pass the 30-day limit.
    _SampleCustomer(
        "Imran Chowdhury",
        Language.ENGLISH,
        (
            _SampleOrder(_DELIVERED, 4, (("Running shoes", 1, 190_000),)),
            _SampleOrder(_DELIVERED, 5, (("Wireless mouse", 1, 185_000),)),
            _SampleOrder(_DELIVERED, 7, (("Table fan", 1, 195_000),)),
        ),
    ),
    # One order with a small and a large product, for a customer who writes German.
    _SampleCustomer(
        "Lena Hoffmann",
        Language.GERMAN,
        (_SampleOrder(_DELIVERED, 5, (("Tea set", 1, 160_000), ("Headphones", 1, 420_000))),),
    ),
)


def build_sample_shop(now: datetime) -> Shop:
    customers: list[Customer] = []
    orders: list[Order] = []
    for sample in _CUSTOMERS:
        customer = Customer(uuid4(), sample.name, sample.language)
        customers.append(customer)
        for sample_order in sample.orders:
            number = f"R-{FIRST_ORDER_NUMBER + len(orders)}"
            orders.append(_build_order(sample_order, customer, number, now))
    return Shop(tuple(customers), tuple(orders))


def _build_order(sample: _SampleOrder, customer: Customer, number: str, now: datetime) -> Order:
    placed_at = now - timedelta(days=sample.placed_days_ago)
    is_delivered = sample.status is OrderStatus.DELIVERED
    return Order(
        id=uuid4(),
        customer_id=customer.id,
        number=number,
        status=sample.status,
        currency=CURRENCY,
        placed_at=placed_at,
        delivered_at=placed_at + timedelta(days=DELIVERY_DAYS) if is_delivered else None,
        lines=tuple(OrderLine(uuid4(), *line) for line in sample.lines),
    )
