<p align="center">
  <a href="README.md"><b>English</b></a> &nbsp;|&nbsp;
  <a href="README.fa.md">فارسی</a> &nbsp;|&nbsp;
  <a href="README.zh.md">中文</a>
</p>

<p align="center">
  <img src="assets/mahsa_logo.png" alt="MahsaNG Desktop Logo" width="420">
</p>

# 🛡️ MahsaNG Desktop (Windows & Linux)

> **A full-featured Windows & Linux desktop rewrite of [GFW-knocker/MahsaNG](https://github.com/GFW-knocker/MahsaNG) powered by PySide6 (Qt6) and [Mahsa Xray-core](https://github.com/GFW-knocker/Xray-core).**

<p align="center">
  <img src="assets/screenshots/main-en.jpg" alt="MahsaNG Desktop Main Window" width="880">
</p>
<p align="center">
  <img src="assets/screenshots/main-fa.jpg" alt="MahsaNG Desktop Main Window (Persian)" width="880">
</p>

---

## 📥 Downloads

Grab the latest prebuilt package for your operating system from the **[Releases](https://github.com/Badgertronics/mahsaNG-desktop/releases/latest)** page:

| OS / Architecture | Package | Description |
| :--- | :--- | :--- |
| **Windows (64-bit)** | `.zip` | Portable standalone bundle — extract & run `MahsaNG-Desktop.exe` |
| **Linux (Debian / Ubuntu / Mint)** | `.deb` | Native Debian package (`sudo dpkg -i mahsang-desktop_*.deb`) |
| **Linux (Generic x86_64 / ARM64)** | `.tar.gz` | Portable standalone archive |

---

## ✨ Features

| Category | Capabilities |
| :--- | :--- |
| **Native Mahsa Xray-core Protocols** | `VMess`, `VLESS` (XTLS Vision, REALITY, XHTTP/SplitHTTP), `MVLESS`, `Trojan`, `Shadowsocks` (incl. SS2022), `SOCKS`, `WireGuard` (+ Mahsa Noise), `MASQUE` (native HTTP/3 & HTTP/2 with ECDSA P-256), `Hysteria2`, `DNSTT`, `Chain` (Multi-hop), `Custom JSON`, plus sidecar support for `Psiphon`, `MasterDNS`, `FlowDriver`, `GooseRelay`, `Skirk` |
| **Anti-Censorship & Fragmentation** | TLS / non-TLS / Generic **Packet Fragmentation**, **Native Async TLS/HTTPS Fragmentor & DoH-over-Fragment**, **Fake Host & Random Subdomain**, **Mux & XUDP**, and ISP Presets (`MCI`, `Irancell`, `Rightel`, `Shatel`, `Mokhaberat`) |
| **WARP & MASQUE** | 1-Click **Cloudflare WARP** free account generator (X25519 + 3-byte `reserved` + `wnoise`/`wnoisecount`/`wnoisedelay`/`wpayloadsize`), **Internal WARP** with **WARP Before / WARP After** chaining, and **Cloudflare MASQUE** P-256 generator |
| **YouTube / ServerLess** | 1-Click **YouTube Direct (ServerLess TLS Fragment)** & Local HTTPS Fragmentor config generator |
| **Free & Rotating Configs** | Built-in live GitHub free config pools (unlimited fetch, live list sync) + **Rotating Configs Engine** with scheduled rotation & automatic health-check failover |
| **Scanners & Diagnostics** | **CDN Clean IP Scanner** (Cloudflare/custom CIDR + TLS/SNI verify + 1-click apply), **DNS & DoH Scanner** (with DNS poisoning detection for `10.10.34.34-36`), **Telegram Proxy Finder**, **Network Tools & LAN Info (with QR)**, **TCP Ping**, **Real Delay (`generate_204`)**, and **Upload/Download Speed Test** |
| **Routing & Blockers** | **Ads Block** & **Block Malicious Links** quick switches, 5 Routing Modes, custom Proxy/Direct/Block rules, **Per-App Bypass List**, and **GeoIP/GeoSite Manager** (`geoip_c4u.dat`, `geosite_c4u.dat`) |
| **Desktop Experience** | **System Proxy** (Windows WinINET + Linux GNOME/KDE with guaranteed restore on exit), **TUN / VPN Mode**, **Proxy Only / LAN Sharing**, **System Tray**, **Encrypted Backup & Restore** (PBKDF2 + AES-256-GCM `.mahsabak`), **QR Share/Import**, **Sortable Multi-Select Table**, **Live Logcat & Crash Logs** |

---

## ⌨️ Keyboard Shortcuts

| Shortcut | Action |
| :--- | :--- |
| `Ctrl+A` | Select all visible configs |
| `Ctrl+R` | Real Delay test (`generate_204`) on selected configs |
| `Ctrl+P` | TCP Ping on selected configs |
| `Ctrl+V` | Import config(s) from clipboard |
| `Ctrl+C` | Copy selected config URI(s) to clipboard |
| `Ctrl+E` / `F2` | Edit selected config |
| `Ctrl+D` | Duplicate selected config(s) |
| `Delete` | Delete selected config(s) |
| `Ctrl+Enter` | Connect to selected config |
| `Ctrl+Shift+D` | Disconnect |
| `Ctrl+Shift+R` | Restart core service |
| `Ctrl+U` | Update all subscriptions |
| `Ctrl+S` | Sort servers by ping |
| `Ctrl+F` | Focus search bar |
| `Ctrl+Q` | Show QR code for selected config |
| `Ctrl+T` | Upload / Download speed test |
| `Ctrl+G` | Fragment / GFW settings |
| `Ctrl+L` | Open Logcat & Crash Logs |
| `Ctrl+,` | Open Settings |

---

## 🚀 Run from Source

```bash
git clone https://github.com/Badgertronics/mahsaNG-desktop.git
cd mahsaNG-desktop
pip install -r requirements.txt
python mahsa_gui.py
```

On first launch, open **Update GFW Params & Core** from the sidebar to download the latest official `GFW-knocker/Xray-core` binary for your platform automatically.

---

## ☕ Support the Project

If this client helps you stay connected and browse the open web freely, consider supporting development:

- **Bitcoin (BTC)**: `bc1q3l2gxktlc3r9f6z325d920kqhv8kwctqdyvxmh`
- **Ethereum (ETH / ERC-20)**: `0x9C2Cde3575769e104E93bC934abbfE2D883e8dCa`
- **BNB Smart Chain (BEP20)**: `0x9C2Cde3575769e104E93bC934abbfE2D883e8dCa`

---

## 📜 Credits & License

- Created and maintained by **Mr. Honey Badger ([Badgertronics](https://github.com/Badgertronics))**.
- Inspired by **[GFW-knocker/MahsaNG](https://github.com/GFW-knocker/MahsaNG)** and **[2dust/v2rayNG](https://github.com/2dust/v2rayNG)**.
- Powered by **[GFW-knocker/Xray-core](https://github.com/GFW-knocker/Xray-core)**.
- Licensed under **GNU GPL v3.0**.
