"""Crash-safe QThread workers and WorkerMixin preventing 'QThread: Destroyed while thread is still running'."""

from __future__ import annotations

import threading
from typing import Any, Callable

from PySide6.QtCore import QThread, Signal

from mahsa.crash_logger import log_exception

# Module-level reaper keeps detached threads alive until they finish so Qt never aborts.
_REAPER: set["FunctionWorker"] = set()


class FunctionWorker(QThread):
    finished_result = Signal(object)
    failed = Signal(str)
    progress = Signal(int, str)

    def __init__(
        self,
        fn: Callable[..., Any],
        *args: Any,
        pass_progress: bool = False,
        cancel_event: threading.Event | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__()
        self._fn = fn
        self._args = args
        self._kwargs = dict(kwargs)
        self._pass_progress = pass_progress
        self.cancel_event = cancel_event or threading.Event()
        self._detached = False

    def _emit_progress(self, pct: int, msg: str) -> None:
        if not self._detached:
            self.progress.emit(int(pct), str(msg))

    def detach(self) -> None:
        self._detached = True
        self.cancel_event.set()
        self.blockSignals(True)

    def run(self) -> None:
        try:
            kwargs = dict(self._kwargs)
            if self._pass_progress:
                kwargs["progress_cb"] = self._emit_progress
            res = self._fn(*self._args, **kwargs)
            if not self._detached:
                self.finished_result.emit(res)
        except Exception as exc:
            log_exception(f"FunctionWorker:{getattr(self._fn, '__name__', 'task')}", exc)
            if not self._detached:
                self.failed.emit(str(exc))


class WorkerMixin:
    """Mixin for QDialog / QMainWindow providing safe tracked background execution."""

    def _ensure_worker_list(self) -> list[FunctionWorker]:
        if not hasattr(self, "_tracked_workers"):
            self._tracked_workers: list[FunctionWorker] = []
        return self._tracked_workers

    def run_bg(
        self,
        fn: Callable[..., Any],
        *args: Any,
        on_ok: Callable[[Any], None] | None = None,
        on_err: Callable[[str], None] | None = None,
        on_progress: Callable[[int, str], None] | None = None,
        on_done: Callable[[], None] | None = None,
        pass_progress: bool = False,
        cancel_event: threading.Event | None = None,
        **kwargs: Any,
    ) -> FunctionWorker:
        workers = self._ensure_worker_list()
        w = FunctionWorker(
            fn,
            *args,
            pass_progress=pass_progress,
            cancel_event=cancel_event,
            **kwargs,
        )
        workers.append(w)
        _REAPER.add(w)

        def _cleanup() -> None:
            if w in workers:
                workers.remove(w)
            _REAPER.discard(w)
            if on_done and not w._detached:
                try:
                    on_done()
                except Exception:
                    pass

        if on_ok:
            w.finished_result.connect(on_ok)
        if on_err:
            w.failed.connect(on_err)
        if on_progress:
            w.progress.connect(on_progress)
        w.finished.connect(_cleanup)
        w.start()
        return w

    def detach_all_workers(self) -> None:
        workers = self._ensure_worker_list()
        for w in list(workers):
            w.detach()
            if not w.isRunning():
                _REAPER.discard(w)
        workers.clear()
