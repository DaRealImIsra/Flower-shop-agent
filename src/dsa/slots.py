"""Delivery slots: sorted time windows, binary search, limited capacity."""

from bisect import bisect_left

# (start_hour, end_hour) pairs
DEFAULT_WINDOWS = [(10, 12), (12, 14), (14, 16), (16, 18), (18, 20)]


class DeliverySlots:
    def __init__(self, windows=None, capacity: int = 3):
        self.windows = sorted(windows or DEFAULT_WINDOWS)  # sorted by start hour
        self.starts = [w[0] for w in self.windows]         # for binary search
        self.capacity = capacity                           # deliveries per window
        self.booked = {}                                   # hash map: (date, start) -> count

    def free_spots(self, date: str, start: int) -> int:
        return self.capacity - self.booked.get((date, start), 0)

    def next_available(self, date: str, from_hour: int = 0):
        """First window starting at or after `from_hour` with room, or None.

        Binary search jumps straight to the first candidate window, then we
        scan forward until one has free capacity.
        """
        i = bisect_left(self.starts, from_hour)
        for window in self.windows[i:]:
            if self.free_spots(date, window[0]) > 0:
                return window
        return None

    def available(self, date: str, from_hour: int = 0) -> list:
        """All windows starting at or after `from_hour` that still have room."""
        i = bisect_left(self.starts, from_hour)
        return [w for w in self.windows[i:] if self.free_spots(date, w[0]) > 0]

    def book(self, date: str, start: int) -> bool:
        """Reserve one spot in the window that starts at `start`."""
        if start not in self.starts or self.free_spots(date, start) <= 0:
            return False
        self.booked[(date, start)] = self.booked.get((date, start), 0) + 1
        return True
