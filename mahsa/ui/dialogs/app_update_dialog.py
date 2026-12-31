"""Application Update Dialog — checks GitHub Releases, detects already-downloaded updates, and installs cleanly."""

from __future__ import annotations

import os
import platform
import webbrowser
from pathlib import Path

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

from mahsa import __app_name__, __version__
from mahsa.i18n import tr, tr_help
from mahsa.services.updater import (
    GITHUB_RELEASES_URL,
    UpdateInfo,
    check_app_update,
    download_update_asset,
    find_cached_update_asset,
    is_frozen_app,
    launch_windows_self_update,
    open_downloaded_folder,
    verify_downloaded_asset,
)
from mahsa.ui.icons import get_icon
from mahsa.ui.widgets.modern_controls import HelpBadge
from mahsa.ui.widgets.spinner import SpinnerWidget
from mahsa.ui.workers import WorkerMixin


class AppUpdateDialog(QDialog, WorkerMixin):
    progress_sig = Signal(int, int, str)

    def __init__(self, update_info: UpdateInfo | None = None, parent=None) -> None:
        super().__init__(parent)
        lang = getattr(getattr(getattr(parent, "storage", None), "settings", None), "language", "en")
        self._lang = lang
        self.setWindowTitle(f"{tr('app_title', lang)} — {tr('app_update_title', lang)}")
        self.resize(560, 440)
        self._info: UpdateInfo | None = update_info
        self._downloaded_path: Path | None = None

        root = QVBoxLayout(self)
        root.setSpacing(10)

        hdr = QHBoxLayout()
        self.spinner = SpinnerWidget(20, "#34d399", self)
        self.lbl_title = QLabel(tr("lbl_current_version", lang).format(version=__version__))
        self.lbl_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #34d399;")
        hdr.addWidget(self.spinner)
        hdr.addWidget(self.lbl_title, 1)
        hdr.addWidget(HelpBadge(tr_help("app_update", lang), self))
        root.addLayout(hdr)

        self.lbl_status = QLabel("Checking GitHub for the latest release...")
        self.lbl_status.setWordWrap(True)
        root.addWidget(self.lbl_status)

        self.changelog_view = QTextBrowser()
        self.changelog_view.setOpenExternalLinks(True)
        self.changelog_view.setPlaceholderText("Release notes will appear here.")
        root.addWidget(self.changelog_view, 1)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setVisible(False)
        root.addWidget(self.progress)

        btn_row = QHBoxLayout()
        self.btn_recheck = QPushButton(get_icon("refresh", "#94a3b8", 16), f" {tr('btn_check_again', lang)}")
        self.btn_recheck.clicked.connect(self._start_check)

        self.btn_github = QPushButton(get_icon("globe", "#38bdf8", 16), f" {tr('btn_open_github', lang)}")
        self.btn_github.clicked.connect(self._open_release_page)

        self.btn_download = QPushButton(get_icon("download", "#ffffff", 16), f" {tr('btn_download_update', lang)}")
        self.btn_download.setObjectName("primaryBtn")
        self.btn_download.setEnabled(False)
        self.btn_download.clicked.connect(self._start_download)

        self.btn_close = QPushButton(tr("btn_close", lang))
        self.btn_close.clicked.connect(self.accept)

        btn_row.addWidget(self.btn_recheck)
        btn_row.addWidget(self.btn_github)
        btn_row.addStretch(1)
        btn_row.addWidget(self.btn_download)
        btn_row.addWidget(self.btn_close)
        root.addLayout(btn_row)

        self.progress_sig.connect(self._on_progress_ui)

        if self._info is not None:
            self._apply_info(self._info)
        else:
            self._start_check()

    def _start_check(self) -> None:
        self.spinner.start()
        self.btn_recheck.setEnabled(False)
        self.btn_download.setEnabled(False)
        self.lbl_status.setText("Checking GitHub Releases...")
        self.run_bg(
            check_app_update,
            on_ok=self._on_check_done,
            on_err=self._on_check_err,
        )

    def _on_check_done(self, info: UpdateInfo | None) -> None:
        self.spinner.stop()
        self.btn_recheck.setEnabled(True)
        if info is None:
            self.lbl_status.setText("Could not retrieve release information.")
            return
        self._info = info
        self._apply_info(info)

    def _on_check_err(self, err: str) -> None:
        self.spinner.stop()
        self.btn_recheck.setEnabled(True)
        self.lbl_status.setText(f"Update check failed: {err}")

    def _apply_info(self, info: UpdateInfo) -> None:
        lang = self._lang
        if info.has_update:
            self.lbl_title.setText(tr("lbl_update_available", lang).format(current=info.current_version, latest=info.latest_version))
            cached = find_cached_update_asset(info)
            if cached is not None:
                self._downloaded_path = cached
                self.lbl_status.setText(tr("lbl_already_downloaded", lang).format(name=cached.name))
                self.btn_download.setText(f" {tr('btn_install_downloaded', lang)}")
                self.btn_download.setEnabled(True)
            elif info.asset_url:
                self._downloaded_path = None
                size_mb = f" ({info.asset_size / (1024 * 1024):.1f} MB)" if info.asset_size else ""
                self.lbl_status.setText(tr("lbl_ready_download", lang).format(name=info.asset_name, size=size_mb))
                self.btn_download.setText(f" {tr('btn_download_update', lang)}")
                self.btn_download.setEnabled(True)
            else:
                self._downloaded_path = None
                self.lbl_status.setText("New version is available on GitHub Releases (open browser to download).")
                self.btn_download.setEnabled(False)
        else:
            self._downloaded_path = None
            self.lbl_title.setText(tr("lbl_up_to_date", lang).format(current=info.current_version))
            self.lbl_status.setText(f"{info.tag_name}")
            self.btn_download.setText(f" {tr('btn_download_update', lang)}")
            self.btn_download.setEnabled(False)

        self.changelog_view.setMarkdown(info.changelog or f"### {info.release_name}\n\nNo release notes provided.")

    def _open_release_page(self) -> None:
        url = self._info.html_url if self._info and self._info.html_url else GITHUB_RELEASES_URL
        webbrowser.open(url)

    def _start_download(self) -> None:
        if not self._info:
            return
        # If already downloaded & intact, skip straight to install!
        if self._downloaded_path and verify_downloaded_asset(self._downloaded_path, expected_size=self._info.asset_size):
            self._install_downloaded(self._downloaded_path)
            return
        if not self._info.asset_url:
            return
        self.spinner.start()
        self.progress.setVisible(True)
        self.progress.setValue(0)
        self.btn_download.setEnabled(False)
        self.btn_recheck.setEnabled(False)
        info = self._info

        def _work():
            return download_update_asset(
                info,
                progress_cb=lambda done, total, msg: self.progress_sig.emit(done, total, msg),
            )

        self.run_bg(
            _work,
            on_ok=self._on_download_done,
            on_err=self._on_download_err,
        )

    def _on_progress_ui(self, done: int, total: int, msg: str) -> None:
        self.lbl_status.setText(msg)
        if total > 0:
            self.progress.setRange(0, 100)
            self.progress.setValue(min(100, int(done * 100 / total)))
        else:
            self.progress.setRange(0, 0)

    def _on_download_done(self, path: Path) -> None:
        self.spinner.stop()
        self.progress.setRange(0, 100)
        self.progress.setValue(100)
        self._downloaded_path = path
        self.btn_recheck.setEnabled(True)
        self.btn_download.setText(" Install Downloaded Update")
        self.btn_download.setEnabled(True)
        self._install_downloaded(path)

    def _install_downloaded(self, path: Path) -> None:
        if platform.system().lower().startswith("win") and is_frozen_app() and path.suffix.lower() == ".zip":
            ans = QMessageBox.question(
                self,
                "Install Update",
                f"Ready to install {path.name}.\n\nClose MahsaNG Desktop, apply the update, and relaunch automatically?",
            )
            if ans == QMessageBox.StandardButton.Yes:
                ok, msg = launch_windows_self_update(path)
                if ok:
                    self.accept()
                    parent = self.parent()
                    if parent is not None and hasattr(parent, "quit_app"):
                        parent.quit_app()
                    else:
                        QApplication.quit()
                    QApplication.processEvents()
                    QTimer.singleShot(150, lambda: os._exit(0))
                    return
                QMessageBox.warning(self, "Update", msg)
            else:
                open_downloaded_folder(path)
            return

        QMessageBox.information(
            self,
            "Update Downloaded",
            f"Saved update package to:\n{path}\n\nOpening the download folder so you can install it.",
        )
        try:
            open_downloaded_folder(path)
        except Exception:
            pass

    def _on_download_err(self, err: str) -> None:
        self.spinner.stop()
        self.progress.setVisible(False)
        self.btn_download.setEnabled(True)
        self.btn_recheck.setEnabled(True)
        self.lbl_status.setText(f"Download failed: {err}")
        QMessageBox.warning(self, "Download Failed", err)
