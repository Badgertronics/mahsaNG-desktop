#!/usr/bin/env bash
set -euo pipefail

VERSION="${1:-1.0.0}"
VERSION="${VERSION#v}"
ARCH="${2:-amd64}"
TAR_ARCH="${3:-x86_64}"

echo "Building MahsaNG Desktop v${VERSION} for Linux (${ARCH} / ${TAR_ARCH})..."
python3 -m pip install --upgrade pip pyinstaller
python3 -m pip install -r requirements.txt

pyinstaller --noconfirm --clean --windowed \
    --name "mahsang-desktop" \
    --add-data "assets:assets" \
    --collect-submodules mahsa \
    --hidden-import PySide6.QtSvg \
    --hidden-import PySide6.QtSvgWidgets \
    mahsa_gui.py

mkdir -p dist_release
tar -czf "dist_release/MahsaNG-Desktop-v${VERSION}-linux-${TAR_ARCH}.tar.gz" -C dist mahsang-desktop

PKG_ROOT="dist/deb_build/mahsang-desktop_${VERSION}_${ARCH}"
rm -rf "${PKG_ROOT}"
mkdir -p "${PKG_ROOT}/DEBIAN"
mkdir -p "${PKG_ROOT}/opt/mahsang-desktop"
mkdir -p "${PKG_ROOT}/usr/bin"
mkdir -p "${PKG_ROOT}/usr/share/applications"
mkdir -p "${PKG_ROOT}/usr/share/icons/hicolor/256x256/apps"

cp -r dist/mahsang-desktop/* "${PKG_ROOT}/opt/mahsang-desktop/"
cp assets/icon.png "${PKG_ROOT}/usr/share/icons/hicolor/256x256/apps/mahsang-desktop.png"

cat > "${PKG_ROOT}/usr/bin/mahsang-desktop" <<'EOF'
#!/usr/bin/env bash
exec /opt/mahsang-desktop/mahsang-desktop "$@"
EOF
chmod +x "${PKG_ROOT}/usr/bin/mahsang-desktop"

cat > "${PKG_ROOT}/usr/share/applications/mahsang-desktop.desktop" <<'EOF'
[Desktop Entry]
Name=MahsaNG Desktop
Comment=Cross-platform V2Ray/Xray VPN Client with Fragment, DoH, WARP Noise & MASQUE
Exec=/usr/bin/mahsang-desktop %u
Icon=mahsang-desktop
Terminal=false
Type=Application
Categories=Network;VPN;
MimeType=x-scheme-handler/vmess;x-scheme-handler/vless;x-scheme-handler/trojan;x-scheme-handler/ss;x-scheme-handler/v2rayng;x-scheme-handler/mahsa;
EOF

cat > "${PKG_ROOT}/DEBIAN/control" <<EOF
Package: mahsang-desktop
Version: ${VERSION}
Section: net
Priority: optional
Architecture: ${ARCH}
Maintainer: Badgertronics <Badgertronics@users.noreply.github.com>
Description: Cross-platform Windows & Linux desktop rewrite of MahsaNG
 V2Ray/Xray GUI client with native Mahsa Xray-core support for MASQUE,
 Hysteria2, WireGuard Noise, TLS/HTTPS Fragment, DoH, Rotating Configs,
 and CDN/DNS Scanners.
EOF

dpkg-deb --build "${PKG_ROOT}" "dist_release/mahsang-desktop_${VERSION}_${ARCH}.deb"
ls -lh dist_release/
