import pytest

from src.agent import tools
from src.dsa.orders import Order, OrderQueue

DAY = "2026-12-05"


@pytest.fixture(autouse=True)
def back_to_memory():
    yield
    tools.reset(":memory:")  # leave the shared tools module on a blank in-memory shop


def make_order(db, customer="ana", flower="rosas rojas", hour=10):
    quote = tools.make_bouquet(500, flower)
    assert tools.create_order(customer, quote["quote_id"], DAY, hour)["created"]
    return quote


def test_order_stock_and_slot_survive_restart(tmp_path):
    db = str(tmp_path / "shop.db")
    tools.reset(db)
    quote = make_order(db)
    tools.reset(db)  # simulates closing and reopening the app
    order = tools.orders.peek()
    assert (order.customer, order.description) == ("ana", quote["description"])
    assert tools.catalog.get(1).stock == 60 - 19
    assert tools.slots.free_spots(DAY, 10) == 2


def test_order_ids_continue_after_restart(tmp_path):
    db = str(tmp_path / "shop.db")
    tools.reset(db)
    make_order(db, "ana", hour=10)
    tools.reset(db)
    quote = tools.make_bouquet(300, "girasol")
    assert tools.create_order("luis", quote["quote_id"], DAY, 12)["order_id"] == 2


def test_queue_order_is_kept_after_restart(tmp_path):
    db = str(tmp_path / "shop.db")
    tools.reset(db)
    make_order(db, "late", "girasol", hour=16)
    make_order(db, "early", "tulipan", hour=10)
    tools.reset(db)
    assert [o.customer for o in tools.orders.upcoming(2)] == ["early", "late"]


def test_alerts_survive_restart(tmp_path):
    db = str(tmp_path / "shop.db")
    tools.reset(db)
    tools.notify_owner("cliente pidió una persona")
    tools.reset(db)
    assert tools.owner_alerts == ["cliente pidió una persona"]


def test_fresh_database_starts_with_sample_stock(tmp_path):
    tools.reset(str(tmp_path / "new.db"))
    assert tools.catalog.get(1).stock == 60
    assert len(tools.orders) == 0


def test_restore_keeps_ids_increasing():
    queue = OrderQueue()
    queue.restore(Order(7, "ana", "rosas", 100, DAY, 10))
    assert queue.add("luis", "lirios", 100, DAY, 12).id == 8
