<p align="center">
  <a href="README.md">English</a> &nbsp;|&nbsp;
  <a href="README.fa.md"><b>فارسی</b></a> &nbsp;|&nbsp;
  <a href="README.zh.md">中文</a>
</p>

<p align="center">
  <img src="assets/mahsa_logo.png" alt="لوگوی MahsaNG Desktop" width="420">
</p>

<div dir="rtl">

# 🛡️ مهسا‌ان‌جی دسکتاپ (MahsaNG Desktop برای ویندوز و لینوکس)

> **بازنویسی کامل و بومی اپلیکیشن [GFW-knocker/MahsaNG](https://github.com/GFW-knocker/MahsaNG) برای سیستم‌عامل‌های ویندوز و لینوکس با استفاده از PySide6 (Qt6) و هسته رسمی [Mahsa Xray-core](https://github.com/GFW-knocker/Xray-core).**

<p align="center">
  <img src="assets/screenshots/main-fa.jpg" alt="نمای اصلی مهسا‌ان‌جی دسکتاپ" width="880">
</p>
<p align="center">
  <img src="assets/screenshots/main-en.jpg" alt="MahsaNG Desktop Main Window" width="880">
</p>

---

## 📥 دانلود نسخه‌های آماده

آخرین نسخه آماده برای سیستم‌عامل خود را از صفحه **[Releases](https://github.com/Badgertronics/mahsaNG-desktop/releases/latest)** دریافت کنید:

| سیستم‌عامل / معماری | نوع بسته | توضیحات |
| :--- | :--- | :--- |
| **ویندوز (۶۴ بیتی)** | `.zip` | نسخه پرتابل و مستقل — استخراج کنید و `MahsaNG-Desktop.exe` را اجرا کنید |
| **لینوکس (دبیان / اوبونتو / مینت)** | `.deb` | بسته نصبی دبیان (`sudo dpkg -i mahsang-desktop_*.deb`) |
| **لینوکس (عمومی x86_64 / ARM64)** | `.tar.gz` | نسخه پرتابل و بدون نیاز به نصب |

---

## ✨ امکانات و قابلیت‌ها

| دسته‌بندی | قابلیت‌ها |
| :--- | :--- |
| **پروتکل‌های بومی Mahsa Xray-core** | `VMess`، `VLESS` (همراه با XTLS Vision، REALITY و XHTTP/SplitHTTP)، `MVLESS`، `Trojan`، `Shadowsocks` (شامل SS2022)، `SOCKS`، `WireGuard` (+ نویز مهسا)، `MASQUE` (پشتیبانی بومی HTTP/3 و HTTP/2 با کلید ECDSA P-256)، `Hysteria2`، `DNSTT`، `Chain` (زنجیره‌ای چندهاپ)، `Custom JSON` و پشتیبانی از `Psiphon`، `MasterDNS`، `FlowDriver`، `GooseRelay` و `Skirk` |
| **ضد فیلترینگ و فرگمنت** | **فرگمنت پکت** (`TLS` / `non-TLS` / `Generic`)، **فرگمنتور بومی TLS/HTTPS و DoH-over-Fragment**، **Fake Host و ساب‌دامین تصادفی**، **Mux و XUDP** و تنظیمات آماده اپراتورهای ایران (`همراه اول`، `ایرانسل`، `رایتل`، `شاتل`، `مخابرات`) |
| **WARP و MASQUE** | ساخت خودکار اکانت رایگان **Cloudflare WARP** با تولید کلید واقعی X25519 و پارامترهای Noise (`wnoise`، `wnoisecount`، `wnoisedelay`، `wpayloadsize`)، تنظیم **Internal WARP** برای زنجیره‌سازی **WARP Before / WARP After** و ساخت خودکار **MASQUE** |
| **یوتیوب / بدون سرور** | ساخت تک‌کلیکی کانفیگ **YouTube Direct (ServerLess TLS Fragment)** و پروکسی فرگمنت محلی |
| **کانفیگ‌های رایگان و چرخشی** | دریافت نامحدود کانفیگ رایگان از مخازن فعال و بروز گیتهاب با بروزرسانی آنی لیست سرورها + موتور **Rotating Configs** با جابجایی خودکار هنگام قطع اتصال |
| **اسکنرها و ابزارهای شبکه** | **اسکنر آی‌پی تمیز CDN** (کلودفلر و رنج دلخواه با تست TLS/SNI)، **اسکنر DNS و DoH** (با تشخیص DNS Poisoning آی‌پی‌های `10.10.34.34-36`)، **یابنده پروکسی تلگرام**، **ابزارهای شبکه و LAN (با QR)**، **تست TCP Ping**، **تست تاخیر واقعی (`generate_204`)** و **تست سرعت آپلود/دانلود** |
| **مسیریابی و مسدودسازی** | کلیدهای سریع **مسدودسازی تبلیغات (Ads Block)** و **مسدودسازی لینک‌های مخرب**، ۵ حالت مسیریابی، قوانین سفارشی، لیست **Per-App Bypass** و مدیریت **GeoIP/GeoSite** (`geoip_c4u.dat` / `geosite_c4u.dat`) |
| **یکپارچه‌سازی دسکتاپ** | **پروکسی سیستم** (ویندوز WinINET و لینوکس GNOME/KDE با بازگردانی مطمئن هنگام قطع/خروج)، **حالت TUN / VPN**، **اشتراک‌گذاری در شبکه LAN**، **System Tray**، **پشتیبان‌گیری رمزنگاری‌شده (AES-256-GCM)**، **QR Code**، **جدول قابل مرتب‌سازی با انتخاب چندتایی** و **گزارش زنده Logcat و Crash Log** |

---

## ⌨️ کلیدهای میانبر (مشابه v2rayN)

| میانبر | عملکرد |
| :--- | :--- |
| `Ctrl+A` | انتخاب همه کانفیگ‌ها |
| `Ctrl+R` | تست تاخیر واقعی (`Real Ping`) روی کانفیگ‌های انتخابی |
| `Ctrl+P` | تست `TCP Ping` روی کانفیگ‌های انتخابی |
| `Ctrl+V` | ورود کانفیگ از کلیپ‌بورد |
| `Ctrl+C` | کپی لینک کانفیگ‌های انتخابی |
| `Ctrl+E` یا `F2` | ویرایش کانفیگ انتخابی |
| `Ctrl+D` | تکثیر (Duplicate) کانفیگ‌های انتخابی |
| `Delete` | حذف کانفیگ‌های انتخابی |
| `Ctrl+Enter` | اتصال به سرور انتخابی |
| `Ctrl+Shift+D` | قطع اتصال |
| `Ctrl+Shift+R` | راه‌اندازی مجدد هسته |
| `Ctrl+U` | بروزرسانی همه اشتراک‌ها |
| `Ctrl+S` | مرتب‌سازی بر اساس پینگ |
| `Ctrl+F` | جستجو در لیست سرورها |
| `Ctrl+Q` | نمایش QR Code کانفیگ انتخابی |
| `Ctrl+T` | تست سرعت آپلود و دانلود |
| `Ctrl+G` | تنظیمات فرگمنت و GFW |
| `Ctrl+L` | مشاهده Logcat و Crash Logs |
| `Ctrl+,` | باز کردن تنظیمات |

---

## 🚀 اجرا از روی سورس

```bash
git clone https://github.com/Badgertronics/mahsaNG-desktop.git
cd mahsaNG-desktop
pip install -r requirements.txt
python mahsa_gui.py
```

در اولین اجرا از منوی کناری گزینه **آپدیت پارامترهای GFW و هسته** را باز کنید تا آخرین نسخه رسمی `GFW-knocker/Xray-core` متناسب با سیستم‌عامل شما دانلود شود.

---

## ☕ حمایت از پروژه (Donation)

اگر این ابزار به دسترسی آزاد شما به اینترنت کمک کرده است، می‌توانید از توسعه پروژه حمایت کنید:

- **بیت‌کوین (BTC)**: `bc1q3l2gxktlc3r9f6z325d920kqhv8kwctqdyvxmh`
- **اتریوم (ETH / ERC-20)**: `0x9C2Cde3575769e104E93bC934abbfE2D883e8dCa`
- **بایننس اسمارت چین (BEP20)**: `0x9C2Cde3575769e104E93bC934abbfE2D883e8dCa`

---

## 📜 اعتبار و مجوز

- توسعه‌یافته و نگهداری‌شده توسط **Mr. Honey Badger ([Badgertronics](https://github.com/Badgertronics))**.
- برگرفته از **[GFW-knocker/MahsaNG](https://github.com/GFW-knocker/MahsaNG)** و **[2dust/v2rayNG](https://github.com/2dust/v2rayNG)**.
- مبتنی بر هسته **[GFW-knocker/Xray-core](https://github.com/GFW-knocker/Xray-core)**.
- منتشرشده تحت مجوز **GNU GPL v3.0**.

</div>
