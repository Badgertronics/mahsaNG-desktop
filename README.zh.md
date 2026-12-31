<p align="center">
  <a href="README.md">English</a> &nbsp;|&nbsp;
  <a href="README.fa.md">فارسی</a> &nbsp;|&nbsp;
  <a href="README.zh.md"><b>中文</b></a>
</p>

<p align="center">
  <img src="assets/mahsa_logo.jpg" alt="MahsaNG Desktop Logo" width="420">
</p>

# 🛡️ MahsaNG Desktop (Windows & Linux)

> **基于 PySide6 (Qt6) 与 [Mahsa Xray-core](https://github.com/GFW-knocker/Xray-core) 完整重写的 [GFW-knocker/MahsaNG](https://github.com/GFW-knocker/MahsaNG) Windows & Linux 桌面客户端。**

<p align="center">
  <img src="assets/screenshots/main-en.jpg" alt="MahsaNG Desktop 主界面" width="880">
</p>
<p align="center">
  <img src="assets/screenshots/main-fa.jpg" alt="MahsaNG Desktop 界面预览" width="880">
</p>

---

## 📥 下载

从 **[Releases](https://github.com/Badgertronics/mahsaNG-desktop/releases/latest)** 页面获取对应系统的安装包：

| 系统 / 架构 | 安装包 | 说明 |
| :--- | :--- | :--- |
| **Windows (64-bit)** | `.zip` | 绿色便携版 — 解压运行 `MahsaNG-Desktop.exe` |
| **Linux (Debian / Ubuntu / Mint)** | `.deb` | Debian 安装包 (`sudo dpkg -i mahsang-desktop_*.deb`) |
| **Linux (通用 x86_64 / ARM64)** | `.tar.gz` | 便携压缩包 |

---

## ✨ 核心功能

- **原生 Mahsa Xray-core 协议**：`VMess`、`VLESS`（XTLS Vision / REALITY / XHTTP / SplitHTTP）、`MVLESS`、`Trojan`、`Shadowsocks`（含 SS2022）、`SOCKS`、`WireGuard`（含 Mahsa Noise）、`MASQUE`（原生 HTTP/3 & HTTP/2 + ECDSA P-256）、`Hysteria2`、`DNSTT`、多跳链式代理 `Chain`、自定义 `JSON`，以及 `Psiphon` / `MasterDNS` / `FlowDriver` / `GooseRelay` / `Skirk` 支持。
- **抗封锁与分片**：TLS / 非 TLS / 通用 **数据包分片**、原生异步 **TLS/HTTPS Fragmentor 与 DoH-over-Fragment**、**伪装 Host 与随机子域名**、**Mux / XUDP**。
- **WARP & MASQUE & YouTube 无服务器直连**：一键生成免费 **Cloudflare WARP**（X25519 + Noise）、**WARP Before / After** 链式代理、**Cloudflare MASQUE** 生成器以及 **YouTube ServerLess TLS Fragment**。
- **免费节点与自动轮换**：内置多个活跃 GitHub 免费节点订阅源（无数量上限、实时刷新主列表）+ **Rotating Configs** 定时轮换与断线自动切换。
- **扫描器与网络诊断**：**CDN 优选 IP 扫描器**、**DNS/DoH 扫描器**（支持 DNS 污染检测）、**Telegram 代理查找器**、**网络工具与局域网共享 (含二维码)**、**TCP Ping**、**真连接延迟 (`generate_204`)**、**上传/下载测速**。
- **路由、拦截与桌面集成**：**广告拦截**与**恶意链接拦截**开关、5 种路由模式、自定义规则、分应用绕过、GeoIP/GeoSite 管理、**系统代理**（Windows WinINET / Linux GNOME & KDE 退出自动恢复）、**TUN 模式**、**AES-256-GCM 加密备份恢复**、多选排序表格与崩溃日志查看器。

---

## ⌨️ 快捷键

| 快捷键 | 功能 |
| :--- | :--- |
| `Ctrl+A` | 全选节点 |
| `Ctrl+R` | 测试选中节点真连接延迟 (`Real Ping`) |
| `Ctrl+P` | 测试选中节点 TCP 延迟 |
| `Ctrl+V` / `Ctrl+C` | 从剪贴板导入 / 导出选中节点 URI |
| `Ctrl+E` / `F2` | 编辑选中节点 |
| `Ctrl+D` / `Delete` | 复制 / 删除选中节点 |
| `Ctrl+Enter` / `Ctrl+Shift+D` | 连接 / 断开 |
| `Ctrl+U` / `Ctrl+S` | 更新全部订阅 / 按延迟排序 |
| `Ctrl+F` / `Ctrl+Q` / `Ctrl+T` | 搜索 / 二维码分享 / 测速 |
| `Ctrl+G` / `Ctrl+L` / `Ctrl+,` | 分片设置 / 日志与崩溃日志 / 设置 |

---

## ☕ 支持项目 (Donation)

- **Bitcoin (BTC)**: `bc1q3l2gxktlc3r9f6z325d920kqhv8kwctqdyvxmh`
- **Ethereum (ETH / ERC-20)**: `0x9C2Cde3575769e104E93bC934abbfE2D883e8dCa`
- **BNB Smart Chain (BEP20)**: `0x9C2Cde3575769e104E93bC934abbfE2D883e8dCa`

---

## 📜 致谢与许可

- 由 **Mr. Honey Badger ([Badgertronics](https://github.com/Badgertronics))** 维护。
- 致敬 **[GFW-knocker/MahsaNG](https://github.com/GFW-knocker/MahsaNG)**、**[2dust/v2rayNG](https://github.com/2dust/v2rayNG)** 与 **[GFW-knocker/Xray-core](https://github.com/GFW-knocker/Xray-core)**。
- 基于 **GNU GPL v3.0** 协议开源。
