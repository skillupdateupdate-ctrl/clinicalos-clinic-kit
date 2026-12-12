import time, math, threading, uuid, hashlib
from collections import deque, OrderedDict
from contextlib import contextmanager


class TokenBucket:
    def __init__(self, capacity=8, rate=0.2):
        self.capacity, self.rate = capacity, rate
        self.clients = OrderedDict()
        self.lock = threading.Lock()

    def take(self, client, now=None):
        key = hashlib.sha256(str(client).encode()).digest()
        with self.lock:
            t = time.monotonic() if now is None else now
            remaining, last = self.clients.pop(key, (self.capacity, t))
            available = min(self.capacity, remaining + (t - last) * self.rate)
            wait = 0 if available >= 1 else math.ceil((1 - available) / self.rate)
            self.clients[key] = (available if wait else available - 1, t)
            if len(self.clients) > 10000:
                self.clients.popitem(last=False)
            return wait


class Signals:
    def __init__(self):
        self.samples = deque(maxlen=2000)
        self.lock = threading.Lock()

    def record(self, ms, status, trace):
        with self.lock:
            self.samples.append(
                dict(trace=trace, ms=round(ms, 3), status=status, at=time.time())
            )

    @contextmanager
    def request(self):
        start = time.perf_counter()
        r = {"trace": uuid.uuid4().hex, "status": "ok"}
        try:
            yield r
        except Exception:
            r["status"] = "error"
            raise
        finally:
            self.record(1000 * (time.perf_counter() - start), r["status"], r["trace"])

    def summary(self):
        with self.lock:
            rows = list(self.samples)
        latency = sorted(i["ms"] for i in rows)
        n = len(rows)

        def p(q):
            return latency[math.ceil(n * q) - 1] if n else 0

        return dict(
            p50=p(0.5),
            p99=p(0.99),
            rpm=sum(i["at"] > time.time() - 60 for i in rows),
            errors=sum(i["status"] == "error" for i in rows) / max(1, n),
            throttled=sum(i["status"] == "limited" for i in rows),
            recent=rows[-8:][::-1],
        )


bucket = TokenBucket()
signals = Signals()
