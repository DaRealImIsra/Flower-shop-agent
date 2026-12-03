"""Order queue: a min-heap so the florist always sees the next delivery first."""

import heapq
from dataclasses import dataclass


@dataclass
class Order:
    id: int
    customer: str
    description: str
    total: float
    date: str        # "YYYY-MM-DD", so plain string comparison sorts correctly
    start_hour: int  # start of the delivery window


class OrderQueue:
    def __init__(self):
        self._heap = []   # entries: (date, start_hour, order_id, order)
        self._next_id = 1

    def add(self, customer: str, description: str, total: float,
            date: str, start_hour: int) -> Order:
        order = Order(self._next_id, customer, description, total, date, start_hour)
        self._next_id += 1
        # order_id is unique, so Python never has to compare two Order objects
        heapq.heappush(self._heap, (date, start_hour, order.id, order))
        return order

    def restore(self, order: Order) -> None:
        """Put a saved order back in the queue (used when the app restarts)."""
        heapq.heappush(self._heap, (order.date, order.start_hour, order.id, order))
        self._next_id = max(self._next_id, order.id + 1)

    def peek(self):
        """The next order to prepare, without removing it."""
        return self._heap[0][3] if self._heap else None

    def pop_next(self):
        """Remove and return the next order to prepare."""
        return heapq.heappop(self._heap)[3] if self._heap else None

    def upcoming(self, n: int = 10) -> list:
        """The next `n` orders in delivery order (the queue is not changed)."""
        return [entry[3] for entry in heapq.nsmallest(n, self._heap)]

    def __len__(self) -> int:
        return len(self._heap)
