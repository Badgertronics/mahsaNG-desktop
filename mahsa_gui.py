#!/usr/bin/env python3
"""MahsaNG Desktop launcher for Windows & Linux."""

from __future__ import annotations

import argparse
import signal
import sys


def _hide_windows_console() -> None:
    if sys.platform == "win32" and "--console" not in sys.argv and "--version" not in sys.argv and "--check-core" not in sys.argv:
        try:
            import ctypes

            hwnd = ctypes.windll.kernel32.GetConsoleWindow()
            if hwnd:
                ctypes.windll.user32.ShowWindow(hwnd, 0)  # SW_HIDE
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mahsang-desktop", description="MahsaNG Desktop VPN Client")
    parser.add_argument("uri", nargs="?", help="Optional config URI (vmess://, vless://, v2rayng://, mahsa://) to import")
    parser.add_argument("--version", action="store_true", help="Print version and exit")
    parser.add_argument("--check-core", action="store_true", help="Check Mahsa Xray-core binary status and exit")
    parser.add_argument("--console", action="store_true", help="Keep console window visible on Windows")
    args = parser.parse_args(argv)

    from mahsa import __app_name__, __version__

    if args.version:
        print(f"{__app_name__} v{__version__}")
        return 0

    if args.check_core:
        from mahsa.core.xray_manager import CoreManager
        from mahsa.storage import StorageManager

        mgr = CoreManager(StorageManager())
        print(f"Xray binary: {mgr.get_xray_binary() or 'Not installed'}")
        print(f"Xray version: {mgr.get_xray_version()}")
        return 0

    _hide_windows_console()

    from mahsa.crash_logger import install_crash_logger

    install_crash_logger()

    from PySide6.QtWidgets import QApplication
    from mahsa.ui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    app.setQuitOnLastWindowClosed(False)

    win = MainWindow()

    def _sig_handler(*_args) -> None:
        win.quit_app()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _sig_handler)
        except Exception:
            pass

    if args.uri:
        win.import_uri_text(args.uri)

    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
