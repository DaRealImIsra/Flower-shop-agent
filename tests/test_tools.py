import pytest

from src.agent import tools

DAY = "2026-12-05"


@pytest.fixture(autouse=True)
def fresh_shop():
    tools.reset(":memory:")
    tools.slots.capacity = 1


def test_order_matches_the_quote():
    quote = tools.make_bouquet(500, "lirios")
    order = tools.create_order("ana", quote["quote_id"], DAY, 10)
    assert order["created"] and order["description"] == quote["description"]
    assert tools.orders.peek().description == quote["description"]


def test_order_reduces_stock():
    quote = tools.make_bouquet(500, "rosas rojas")
    tools.create_order("ana", quote["quote_id"], DAY, 10)
    assert tools.catalog.get(1).stock == 60 - 19


def test_quote_can_only_be_used_once():
    quote = tools.make_bouquet(500, "rosas rojas")
    assert tools.create_order("ana", quote["quote_id"], DAY, 10)["created"]
    assert not tools.create_order("ana", quote["quote_id"], DAY, 12)["created"]


def test_unknown_quote_is_rejected():
    assert not tools.create_order("ana", 999, DAY, 10)["created"]


def test_full_slot_is_rejected():
    first = tools.make_bouquet(300, "girasol")
    second = tools.make_bouquet(300, "tulipan")
    assert tools.create_order("ana", first["quote_id"], DAY, 10)["created"]
    assert not tools.create_order("luis", second["quote_id"], DAY, 10)["created"]


def test_weekday_is_computed_correctly():
    assert tools.date_text("2026-12-05") == "sábado 5 de diciembre"


def test_concurrent_orders_do_not_overbook_a_slot():
    import threading
    quotes = [tools.make_bouquet(200, "gerbera")["quote_id"] for _ in range(8)]
    results = []
    threads = [threading.Thread(target=lambda q=q: results.append(
        tools.create_order("x", q, DAY, 10)["created"])) for q in quotes]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results.count(True) == 1  # capacity is 1 in these tests
