"""Cross-platform Windows & Linux System Proxy, TUN/VPN mode, and Network Diagnostics."""

from __future__ import annotations

import atexit
import os
import shutil
import socket
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests

from mahsa.constants import PRIVATE_CIDRS


@dataclass
class ProxySnapshot:
    platform: str
    data: dict[str, Any]


class SystemProxyManager:
    """Applies and cleanly restores OS system proxy on Windows (WinINET) and Linux (GNOME/KDE)."""

    def __init__(self) -> None:
        self._snapshot: ProxySnapshot | None = None
        self.enabled: bool = False
        atexit.register(self.restore_safe)

    def restore_safe(self) -> None:
        if self.enabled:
            try:
                self.disable()
            except Exception:
                pass

    def enable(self, http_host: str, http_port: int, socks_host: str = "127.0.0.1", socks_port: int = 10808) -> None:
        if sys.platform == "win32":
            self._enable_windows(http_host, http_port)
        elif sys.platform.startswith("linux"):
            self._enable_linux(http_host, http_port, socks_host, socks_port)
        self.enabled = True

    def disable(self) -> None:
        if not self.enabled and self._snapshot is None:
            return
        try:
            if sys.platform == "win32":
                self._disable_windows()
            elif sys.platform.startswith("linux"):
                self._disable_linux()
        except Exception:
            pass
        finally:
            self._snapshot = None
            self.enabled = False

    # ---- Windows WinINET ----

    def _win_refresh(self) -> None:
        try:
            import ctypes

            internet_set_option = ctypes.windll.Wininet.InternetSetOptionW
            internet_set_option(0, 39, 0, 0)  # INTERNET_OPTION_SETTINGS_CHANGED
            internet_set_option(0, 37, 0, 0)  # INTERNET_OPTION_REFRESH
        except Exception:
            pass

    def _enable_windows(self, host: str, port: int) -> None:
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
            if self._snapshot is None:
                snap: dict[str, Any] = {}
                for name in ("ProxyEnable", "ProxyServer", "ProxyOverride"):
                    try:
                        val, vtype = winreg.QueryValueEx(key, name)
                        snap[name] = (val, vtype)
                    except FileNotFoundError:
                        snap[name] = None
                self._snapshot = ProxySnapshot("win32", snap)

            winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, f"{host}:{port}")
            winreg.SetValueEx(
                key,
                "ProxyOverride",
                0,
                winreg.REG_SZ,
                "localhost;127.*;10.*;172.16.*;192.168.*;<local>",
            )
        self._win_refresh()

    def _disable_windows(self) -> None:
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_WRITE) as key:
            if self._snapshot and self._snapshot.platform == "win32":
                for name, prev in self._snapshot.data.items():
                    if prev is None:
                        try:
                            winreg.DeleteValue(key, name)
                        except FileNotFoundError:
                            pass
                    else:
                        val, vtype = prev
                        winreg.SetValueEx(key, name, 0, vtype, val)
            else:
                winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 0)
        self._snapshot = None
        self._win_refresh()

    # ---- Linux GNOME / KDE ----

    @staticmethod
    def build_linux_proxy_commands(
        desktop: str,
        http_host: str,
        http_port: int,
        socks_host: str,
        socks_port: int,
        *,
        enable: bool = True,
    ) -> list[list[str]]:
        de = desktop.lower()
        cmds: list[list[str]] = []
        if "kde" in de or "plasma" in de:
            tool = "kwriteconfig6" if shutil.which("kwriteconfig6") else "kwriteconfig5"
            if enable:
                cmds.append([tool, "--file", "kioslaverc", "--group", "Proxy Settings", "--key", "ProxyType", "1"])
                cmds.append(
                    [tool, "--file", "kioslaverc", "--group", "Proxy Settings", "--key", "httpProxy", f"http://{http_host}:{http_port}"]
                )
                cmds.append(
                    [tool, "--file", "kioslaverc", "--group", "Proxy Settings", "--key", "httpsProxy", f"http://{http_host}:{http_port}"]
                )
                cmds.append(
                    [tool, "--file", "kioslaverc", "--group", "Proxy Settings", "--key", "socksProxy", f"socks://{socks_host}:{socks_port}"]
                )
            else:
                cmds.append([tool, "--file", "kioslaverc", "--group", "Proxy Settings", "--key", "ProxyType", "0"])
        else:
            if enable:
                cmds.extend(
                    [
                        ["gsettings", "set", "org.gnome.system.proxy", "mode", "manual"],
                        ["gsettings", "set", "org.gnome.system.proxy.http", "host", http_host],
                        ["gsettings", "set", "org.gnome.system.proxy.http", "port", str(http_port)],
                        ["gsettings", "set", "org.gnome.system.proxy.https", "host", http_host],
                        ["gsettings", "set", "org.gnome.system.proxy.https", "port", str(http_port)],
                        ["gsettings", "set", "org.gnome.system.proxy.socks", "host", socks_host],
                        ["gsettings", "set", "org.gnome.system.proxy.socks", "port", str(socks_port)],
                    ]
                )
            else:
                cmds.append(["gsettings", "set", "org.gnome.system.proxy", "mode", "none"])
        return cmds

    def _enable_linux(self, http_host: str, http_port: int, socks_host: str, socks_port: int) -> None:
        desktop = os.environ.get("XDG_CURRENT_DESKTOP", "GNOME")
        self._snapshot = ProxySnapshot("linux", {"desktop": desktop})
        for cmd in self.build_linux_proxy_commands(desktop, http_host, http_port, socks_host, socks_port, enable=True):
            if shutil.which(cmd[0]):
                subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _disable_linux(self) -> None:
        desktop = (self._snapshot.data.get("desktop") if self._snapshot else None) or os.environ.get("XDG_CURRENT_DESKTOP", "GNOME")
        for cmd in self.build_linux_proxy_commands(desktop, "127.0.0.1", 0, "127.0.0.1", 0, enable=False):
            if shutil.which(cmd[0]):
                subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self._snapshot = None


