"""Stops several allowed counts being compared to work out a small group.

If 215 patients take a drug and 214 of them also have a condition, both counts are large,
but together they describe one person. So each new group is compared with every group
already released, and is refused when the two differ by 1 to 9 patients.

A group is held as one integer with a bit for each patient, which makes comparing two quick.
"""
from threading import Lock

from .rules import MIN_GROUP


class History:
    def __init__(self):
        self.lock = Lock()  # held while a question is checked and recorded, so two cannot race
        self._released: set[int] = set()

    def release(self, group: int) -> bool:
        """Record the group and return True, or return False if it must not be shown."""
        if group.bit_count() < MIN_GROUP:
            return False
        if any(0 < (group ^ earlier).bit_count() < MIN_GROUP for earlier in self._released):
            return False
        self._released.add(group)
        return True
