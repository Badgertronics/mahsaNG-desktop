"""Global crash logger capturing Python, background thread, Qt, and C++/faulthandler crashes."""

from __future__ import annotations

import datetime
import faulthandler
import sys
import threading
import traceback
from pathlib import Path
from typing import TextIO

from mahsa.storage import get_default_data_dir

_FAULT_FILE: TextIO | None = None
_INSTALLED = False


def get_crash_log_path(data_dir: Path | None = None) -> Path:
    base = Path(data_dir) if data_dir else get_default_data_dir()
    log_dir = base / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir / "crash.log"


def _append_log(header: str, body: str, data_dir: Path | None = None) -> None:
    try:
        path = get_crash_log_path(data_dir)
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(path, "a", encoding="utf-8", errors="replace") as fh:
            fh.write(f"\n=== [{ts}] {header} ===\n{body.rstrip()}\n")
    except Exception:
        pass


def log_exception(context: str, exc: BaseException, data_dir: Path | None = None) -> None:
    tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    _append_log(f"EXCEPTION ({context})", tb, data_dir=data_dir)


def read_crash_log(data_dir: Path | None = None, max_bytes: int = 200_000) -> str:
    path = get_crash_log_path(data_dir)
    if not path.exists():
        return ""
    try:
        data = path.read_bytes()
        if len(data) > max_bytes:
            data = data[-max_bytes:]
        return data.decode("utf-8", errors="replace")
    except OSError:
        return ""


def clear_crash_log(data_dir: Path | None = None) -> None:
    path = get_crash_log_path(data_dir)
    try:
        path.write_text("", encoding="utf-8")
    except OSError:
        pass


def install_crash_logger(data_dir: Path | None = None) -> Path:
    """Install sys, threading, faulthandler, and Qt message crash hooks."""
    global _FAULT_FILE, _INSTALLED
    path = get_crash_log_path(data_dir)
    if _INSTALLED:
        return path
    _INSTALLED = True

    try:
        _FAULT_FILE = open(path, "a", encoding="utf-8", buffering=1, errors="replace")
        faulthandler.enable(file=_FAULT_FILE, all_threads=True)
    except Exception:
        pass

    orig_excepthook = sys.excepthook

    def _sys_hook(exc_type, exc_value, exc_tb) -> None:
        tb = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        _append_log("UNHANDLED EXCEPTION", tb, data_dir=data_dir)
        orig_excepthook(exc_type, exc_value, exc_tb)

    sys.excepthook = _sys_hook

    orig_thread_hook = getattr(threading, "excepthook", None)

    def _thread_hook(args) -> None:
        tb = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
        name = getattr(args.thread, "name", "unknown")
        _append_log(f"THREAD EXCEPTION ({name})", tb, data_dir=data_dir)
        if orig_thread_hook:
            orig_thread_hook(args)

    threading.excepthook = _thread_hook

    try:
        from PySide6.QtCore import QtMsgType, qInstallMessageHandler

        def _qt_msg_handler(mode, context, message) -> None:
            if mode in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
                lvl = {
                    QtMsgType.QtWarningMsg: "QT_WARNING",
                    QtMsgType.QtCriticalMsg: "QT_CRITICAL",
                    QtMsgType.QtFatalMsg: "QT_FATAL",
                }.get(mode, "QT")
                _append_log(lvl, str(message), data_dir=data_dir)

        qInstallMessageHandler(_qt_msg_handler)
    except Exception:
        pass

    return path
