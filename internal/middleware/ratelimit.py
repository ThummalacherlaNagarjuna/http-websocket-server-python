import threading
import time


class RateLimiter:
    def __init__(self, max_requests=60, window_seconds=10.0):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.lock = threading.Lock()
        self.hits = {}

    def allow(self, key):
        now = time.time()
        cutoff = now - self.window_seconds
        with self.lock:
            bucket = self.hits.get(key)
            if bucket is None:
                bucket = []
                self.hits[key] = bucket
            else:
                bucket[:] = [t for t in bucket if t > cutoff]
            if len(bucket) >= self.max_requests:
                return False
            bucket.append(now)
            if len(self.hits) > 10000:
                self._prune(cutoff)
            return True

    def _prune(self, cutoff):
        for key in [k for k, v in self.hits.items() if not v or v[-1] <= cutoff]:
            del self.hits[key]
