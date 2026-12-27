"""Bounded background execution and latest-request guards for the Tkinter UI.

Workers never call Tk directly. Results are marshalled through the app's UI
queue, and shutdown cancels work that has not started yet.
"""
from __future__ import annotations

import threading
import traceback
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Callable


class RequestGate:
    """Reject stale results when a user starts a newer refresh/action."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._generation = 0

    def next(self) -> int:
        with self._lock:
            self._generation += 1
            return self._generation

    def is_current(self, generation: int) -> bool:
        with self._lock:
            return generation == self._generation

    def invalidate(self) -> None:
        with self._lock:
            self._generation += 1


class TaskRunner:
    """Small bounded worker pool whose callbacks always return to the UI thread."""

    def __init__(self, post: Callable[[Callable[[], None]], None], *,
                 workers: int = 4, max_pending: int = 16,
                 is_closing: Callable[[], bool] | None = None) -> None:
        self._post = post
        self._is_closing = is_closing or (lambda: False)
        self._pool = ThreadPoolExecutor(
            max_workers=max(1, int(workers)),
            thread_name_prefix="sightware-ui")
        self._slots = threading.BoundedSemaphore(max(1, int(max_pending)))
        self._lock = threading.Lock()
        self._closed = False

    def _dispatch(self, callback: Callable[[], None]) -> None:
        with self._lock:
            if self._closed:
                return
        try:
            if not self._is_closing():
                self._post(callback)
        except Exception:
            # The root window may already be closing. A worker must never
            # attempt to recover by calling Tk directly.
            pass

    def submit(self, work: Callable[[], object],
               on_done: Callable[[object], None],
               on_error: Callable[[str], None] | None = None) -> Future | None:
        with self._lock:
            if self._closed:
                return None

        if not self._slots.acquire(blocking=False):
            message = "Sightware is busy. Please wait for a task to finish and try again."
            if on_error:
                self._dispatch(lambda: on_error(message))
            return None

        try:
            future = self._pool.submit(work)
        except RuntimeError:
            self._slots.release()
            return None

        def completed(done: Future) -> None:
            self._slots.release()
            if done.cancelled():
                return
            try:
                result = done.result()
            except Exception as exc:
                detail = "".join(traceback.format_exception(
                    type(exc), exc, exc.__traceback__, limit=3))
                if on_error:
                    self._dispatch(lambda detail=detail: on_error(detail))
                return
            self._dispatch(lambda result=result: on_done(result))

        future.add_done_callback(completed)
        return future

    def shutdown(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
        self._pool.shutdown(wait=False, cancel_futures=True)
