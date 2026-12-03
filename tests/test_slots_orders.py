from src.dsa.orders import OrderQueue
from src.dsa.slots import DeliverySlots

DAY = "2026-12-03"


# --- slots -----------------------------------------------------------------

def test_next_available_from_afternoon():
    assert DeliverySlots().next_available(DAY, from_hour=12) == (12, 14)


def test_next_available_skips_full_window():
    slots = DeliverySlots(capacity=1)
    slots.book(DAY, 12)
    assert slots.next_available(DAY, from_hour=12) == (14, 16)


def test_next_available_none_when_nothing_left():
    assert DeliverySlots().next_available(DAY, from_hour=21) is None


def test_book_fails_when_window_is_full():
    slots = DeliverySlots(capacity=2)
    assert slots.book(DAY, 10) is True
    assert slots.book(DAY, 10) is True
    assert slots.book(DAY, 10) is False


def test_book_unknown_window():
    assert DeliverySlots().book(DAY, 11) is False


def test_dates_are_independent():
    slots = DeliverySlots(capacity=1)
    slots.book(DAY, 10)
    assert slots.next_available("2026-12-04", from_hour=10) == (10, 12)


def test_available_lists_only_open_windows():
    slots = DeliverySlots(capacity=1)
    slots.book(DAY, 16)
    assert (16, 18) not in slots.available(DAY, from_hour=14)
    assert (14, 16) in slots.available(DAY, from_hour=14)


# --- order queue -----------------------------------------------------------

def test_orders_come_out_in_delivery_order():
    queue = OrderQueue()
    queue.add("ana", "12 rosas", 300, "2026-12-04", 10)
    queue.add("luis", "girasoles", 200, "2026-12-03", 16)
    queue.add("sofia", "tulipanes", 250, "2026-12-03", 10)
    assert [queue.pop_next().customer for _ in range(3)] == ["sofia", "luis", "ana"]


def test_ids_increase():
    queue = OrderQueue()
    first = queue.add("ana", "rosas", 100, DAY, 10)
    second = queue.add("luis", "lirios", 100, DAY, 10)
    assert (first.id, second.id) == (1, 2)


def test_same_time_orders_keep_arrival_order():
    queue = OrderQueue()
    queue.add("ana", "rosas", 100, DAY, 10)
    queue.add("luis", "lirios", 100, DAY, 10)
    assert queue.pop_next().customer == "ana"


def test_peek_does_not_remove():
    queue = OrderQueue()
    queue.add("ana", "rosas", 100, DAY, 10)
    assert queue.peek().customer == "ana"
    assert len(queue) == 1


def test_empty_queue():
    queue = OrderQueue()
    assert queue.peek() is None
    assert queue.pop_next() is None


def test_upcoming_does_not_change_queue():
    queue = OrderQueue()
    queue.add("ana", "rosas", 100, DAY, 14)
    queue.add("luis", "lirios", 100, DAY, 10)
    assert [o.customer for o in queue.upcoming(2)] == ["luis", "ana"]
    assert len(queue) == 2
