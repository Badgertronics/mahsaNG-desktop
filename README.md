<p align="center">
  <img src="assets/icon.png" alt="MahsaNG Desktop Logo" width="140" height="140">
</p>

# 🛡️ MahsaNG Desktop (Windows & Linux)

> **Complete cross-platform Windows & Linux desktop rewrite of [GFW-knocker/MahsaNG](https://github.com/GFW-knocker/MahsaNG) powered by PySide6 (Qt6) and [Mahsa Xray-core](https://github.com/GFW-knocker/Xray-core).**
>
> **بازنویسی کامل و کراس‌پلتفرم اپلیکیشن اندرویدی MahsaNG برای ویندوز و لینوکس با پشتیبانی از فارسی (RTL) و انگلیسی (LTR).**

---

## ✨ Full Feature Parity with MahsaNG Android

| Category | Features Included |
| :--- | :--- |
| **Protocols (17 Types)** | `VMess`, `VLESS` (XTLS Vision, REALITY, XHTTP/SplitHTTP), `MVLESS`, `Trojan`, `Shadowsocks` (incl. SS2022), `SOCKS`, `WireGuard` (+ Mahsa Noise), `Hysteria2`, `MASQUE`, `Psiphon`, `DNSTT`, `MasterDNS`, `FlowDriver`, `GooseRelay`, `Skirk`, `Chain` (Multi-hop), and `Custom Xray JSON` |
| **GFW Bypass Engine** | TLS / non-TLS / Generic **Packet Fragmentation** (`packets`, `length`, `interval`, `maxSplit`), **Native Async TLS/HTTPS Fragmentor & DoH-over-Fragment** (`BackServ` port), **Fake Host & Random Subdomain** (`{rand}.domain` / `*.domain`), **Mux & XUDP**, ISP Presets (`MCI`, `Irancell`, `Rightel`, `Shatel`, `Mokhaberat`) |
| **WARP & MASQUE** | 1-Click **Cloudflare WARP Free Account Generator** (real X25519 keygen + registration API + 3-byte `reserved` decoding + `wnoise`/`wnoisecount`/`wnoisedelay`/`wpayloadsize`), **Internal WARP Setup** with **WARP Before / WARP After** chaining, and **MASQUE Relay** config generator |
| **YouTube / ServerLess** | 1-Click **YouTube Direct (ServerLess TLS Fragment)** & Local HTTPS Fragmentor config generator |
| **Free & Rotating Configs** | **Get Free Configs** (community pools + custom Mahsa-compatible endpoints) & **Rotating Configs Engine** (scheduled rotation + automatic health-check failover) |
| **Scanners & Tools** | **CDN Clean IP Scanner** (Cloudflare/custom CIDR + TLS/SNI verify + 1-click apply), **DNS & DoH Scanner** (with Iran DNS poisoning detection for `10.10.34.34-36`), **Telegram Proxy Finder** (MTProto + local SOCKS5 `tg://` link), **Network Tools & LAN Info** (Direct vs VPN IP, LAN QR, Ping, HTTP/TCP/DNS checks), **Upload/Download Speed Test**, **TCP Ping** & **Real Delay (`generate_204`)** |
| **Routing & Blockers** | **Ads Block** & **Block Malicious Links** sidebar switches, 5 Routing Modes, Domain Strategy, Proxy/Direct/Block custom rules with Iran GFW presets, **Per-App / Process Bypass List**, and **GeoIP/GeoSite Assets Manager** (`geoip.dat`, `geosite.dat`, `geoip_c4u.dat`, `geosite_c4u.dat`) |
| **Desktop Integration** | **System Proxy** (Windows WinINET Registry + Linux GNOME/KDE with guaranteed restore on exit), **TUN / VPN Mode** (`tun2socks` + Wintun / `tun0`), **Proxy Only & LAN Sharing**, **System Tray**, **Password-Encrypted Backup & Restore** (PBKDF2 + AES-256-GCM `.mahsabak`), **QR Share & Import**, **Live Logcat**, and **Dark/Light + English/Persian (RTL) UI** |

> **Transparency Note on Closed-Source Mahsa Server Feeds:**  
> As noted in the upstream `GFW-knocker/MahsaNG` README, authentication and encryption keys for `mahsaserver.com`'s private donated config feed are closed-source in the Android APK. MahsaNG Desktop implements the complete open-source free-config & rotating-config architecture using public community pools and supports plugging in any custom Mahsa-compatible endpoint URL.

---

## 🚀 Quick Start (Run from Source)

### Prerequisites
- Python 3.10+ (Windows 10/11 or Linux)

```bash
git clone https://github.com/Badgertronics/mahsaNG-desktop.git
cd mahsaNG-desktop
pip install -r requirements.txt
python mahsa_gui.py
```

On first launch, open **Update GFW Params & Core** from the sidebar and click **Download / Update Mahsa Xray-core** to install the latest official `GFW-knocker/Xray-core` binary for your OS automatically.

---

## 📦 Building Standalone Packages

### Windows (`.zip`)
```powershell
./scripts/build_windows.ps1 -Version 1.0.0
```

### Linux (`.deb` & `.tar.gz`)
```bash
chmod +x scripts/build_linux.sh
./scripts/build_linux.sh 1.0.0 amd64
```

---

## 🧪 Running Tests

```bash
QT_QPA_PLATFORM=offscreen python -m pytest -v
```

---

## 📜 Credits & License

- Maintained by **[Badgertronics](https://github.com/Badgertronics)**.
- Inspired by **[GFW-knocker/MahsaNG](https://github.com/GFW-knocker/MahsaNG)** and **[2dust/v2rayNG](https://github.com/2dust/v2rayNG)**.
- Powered by **[GFW-knocker/Xray-core](https://github.com/GFW-knocker/Xray-core)**.
- Licensed under **GNU GPL v3.0**.
