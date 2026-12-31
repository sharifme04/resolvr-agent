from resolvr.api.rate_limit import RateLimit, client_network


def test_a_limit_is_for_each_address_and_ends_with_its_window() -> None:
    now = 0.0
    limit = RateLimit(maximum=2, seconds=60, clock=lambda: now)
    assert [limit.allows("a") for _ in range(3)] == [True, True, False]
    assert limit.allows("b")
    now = 60.0
    assert limit.allows("a")


def test_one_ipv6_network_counts_as_one_visitor() -> None:
    assert client_network("2001:db8::1") == client_network("2001:db8::ffff:1")
    assert client_network("2001:db8::1") != client_network("2001:db8:0:1::1")
    assert client_network("192.0.2.1") != client_network("192.0.2.2")
