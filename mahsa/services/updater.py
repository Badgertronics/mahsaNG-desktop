"""Automatic GitHub Release Update Checker, Verified Cache & Reliable Self-Updater for MahsaNG Desktop."""

from __future__ import annotations

import os
import platform
import re
import subprocess
import sys
import tempfile
import zipfile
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


def get_update_cache_dir() -> Path:
    d = Path(tempfile.gettempdir()) / "MahsaNG-Update"
    d.mkdir(parents=True, exist_ok=True)
    return d


def verify_downloaded_asset(path: Path, expected_size: int = 0) -> bool:
    """Verify that a cached or downloaded update archive exists, matches expected size, and is intact."""
    try:
        if not path.is_file():
            return False
        st_size = path.stat().st_size
        if st_size <= 0:
            return False
        if expected_size > 0 and st_size != expected_size:
            return False
        name = path.name.lower()
        if name.endswith(".zip"):
            with zipfile.ZipFile(path, "r") as zf:
                if not zf.namelist():
                    return False
                if zf.testzip() is not None:
                    return False
            return True
        if name.endswith(".tar.gz") or name.endswith(".tgz"):
            with path.open("rb") as fh:
                return fh.read(2) == b"\x1f\x8b"
        if name.endswith(".deb"):
            with path.open("rb") as fh:
                return fh.read(8) == b"!<arch>\n"
        return True
    except Exception:
        return False


def find_cached_update_asset(info: UpdateInfo, dest_dir: Path | None = None) -> Path | None:
    """Return the path to an already-downloaded, verified update asset if present."""
    if not info.asset_name:
        return None
    target_dir = dest_dir or get_update_cache_dir()
    cand = target_dir / info.asset_name
    if verify_downloaded_asset(cand, expected_size=info.asset_size):
        return cand
    return None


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
    """Return cached verified asset if already downloaded, else atomically stream-download via .part."""
    cached = find_cached_update_asset(info, dest_dir=dest_dir)
    if cached is not None:
        if progress_cb:
            progress_cb(100, 100, f"Using already downloaded package: {cached.name}")
        return cached

    if not info.asset_url:
        raise RuntimeError("No downloadable package asset found for this platform.")
    target_dir = dest_dir or get_update_cache_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = info.asset_name or f"MahsaNG-Desktop-{info.tag_name}.zip"
    out_path = target_dir / filename
    part_path = target_dir / f"{filename}.part"

    if progress_cb:
        progress_cb(0, info.asset_size or 100, f"Downloading {filename}...")

    try:
        with requests.get(info.asset_url, stream=True, timeout=timeout) as resp:
            resp.raise_for_status()
            total = int(resp.headers.get("content-length") or info.asset_size or 0)
            done = 0
            with part_path.open("wb") as fh:
                for chunk in resp.iter_content(chunk_size=131072):
                    if not chunk:
                        continue
                    fh.write(chunk)
                    done += len(chunk)
                    if progress_cb:
                        progress_cb(done, total, f"Downloading {filename}...")
        if not verify_downloaded_asset(part_path, expected_size=info.asset_size):
            raise RuntimeError("Downloaded update archive failed integrity verification.")
        os.replace(part_path, out_path)
    except Exception:
        part_path.unlink(missing_ok=True)
        raise

    if progress_cb:
        progress_cb(total or 100, total or 100, "Download complete.")
    return out_path


def is_frozen_app() -> bool:
    """Return True if running as a packaged PyInstaller binary."""
    return bool(getattr(sys, "frozen", False))


