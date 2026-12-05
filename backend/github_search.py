"""Bounded, process-local GitHub search cache and upstream request budget."""
from collections import OrderedDict, deque
from math import ceil
from threading import Lock
from time import monotonic, time

from fastapi import HTTPException


class SearchCache:
    def __init__(self, ttl=600, stale_ttl=3600, capacity=128, clock=monotonic, wall=time):
        self.ttl, self.stale_ttl, self.capacity = ttl, stale_ttl, capacity
        self.clock, self.wall = clock, wall
        self.lock = Lock()
        self.entries = OrderedDict()
        self.calls = deque()
        self.cooldown = 0

    def clear(self):
        with self.lock:
            self.entries.clear()
            self.calls.clear()
            self.cooldown = 0

    def defer(self, headers):
        # Called by the loader while get() holds the lock.
        delays = []
        for key, offset in [('retry-after', 0), ('x-ratelimit-reset', self.wall())]:
            if key == 'x-ratelimit-reset' and headers.get('x-ratelimit-remaining') != '0':
                continue
            try:
                delays.append(max(1, int(headers[key]) - offset))
            except (KeyError, ValueError, TypeError):
                pass
        self.cooldown = max(self.cooldown, self.clock() + (max(delays) if delays else 60))
        return max(1, ceil(self.cooldown - self.clock()))

    def get(self, key, loader, authenticated):
        # Serializes upstream searches, including identical concurrent requests.
        with self.lock:
            now = self.clock()
            entry = self.entries.get(key)
            if entry is not None:
                self.entries.move_to_end(key)
                if now - entry[0] < self.ttl:
                    return entry[1], entry[2], False
            def fallback(exc):
                if entry is not None and self.clock() - entry[0] < self.stale_ttl:
                    return entry[1], entry[2], True
                raise exc
            while self.calls and self.calls[0] <= now - 60:
                self.calls.popleft()
            delay = max(0, self.cooldown - now)
            if len(self.calls) >= (24 if authenticated else 8):
                delay = max(delay, 60 - (now - self.calls[0]))
            if delay > 0:
                seconds = max(1, ceil(delay))
                return fallback(HTTPException(503, f'GitHub search temporarily limited. Try again in {seconds} seconds.', headers={'Retry-After': str(seconds)}))
            self.calls.append(now)
            try:
                data, timestamp = loader()
            except HTTPException as exc:
                if exc.status_code in (502, 503) and exc.detail != 'GitHub credentials rejected. Check the backend token.':
                    return fallback(exc)
                raise
            self.entries[key] = (self.clock(), data, timestamp)
            self.entries.move_to_end(key)
            while len(self.entries) > self.capacity:
                self.entries.popitem(last=False)
            return data, timestamp, False
