"""A sandbox with orders that a test chooses, and short ways to act in it."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.application.cancel_order import cancel_order
from resolvr.application.ports.unit_of_work import Actor, ActorKind
from resolvr.application.record_refund import RefundOrigin
from resolvr.application.request_refund import OrderAddress, request_refund
from resolvr.domain.refund import Refund, Refusal
from resolvr.domain.shop import Customer, Language, Order, OrderLine, OrderStatus, Shop
from resolvr.infrastructure.database.sandbox_store import PostgresSandboxStore
from resolvr.infrastructure.database.sandbox_transaction import sandbox_transaction
from resolvr.infrastructure.database.unit_of_work import unit_of_work_opener

AGENT = Actor(ActorKind.AGENT, "agent")


def sample_order(
    paid_minor: int = 100_000,
    quantity: int = 1,
    status: OrderStatus = OrderStatus.DELIVERED,
    delivered_days_ago: float = 1,
) -> Order:
    """The customer id is filled in by `open_shop`."""
    delivered_at = datetime.now(UTC) - timedelta(days=delivered_days_ago)
    is_delivered = status is OrderStatus.DELIVERED
    return Order(
        id=uuid4(),
        customer_id=uuid4(),
        number=f"T-{uuid4().hex[:8]}",
        status=status,
        currency="BDT",
        placed_at=delivered_at - timedelta(days=2),
        delivered_at=delivered_at if is_delivered else None,
        lines=(OrderLine(uuid4(), "Test product", quantity, paid_minor),),
    )


@dataclass(frozen=True)
class TestShop:
    """One customer with the given orders."""

    __test__ = False

    engine: AsyncEngine
    sandbox_id: UUID
    customer_id: UUID

    def address(self, order: Order) -> OrderAddress:
        return OrderAddress(self.sandbox_id, self.customer_id, order.number)

    async def refund(
        self, order: Order, quantity: int = 1, key: str | None = None
    ) -> Refund | Refusal:
        quantities: Mapping[UUID, int] = {order.lines[0].id: quantity}
        origin = RefundOrigin(AGENT, "It arrived broken", key or uuid4().hex)
        opener = unit_of_work_opener(self.engine)
        return await request_refund(opener, self.address(order), quantities, origin)

    async def cancel(self, order: Order, key: str | None = None) -> Refund | Refusal:
        origin = RefundOrigin(AGENT, "Ordered by mistake", key or uuid4().hex)
        return await cancel_order(unit_of_work_opener(self.engine), self.address(order), origin)

    async def values(self, query: str) -> list[object]:
        """The first column of a query, seen from inside this sandbox."""
        async with sandbox_transaction(self.engine, self.sandbox_id) as connection:
            return list(await connection.scalars(text(query)))


async def open_shop(engine: AsyncEngine, *orders: Order) -> TestShop:
    customer = Customer(uuid4(), "Test Customer", Language.ENGLISH)
    owned = tuple(replace(order, customer_id=customer.id) for order in orders)
    store = PostgresSandboxStore(engine)
    sandbox = await store.add_sandbox(uuid4().bytes, timedelta(hours=1), Shop((customer,), owned))
    return TestShop(engine, sandbox.id, customer.id)


def accepted(result: Refund | Refusal) -> Refund:
    assert isinstance(result, Refund), result
    return result