def build_windows_update_script(
    zip_path: Path,
    target_dir: Path,
    exe_name: str,
    pid: int,
    log_path: Path | None = None,
) -> str:
    """Generate a resilient PowerShell self-updater script using robocopy + logging + relaunch."""
    log_file = log_path or (Path(tempfile.gettempdir()) / "mahsang_self_update.log")
    z_esc = str(zip_path).replace("'", "''")
    t_esc = str(target_dir).replace("'", "''")
    e_esc = exe_name.replace("'", "''")
    l_esc = str(log_file).replace("'", "''")

    return f"""$ErrorActionPreference = 'Stop'
$pidToWait = {pid}
$zipPath = '{z_esc}'
$targetDir = '{t_esc}'
$exeName = '{e_esc}'
$logFile = '{l_esc}'
$stageDir = Join-Path $env:TEMP ('MahsaNG_Stage_' + [guid]::NewGuid().ToString('N'))

function Write-Log([string]$msg) {{
    $ts = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Add-Content -Path $logFile -Value "[$ts] $msg" -Encoding UTF8 -ErrorAction SilentlyContinue
}}

try {{
    Write-Log "Starting MahsaNG Desktop self-update (PID=$pidToWait, ZIP=$zipPath, Target=$targetDir)"

    # 1. Wait for exiting PID and any other app instance inside targetDir
    for ($i = 0; $i -lt 40; $i++) {{
        $alive = Get-Process -Id $pidToWait -ErrorAction SilentlyContinue
        if (-not $alive) {{ break }}
        if ($i -eq 20) {{
            Write-Log "Process $pidToWait still alive after 10s; requesting stop..."
            Stop-Process -Id $pidToWait -Force -ErrorAction SilentlyContinue
        }}
        Start-Sleep -Milliseconds 500
    }}
    Start-Sleep -Milliseconds 1000

    # 2. Extract archive to staging folder
    Write-Log "Extracting archive to $stageDir"
    Expand-Archive -Path $zipPath -DestinationPath $stageDir -Force

    # 3. Locate executable recursively (handles 0, 1, or 2 nested folders)
    $foundExe = Get-ChildItem -Path $stageDir -Filter $exeName -Recurse -File | Select-Object -First 1
    if ($null -eq $foundExe) {{
        throw "Updated executable '$exeName' not found inside archive $zipPath"
    }}
    $src = $foundExe.DirectoryName
    Write-Log "Located updated payload directory: $src"

    # 4. Copy with robocopy (retries locked files, handles existing _internal dirs cleanly)
    & robocopy "$src" "$targetDir" /E /IS /IT /R:12 /W:1 /NFL /NDL /NP | Out-Null
    $rc = $LASTEXITCODE
    Write-Log "Robocopy finished with exit code $rc"
    if ($rc -ge 8) {{
        throw "Robocopy failed with exit code $rc"
    }}

    # 5. Cleanup staging & zip only AFTER copy succeeded
    Remove-Item -Path $stageDir -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item -Path $zipPath -Force -ErrorAction SilentlyContinue

    # 6. Relaunch updated application with proper WorkingDirectory
    $newExe = Join-Path $targetDir $exeName
    Write-Log "Launching updated app: $newExe"
    Start-Process -FilePath $newExe -WorkingDirectory $targetDir
    Start-Sleep -Milliseconds 500
    Write-Log "Self-update completed successfully."
}} catch {{
    $err = $_.Exception.Message
    Write-Log "ERROR: $err"
    try {{
        $ws = New-Object -ComObject WScript.Shell
        $ws.Popup("MahsaNG Desktop update failed:`n$err`n`nLog: $logFile`nPackage kept at: $zipPath", 0, "MahsaNG Update Error", 16) | Out-Null
    }} catch {{}}
    exit 1
}}
"""


def launch_windows_self_update(zip_path: Path) -> tuple[bool, str]:
    """On Windows packaged installs, spawn a clean PowerShell updater that replaces files & relaunches."""
    if not platform.system().lower().startswith("win"):
        return False, "Windows self-updater only runs on Windows."
    if not is_frozen_app():
        return False, f"Downloaded to {zip_path}. Extract manually when running from Python source."

    app_dir = Path(sys.executable).resolve().parent
    exe_name = Path(sys.executable).name
    pid = os.getpid()
    ps_script = Path(tempfile.gettempdir()) / "mahsang_self_update.ps1"
    script_body = build_windows_update_script(zip_path, app_dir, exe_name, pid)
    ps_script.write_text(script_body, encoding="utf-8")

    # Note: NEVER combine DETACHED_PROCESS with CREATE_NO_WINDOW on Windows (invalid flag combination).
    creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_script)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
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
