"""GeoIP / GeoSite assets manager, bundled rule copier, announcements & release checker."""

from __future__ import annotations

import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import requests

from mahsa import __version__
from mahsa.constants import (
    ANNOUNCEMENT_HTML_URL,
    ANNOUNCEMENT_TXT_URL,
    APP_RELEASES_API,
    GEO_C4U_BASE,
    GEO_LOYALSOLDIER_BASE,
    MAHSA_XRAY_RELEASES_API,
    get_bundled_assets_dir,
)


GEO_ASSET_SOURCES: dict[str, str] = {
    "geoip.dat": f"{GEO_LOYALSOLDIER_BASE}geoip.dat",
    "geosite.dat": f"{GEO_LOYALSOLDIER_BASE}geosite.dat",
    "geoip_c4u.dat": f"{GEO_C4U_BASE}geoip.dat",
    "geosite_c4u.dat": f"{GEO_C4U_BASE}geosite.dat",
}


@dataclass
class AssetInfo:
    name: str
    path: Path
    exists: bool
    size_bytes: int
    modified_str: str
    source_url: str


class AssetsManager:
    def __init__(self, assets_dir: Path, bundled_assets_root: Path | None = None) -> None:
        self.assets_dir = assets_dir
        self.assets_dir.mkdir(parents=True, exist_ok=True)
        self.bundled_root = bundled_assets_root or get_bundled_assets_dir()

    def copy_bundled_rules(self) -> list[str]:
        copied: list[str] = []
        rules_src = self.bundled_root / "rules"
        if rules_src.is_dir():
            for src_file in rules_src.iterdir():
                if src_file.is_file():
                    dst = self.assets_dir / src_file.name
                    if not dst.exists():
                        shutil.copy2(src_file, dst)
                        copied.append(src_file.name)
        return copied

    def list_geo_assets(self) -> list[AssetInfo]:
        items: list[AssetInfo] = []
        known = set(GEO_ASSET_SOURCES.keys())
        for name, url in GEO_ASSET_SOURCES.items():
            p = self.assets_dir / name
            items.append(self._info_for(p, url))
        for p in sorted(self.assets_dir.glob("*.dat")):
            if p.name not in known:
                items.append(self._info_for(p, "Custom"))
        return items

    @staticmethod
    def _info_for(p: Path, url: str) -> AssetInfo:
        if p.exists():
            st = p.stat()
            mod = time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime))
            return AssetInfo(p.name, p, True, st.st_size, mod, url)
        return AssetInfo(p.name, p, False, 0, "Not installed", url)

    def download_geo_asset(
        self,
        name: str,
        url: str | None = None,
        progress_cb: Callable[[int, str], None] | None = None,
    ) -> Path:
        target_url = url or GEO_ASSET_SOURCES.get(name)
        if not target_url:
            raise ValueError(f"Unknown geo asset: {name}")
        dst = self.assets_dir / name
        tmp = dst.with_suffix(".dat.tmp")
        if progress_cb:
            progress_cb(5, f"Downloading {name}...")
        with requests.get(target_url, stream=True, timeout=120, headers={"User-Agent": "MahsaNG-Desktop"}) as r:
            r.raise_for_status()
            total = int(r.headers.get("content-length") or 0)
            done = 0
            with open(tmp, "wb") as fh:
                for chunk in r.iter_content(chunk_size=65536):
                    if chunk:
                        fh.write(chunk)
                        done += len(chunk)
                        if progress_cb and total > 0:
                            progress_cb(min(99, int((done / total) * 100)), f"{name}: {done // 1024} KB")
        tmp.replace(dst)
        if progress_cb:
            progress_cb(100, f"Downloaded {name}")
        return dst

    def import_custom_asset(self, src_path: Path | str) -> Path:
        src = Path(src_path)
        if not src.is_file():
            raise FileNotFoundError(str(src))
        dst = self.assets_dir / src.name
        shutil.copy2(src, dst)
        return dst

    def delete_asset(self, name: str) -> bool:
        p = self.assets_dir / name
        if p.exists():
            p.unlink()
            return True
        return False

    def fetch_announcements(self) -> tuple[str, str]:
        txt = ""
        html = ""
        try:
            r1 = requests.get(ANNOUNCEMENT_TXT_URL, timeout=10)
            if r1.ok:
                txt = r1.text.strip()
        except Exception:
            txt = "Could not fetch remote text announcement."
        try:
            r2 = requests.get(ANNOUNCEMENT_HTML_URL, timeout=10)
            if r2.ok:
                html = r2.text.strip()
        except Exception:
            html = "<p>Could not fetch remote HTML announcement.</p>"
        return txt, html

    def check_updates(self) -> dict[str, str]:
        info = {
            "app_current": __version__,
            "app_latest": "Unknown",
            "app_url": "https://github.com/Badgertronics/mahsaNG-desktop/releases",
            "xray_latest": "Unknown",
            "xray_published": "",
        }
        try:
            r = requests.get(APP_RELEASES_API, timeout=10, headers={"User-Agent": "MahsaNG-Desktop"})
            if r.ok:
                data = r.json()
                info["app_latest"] = str(data.get("tag_name") or __version__)
                info["app_url"] = str(data.get("html_url") or info["app_url"])
        except Exception:
            pass
        try:
            r2 = requests.get(MAHSA_XRAY_RELEASES_API, timeout=10, headers={"User-Agent": "MahsaNG-Desktop"})
            if r2.ok:
                data2 = r2.json()
                info["xray_latest"] = str(data2.get("tag_name") or "Unknown")
                info["xray_published"] = str(data2.get("published_at") or "")
        except Exception:
            pass
        return info
