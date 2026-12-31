"""Automatic GitHub Release Update Checker & In-App Downloader for MahsaNG Desktop."""

from __future__ import annotations

import os
import platform
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import requests

from mahsa import __repo__, __version__

GITHUB_API_LATEST = f"https://api.github.com/repos/{__repo__}/releases/latest"
GITHUB_RELEASES_URL = f"https://github.com/{__repo__}/releases"


@dataclass
class UpdateInfo:
    current_version: str
    latest_version: str
    tag_name: str
    release_name: str
    changelog: str
    html_url: str
    asset_name: str = ""
    asset_url: str = ""
    asset_size: int = 0
    published_at: str = ""

    @property
    def has_update(self) -> bool:
        return is_newer_version(self.latest_version, self.current_version)


def parse_semver(version: str) -> tuple[int, int, int]:
    """Parse a semantic version string like 'v1.2.3-beta' into (major, minor, patch)."""
    m = re.search(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?", (version or "").strip())
    if not m:
        return (0, 0, 0)
    return (
        int(m.group(1) or 0),
        int(m.group(2) or 0),
        int(m.group(3) or 0),
    )


def is_newer_version(latest: str, current: str) -> bool:
    """Return True iff `latest` is strictly greater than `current`."""
    return parse_semver(latest) > parse_semver(current)


def select_release_asset(
    assets: list[dict],
    sys_name: str | None = None,
    machine: str | None = None,
) -> dict | None:
    """Pick the best matching GitHub release asset for the current OS and CPU architecture."""
    os_name = (sys_name or platform.system()).lower()
    arch = (machine or platform.machine()).lower()
    is_arm = any(k in arch for k in ("arm64", "aarch64"))

    if not assets:
        return None

    if "windows" in os_name:
        for a in assets:
            n = str(a.get("name", "")).lower()
            if "windows" in n and n.endswith(".zip"):
                return a
        for a in assets:
            n = str(a.get("name", "")).lower()
            if n.endswith(".exe") or n.endswith(".zip"):
                return a
        return None

    if "linux" in os_name:
        arch_tokens = ("arm64", "aarch64") if is_arm else ("amd64", "x86_64", "x64")
        # Prefer .deb on Debian/Ubuntu-like systems if dpkg exists, otherwise .tar.gz
        prefer_deb = Path("/usr/bin/dpkg").exists() or Path("/bin/dpkg").exists()
        exts = (".deb", ".tar.gz") if prefer_deb else (".tar.gz", ".deb")
        for ext in exts:
            for a in assets:
                n = str(a.get("name", "")).lower()
                if "linux" in n and n.endswith(ext) and any(t in n for t in arch_tokens):
                    return a
        for a in assets:
            n = str(a.get("name", "")).lower()
            if "linux" in n and (n.endswith(".tar.gz") or n.endswith(".deb")):
                return a
        return None

    return None


def check_app_update(
    current_version: str = __version__,
    timeout: float = 10.0,
) -> UpdateInfo | None:
    """Query GitHub Releases API and return UpdateInfo if reachable (raises on network failure)."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"MahsaNG-Desktop/{current_version}",
    }
    resp = requests.get(GITHUB_API_LATEST, headers=headers, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()

    tag_name = str(data.get("tag_name", "")).strip()
    latest_ver = tag_name.lstrip("vV")
    assets = data.get("assets") or []
    best = select_release_asset(assets)

    return UpdateInfo(
        current_version=current_version.lstrip("vV"),
        latest_version=latest_ver,
        tag_name=tag_name or f"v{latest_ver}",
        release_name=str(data.get("name") or tag_name),
        changelog=str(data.get("body") or "").strip(),
        html_url=str(data.get("html_url") or GITHUB_RELEASES_URL),
        asset_name=str(best.get("name", "")) if best else "",
        asset_url=str(best.get("browser_download_url", "")) if best else "",
        asset_size=int(best.get("size", 0)) if best else 0,
        published_at=str(data.get("published_at", "")),
    )


def download_update_asset(
    info: UpdateInfo,
    dest_dir: Path | None = None,
    progress_cb: Callable[[int, int, str], None] | None = None,
    timeout: float = 60.0,
) -> Path:
    """Stream-download the release asset to dest_dir (defaults to temp dir)."""
    if not info.asset_url:
        raise RuntimeError("No downloadable package asset found for this platform.")
    target_dir = dest_dir or Path(tempfile.gettempdir()) / "MahsaNG-Update"
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = info.asset_name or f"MahsaNG-Desktop-{info.tag_name}.zip"
    out_path = target_dir / filename

    if progress_cb:
        progress_cb(0, info.asset_size or 100, f"Downloading {filename}...")

    with requests.get(info.asset_url, stream=True, timeout=timeout) as resp:
        resp.raise_for_status()
        total = int(resp.headers.get("content-length") or info.asset_size or 0)
        done = 0
        with out_path.open("wb") as fh:
            for chunk in resp.iter_content(chunk_size=131072):
                if not chunk:
                    continue
                fh.write(chunk)
                done += len(chunk)
                if progress_cb:
                    progress_cb(done, total, f"Downloading {filename}...")

    if progress_cb:
        progress_cb(total or 100, total or 100, "Download complete.")
    return out_path


def is_frozen_app() -> bool:
    """Return True if running as a packaged PyInstaller binary."""
    return bool(getattr(sys, "frozen", False))


def launch_windows_self_update(zip_path: Path) -> tuple[bool, str]:
    """On Windows packaged installs, spawn a detached PowerShell updater that replaces files & relaunches."""
    if not platform.system().lower().startswith("win"):
        return False, "Windows self-updater only runs on Windows."
    if not is_frozen_app():
        return False, f"Downloaded to {zip_path}. Extract manually when running from Python source."

    app_dir = Path(sys.executable).resolve().parent
    exe_name = Path(sys.executable).name
    pid = os.getpid()
    ps_script = Path(tempfile.gettempdir()) / "mahsang_self_update.ps1"

    script_body = f"""$ErrorActionPreference = 'Stop'
$pidToWait = {pid}
$zipPath = '{str(zip_path).replace("'", "''")}'
$targetDir = '{str(app_dir).replace("'", "''")}'
$exeName = '{exe_name}'
$stageDir = Join-Path $env:TEMP ('MahsaNG_Stage_' + [guid]::NewGuid().ToString('N'))

for ($i = 0; $i -lt 30; $i++) {{
    if (-not (Get-Process -Id $pidToWait -ErrorAction SilentlyContinue)) {{ break }}
    Start-Sleep -Milliseconds 500
}}

Expand-Archive -Path $zipPath -DestinationPath $stageDir -Force
$src = $stageDir
$nested = Get-ChildItem -Path $stageDir -Directory
if ($nested.Count -eq 1 -and (Test-Path (Join-Path $nested[0].FullName $exeName))) {{
    $src = $nested[0].FullName
}}

Copy-Item -Path (Join-Path $src '*') -Destination $targetDir -Recurse -Force
Remove-Item -Path $stageDir -Recurse -Force -ErrorAction SilentlyContinue
Start-Process -FilePath (Join-Path $targetDir $exeName)
"""
    ps_script.write_text(script_body, encoding="utf-8")
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_script)],
        creationflags=creationflags,
    )
    return True, "Updater launched. MahsaNG Desktop will restart automatically."


def open_downloaded_folder(file_path: Path) -> None:
    """Open the folder containing the downloaded update archive in the OS file manager."""
    folder = file_path.parent
    sys_name = platform.system().lower()
    if "windows" in sys_name:
        subprocess.Popen(["explorer", f"/select,{file_path}"])
    elif "darwin" in sys_name:
        subprocess.Popen(["open", "-R", str(file_path)])
    else:
        subprocess.Popen(["xdg-open", str(folder)])