class PrivilegeRequiredError(PermissionError):
    """Raised when an operation (e.g. TUN/VPN mode) requires Administrator/root privileges."""


def restart_with_privileges() -> tuple[bool, str]:
    """Relaunch the current MahsaNG Desktop instance with Administrator (Windows) or root/pkexec (Linux)."""
    exe = sys.executable
    is_frozen = bool(getattr(sys, "frozen", False))

    if sys.platform == "win32":
        try:
            import ctypes

            args = sys.argv[1:] if is_frozen else sys.argv
            params = subprocess.list2cmdline(args)
            cwd = str(Path(exe).resolve().parent) if is_frozen else os.getcwd()
            ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, cwd, 1)
            if int(ret) > 32:
                return True, "Elevated instance launched."
            return False, "Administrator elevation was cancelled or denied."
        except Exception as exc:
            return False, f"Failed to request Administrator privileges: {exc}"

    if sys.platform.startswith("linux"):
        pkexec = shutil.which("pkexec")
        if pkexec:
            env_pairs = [
                f"{k}={os.environ[k]}"
                for k in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS")
                if os.environ.get(k)
            ]
            args = sys.argv[1:] if is_frozen else sys.argv
            cmd = [pkexec, "env", *env_pairs, exe, *args]
            try:
                subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True, "Elevated instance launched via pkexec."
            except Exception as exc:
                return False, f"Failed to launch via pkexec: {exc}"
        return False, "pkexec not found. Please launch from terminal using: sudo -E mahsang-desktop"

    return False, "Automatic elevation is only supported on Windows and Linux."


