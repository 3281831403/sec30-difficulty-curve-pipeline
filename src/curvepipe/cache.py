"""Bounded store for assembled result lists.

The store is keyed by an opaque key the caller builds.  When the store is full
the least recently used resident is evicted, so a burst of distinct conditions
cannot grow it without bound and the same sequence of conditions always ends
in the same resident set.  Capacity zero means nothing is ever retained.

Values are copied on the way in and on the way out, so a caller mutating a
returned list cannot poison a later answer.
"""

from __future__ import annotations

from collections import OrderedDict
from copy import deepcopy


class Cache:
    """A small key/value store with a bounded resident count."""

    def __init__(self, capacity=8):
        capacity = int(capacity)
        self.capacity = capacity if capacity > 0 else 0
        self._data = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key):
        if key in self._data:
            self.hits += 1
            self._data.move_to_end(key)
            return deepcopy(self._data[key])
        self.misses += 1
        return None

    def put(self, key, value):
        if self.capacity == 0:
            return
        if key in self._data:
            self._data.move_to_end(key)
        else:
            self._data[key] = None
            if len(self._data) > self.capacity:
                self._data.popitem(last=False)
        self._data[key] = deepcopy(value)

    def stats(self):
        return {
            "hits": self.hits,
            "misses": self.misses,
            "size": len(self._data),
        }

    def keys(self):
        return sorted(repr(key) for key in self._data)
