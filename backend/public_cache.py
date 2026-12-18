"""Process-local public listing cache. No accounts or search results."""
from collections import OrderedDict
from concurrent.futures import Future
from threading import RLock
from time import monotonic


class PublicCache:
    def __init__(self, limit, ttl):
        self.limit, self.ttl = limit, ttl
        self.entries = OrderedDict()
        self.pending = {}
        self.lock = RLock()

    def peek(self, key):
        with self.lock:
            entry = self.entries.get(key)
            if entry is None:
                return None
            expires, value = entry
            if expires <= monotonic():
                del self.entries[key]
                return None
            self.entries.move_to_end(key)
            return value

    def get(self, key, load, cacheable):
        with self.lock:
            hit = self.peek(key)
            if hit is not None:
                return hit
            future = self.pending.get(key)
            owner = future is None
            if owner:
                future = self.pending[key] = Future()
        if not owner:
            return future.result()
        try:
            value = load()
            if cacheable(value):
                with self.lock:
                    self.entries[key] = monotonic() + self.ttl, value
                    if len(self.entries) > self.limit:
                        self.entries.popitem(last=False)
            future.set_result(value)
            return value
        except BaseException as exc:
            future.set_exception(exc)
            raise
        finally:
            with self.lock:
                del self.pending[key]
