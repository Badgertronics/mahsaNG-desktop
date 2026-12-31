"""Reusable QThread worker helpers for non-blocking background tasks."""

from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import QThread, Signal


class FunctionWorker(QThread):
    finished_result = Signal(object)
    failed = Signal(str)
    progress = Signal(int, str)

    def __init__(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        super().__init__()
        self._fn = fn
        self._args = args
        self._kwargs = kwargs

    def run(self) -> None:
        try:
            res = self._fn(*self._args, **self._kwargs)
            self.finished_result.emit(res)
        except Exception as exc:
            self.failed.emit(str(exc))