class TunManager:
    """Manages full-device TUN / VPN mode via tun2socks (Wintun on Windows, tun0 on Linux)."""

    def __init__(self, bin_dir: Path) -> None:
        self.bin_dir = bin_dir
        self._proc: subprocess.Popen[str] | None = None
        self.active = False

    def is_admin(self) -> bool:
        if sys.platform == "win32":
            try:
                import ctypes

                return bool(ctypes.windll.shell32.IsUserAnAdmin())
            except Exception:
                return False
        return hasattr(os, "geteuid") and os.geteuid() == 0

    def get_tun2socks_binary(self) -> Path | None:
        exe = "tun2socks.exe" if sys.platform == "win32" else "tun2socks"
        local = self.bin_dir / exe
        if local.is_file():
            return local
        found = shutil.which(exe)
        return Path(found) if found else None

    @staticmethod
    def build_tun2socks_command(
        binary: str,
        socks_port: int,
        *,
        device_name: str = "tun0",
        platform_name: str | None = None,
    ) -> list[str]:
        plat = platform_name or sys.platform
        dev = "wintun" if plat == "win32" else device_name
        return [
            binary,
            "-device",
            dev,
            "-proxy",
            f"socks5://127.0.0.1:{socks_port}",
            "-loglevel",
            "warning",
        ]

    def start(self, socks_port: int, server_ip: str = "") -> None:
        if not self.is_admin():
            raise PrivilegeRequiredError(
                "TUN / VPN Mode requires Administrator (Windows) or root/sudo (Linux) privileges. "
                "Restart elevated or switch to System Proxy mode."
            )
        binary = self.get_tun2socks_binary()
        if not binary:
            raise FileNotFoundError(
                f"tun2socks binary not found in {self.bin_dir}. Place tun2socks (and wintun.dll on Windows) in bin/ or use System Proxy mode."
            )
        cmd = self.build_tun2socks_command(str(binary), socks_port)
        creation = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        self._proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=creation)
        self.active = True

    def stop(self) -> None:
        if self._proc is not None:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=3)
            except Exception:
                try:
                    self._proc.kill()
                except Exception:
                    pass
            self._proc = None
        self.active = False


# ---- LAN & Network Diagnostics (matching activity_gfw_lan_info.xml) ----

def get_lan_ips() -> list[str]:
    ips: list[str] = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            primary = s.getsockname()[0]
            if primary and primary not in ips:
                ips.append(primary)
        finally:
            s.close()
    except OSError:
        pass
    try:
        host_ips = socket.gethostbyname_ex(socket.gethostname())[2]
        for ip in host_ips:
            if not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    return ips or ["127.0.0.1"]


def fetch_ip_info(http_port: int | None = None, timeout: float = 8.0) -> dict[str, Any]:
    proxies = {"http": f"http://127.0.0.1:{http_port}", "https": f"http://127.0.0.1:{http_port}"} if http_port else None
    resp = requests.get("http://ip-api.com/json/", proxies=proxies, timeout=timeout)
    resp.raise_for_status()
    return resp.json()


def check_tcp_port(host: str, port: int, timeout: float = 3.0) -> tuple[bool, int, str]:
    start = time.perf_counter()
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            ms = int((time.perf_counter() - start) * 1000)
            return True, ms, f"TCP {host}:{port} reachable ({ms} ms)"
    except Exception as exc:
        return False, -1, f"TCP {host}:{port} failed: {exc}"


def check_http_url(url: str, http_port: int | None = None, timeout: float = 8.0) -> tuple[bool, int, str]:
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    proxies = {"http": f"http://127.0.0.1:{http_port}", "https": f"http://127.0.0.1:{http_port}"} if http_port else None
    start = time.perf_counter()
    try:
        r = requests.get(url, proxies=proxies, timeout=timeout, allow_redirects=False)
        ms = int((time.perf_counter() - start) * 1000)
        return True, ms, f"HTTP {r.status_code} ({ms} ms)"
    except Exception as exc:
        return False, -1, f"HTTP error: {exc}"


def resolve_dns_direct(host: str) -> list[str]:
    try:
        infos = socket.getaddrinfo(host, None)
        return sorted({info[4][0] for info in infos})
    except Exception as exc:
        return [f"Error: {exc}"]


def icmp_ping(host: str, count: int = 3) -> str:
    flag = "-n" if sys.platform == "win32" else "-c"
    creation = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    try:
        out = subprocess.check_output(
            ["ping", flag, str(count), host],
            stderr=subprocess.STDOUT,
            text=True,
            timeout=12,
            creationflags=creation,
        )
        return out.strip()
    except Exception as exc:
        return f"Ping failed: {exc}"
