"""One line for the whole workshop: every model call waits its turn under the provider's limit."""

import asyncio
import time
from collections import deque
from contextvars import ContextVar

from langchain_core.rate_limiters import BaseRateLimiter

# Set by whoever wants to hear about waiting. Gets the number of calls ahead, then None.
position_report: ContextVar = ContextVar("position_report", default=None)


class ModelQueue(BaseRateLimiter):
    """At most `per_minute` model calls in any window, first come first served."""

    def __init__(self, per_minute: int, window: float = 60.0):
        self.per_minute, self.window = per_minute, window
        self.started: deque = deque()  # when recent calls began
        self.line: list = []

    @property
    def waiting(self) -> int:
        return len(self.line)

    def _has_room(self) -> bool:
        while self.started and self.started[0] <= time.monotonic() - self.window:
            self.started.popleft()
        return len(self.started) < self.per_minute

    def acquire(self, *, blocking: bool = True) -> bool:
        raise NotImplementedError("the server only calls models asynchronously")

    async def aacquire(self, *, blocking: bool = True) -> bool:
        ticket, told = object(), None
        report = position_report.get()
        self.line.append(ticket)
        try:
            while True:
                ahead = self.line.index(ticket)
                if ahead == 0 and self._has_room():
                    break
                if not blocking:
                    return False
                if report and ahead != told:
                    report(ahead)
                    told = ahead
                await asyncio.sleep(min(0.5, self.window / 20))
            self.started.append(time.monotonic())
        finally:
            self.line.remove(ticket)
        if report and told is not None:
            report(None)
        return True
