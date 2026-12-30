"""BR-02 to BR-06 as pure rules."""

from datetime import UTC, datetime, timedelta

import pytest

from resolvr.domain.limits import AUTO_REFUND_30_DAY_MAX, AUTO_REFUND_MAX, REFUND_WINDOW
from resolvr.domain.refund import ApprovalCause, Refusal
from resolvr.domain.refund_rules import (
    RefundedSoFar,
    approval_cause,
    cancellation_refusal,
    order_refusal,
    refund_lines,
)
from resolvr.domain.shop import OrderStatus
from tests.support.shop import sample_order


@pytest.mark.parametrize("paid", [0, 1, 2, 100, 500, 1000, 99_999])
@pytest.mark.parametrize("quantity", [1, 3, 7])
def test_br_02_piece_by_piece_refunds_add_up_to_what_was_paid(paid: int, quantity: int) -> None:
    order = sample_order(paid_minor=paid, quantity=quantity)
    line_id = order.lines[0].id
    taken = RefundedSoFar()
    for _ in range(quantity):
        priced = refund_lines(order, {line_id: 1}, {line_id: taken})
        amount = 0 if isinstance(priced, Refusal) else priced[0].amount_minor
        assert priced is Refusal.NOTHING_TO_REFUND or amount > 0
        taken = RefundedSoFar(taken.quantity + 1, taken.amount_minor + amount)
    assert taken.amount_minor == paid


@pytest.mark.parametrize("quantity", [0, -1, 3])
def test_br_03_only_what_is_left_can_be_refunded(quantity: int) -> None:
    order = sample_order(quantity=3)
    line_id = order.lines[0].id
    result = refund_lines(order, {line_id: quantity}, {line_id: RefundedSoFar(1, 33_333)})
    assert result is Refusal.QUANTITY_NOT_AVAILABLE


def test_a_line_of_another_order_is_refused() -> None:
    other = sample_order()
    assert refund_lines(sample_order(), {other.lines[0].id: 1}, {}) is Refusal.LINE_NOT_IN_ORDER


def test_asking_for_nothing_is_refused() -> None:
    assert refund_lines(sample_order(), {}, {}) is Refusal.NOTHING_TO_REFUND


@pytest.mark.parametrize(
    ("amount", "earlier", "expected"),
    [
        (AUTO_REFUND_MAX, 0, None),
        (AUTO_REFUND_MAX + 1, 0, ApprovalCause.ABOVE_AUTO_LIMIT),
        (AUTO_REFUND_MAX, AUTO_REFUND_30_DAY_MAX - AUTO_REFUND_MAX, None),
        (AUTO_REFUND_MAX, AUTO_REFUND_30_DAY_MAX - AUTO_REFUND_MAX + 1, "above_30_day_limit"),
        (1, AUTO_REFUND_30_DAY_MAX, ApprovalCause.ABOVE_30_DAY_LIMIT),
    ],
)
def test_br_04_limits_are_inclusive(amount: int, earlier: int, expected: str | None) -> None:
    assert approval_cause(amount, earlier) == expected


def test_br_05_the_window_closes_after_its_last_moment() -> None:
    order = sample_order()
    assert order.delivered_at is not None
    last_moment = order.delivered_at + REFUND_WINDOW
    assert order_refusal(order, last_moment) is None
    too_late = last_moment + timedelta(microseconds=1)
    assert order_refusal(order, too_late) is Refusal.REFUND_WINDOW_CLOSED


@pytest.mark.parametrize(
    ("status", "refund", "cancellation"),
    [
        (OrderStatus.PLACED, Refusal.ORDER_NOT_DELIVERED, None),
        (OrderStatus.SHIPPED, Refusal.ORDER_NOT_DELIVERED, Refusal.ORDER_ALREADY_SHIPPED),
        (OrderStatus.DELIVERED, None, Refusal.ORDER_ALREADY_SHIPPED),
        (OrderStatus.CANCELLED, None, Refusal.ORDER_ALREADY_CANCELLED),
    ],
)
def test_br_05_and_br_06_depend_on_the_order_status(
    status: OrderStatus, refund: Refusal | None, cancellation: Refusal | None
) -> None:
    order = sample_order(status=status)
    assert order_refusal(order, datetime.now(UTC)) == refund
    assert cancellation_refusal(order) == cancellation
