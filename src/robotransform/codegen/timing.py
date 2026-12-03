"""Scheduling support copied into fully generated rpclpy bundles."""
import json
import threading
import time
from functools import partial


class TimedNode:
    def __init__(self, *, config):
        super().__init__(config=config)
        self._timing_lock = threading.Lock()
        self._timing_closed = False
        self._timing_token = 0
        self._wait = None
        self._guard_check = None
        self._during_wait = None
        self._during_started = False
        self._during_resume = None
        self._clocks = {}
        self._entries = {}

    def _initialize_time(self):
        self._started_at = time.monotonic()

    def _entered_phase(self, previous, phase):
        now = time.monotonic()
        parts = phase.split("__")
        for index in range(len(parts)):
            name = "__".join(parts[:index + 1])
            if previous is None or not (previous == name or previous.startswith(name + "__")):
                self._entries[name] = now

    def _reset_clock(self, name):
        self._clocks[name] = time.monotonic()

    def _since(self, name):
        return time.monotonic() - self._clocks.get(name, self._started_at)

    def _since_entry(self, name):
        return time.monotonic() - self._entries.get(name, self._started_at)

    def _schedule(self, slot, delay, callback):
        if (isinstance(delay, bool) or not isinstance(delay, (int, float))
                or not 0 <= delay <= threading.TIMEOUT_MAX):
            raise ValueError(f"Invalid RoboChart duration in seconds: {delay!r}")
        with self._timing_lock:
            if self._timing_closed or getattr(self, slot) is not None:
                return
            self._timing_token += 1
            token = self._timing_token
            timer = threading.Timer(delay, self._publish_timer, args=(slot, token))
            timer.daemon = True
            setattr(self, slot, (token, timer, callback))
            timer.start()

    def _publish_timer(self, slot, token):
        with self._timing_lock:
            current = getattr(self, slot)
            if not self._timing_closed and current is not None and current[0] == token:
                self.publish_event(self._scope + "/timer", {"slot": slot, "token": token})

    def _on_timer(self, message):
        try:
            envelope = json.loads(message)
        except (TypeError, ValueError):
            return
        if not isinstance(envelope, dict) or envelope.get("slot") not in ("_wait", "_guard_check", "_during_wait"):
            return
        slot = envelope["slot"]
        with self._timing_lock:
            current = getattr(self, slot)
            if self._timing_closed or current is None or current[0] != envelope.get("token"):
                return
            setattr(self, slot, None)
            callback = current[2]
        callback()

    def _cancel_timer(self, slot):
        with self._timing_lock:
            current = getattr(self, slot)
            if current is not None:
                current[1].cancel()
                setattr(self, slot, None)

    def _cancel_guard_check(self):
        self._cancel_timer("_guard_check")

    def _cancel_during(self):
        self._cancel_timer("_during_wait")
        self._during_started = False
        self._during_resume = None

    def _queue_during(self, callback=None):
        if not self._timing_closed:
            self._during_resume = callback
            self.publish_event(self._scope + "/continue/" + self._phase)

    def _schedule_during(self, delay, callback):
        self._schedule("_during_wait", delay, partial(self._queue_during, callback))

    def _continue_during(self, start):
        if self._timing_closed:
            return
        if not self._during_started:
            self._during_started = True
            return start()
        resume = self._during_resume
        if resume is not None:
            self._during_resume = None
            return resume()

    def _run_operation(self, operation, resume, *, during=False):
        try:
            delay = next(operation)
        except StopIteration:
            if during:
                return self._queue_during(resume)
            return resume()
        if during:
            self._schedule_during(delay, partial(self._run_operation, operation, resume, during=True))
        else:
            self._schedule("_wait", delay, partial(self._run_operation, operation, resume))

    def shutdown(self):
        with self._timing_lock:
            self._timing_closed = True
            for slot in ("_wait", "_guard_check", "_during_wait"):
                current = getattr(self, slot)
                if current is not None:
                    current[1].cancel()
                    setattr(self, slot, None)
        super().shutdown()
