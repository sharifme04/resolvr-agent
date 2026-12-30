from datetime import UTC, datetime, timedelta

import pytest

from resolvr.demo.sample_shop import build_sample_shop
from resolvr.domain.shop import OrderStatus, Shop

NOW = datetime(2027, 1, 15, 12, tzinfo=UTC)


@pytest.fixture
def shop() -> Shop:
    return build_sample_shop(NOW)


def test_every_customer_has_an_order_and_every_order_a_customer(shop: Shop) -> None:
    customers = {customer.id for customer in shop.customers}
    assert {order.customer_id for order in shop.orders} == customers


def test_order_numbers_are_unique(shop: Shop) -> None:
    numbers = [order.number for order in shop.orders]
    assert len(set(numbers)) == len(numbers)


def test_only_delivered_orders_have_a_delivery_time_and_it_is_past(shop: Shop) -> None:
    for order in shop.orders:
        assert (order.delivered_at is not None) == (order.status is OrderStatus.DELIVERED)
        assert order.delivered_at is None or order.placed_at < order.delivered_at <= NOW


def test_an_order_total_is_the_sum_of_its_lines(shop: Shop) -> None:
    earbuds_and_case = shop.orders[0]
    assert earbuds_and_case.paid_minor == 145_000 + 35_000


def test_dates_follow_the_moment_of_opening() -> None:
    later = NOW + timedelta(days=100)
    first, second = build_sample_shop(NOW), build_sample_shop(later)
    assert second.orders[0].placed_at - first.orders[0].placed_at == timedelta(days=100)


def test_two_shops_share_no_ids() -> None:
    first, second = build_sample_shop(NOW), build_sample_shop(NOW)
    assert not {order.id for order in first.orders} & {order.id for order in second.orders}
