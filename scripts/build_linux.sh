#!/usr/bin/env bash
set -euo pipefail

VERSION="${1:-1.0.0}"
ARCH="${2:-amd64}"

echo "Building MahsaNG Desktop v${VERSION} for Linux (${ARCH})..."
python3 -m pip install --upgrade pip pyinstaller
python3 -m pip install -r requirements.txt

pyinstaller --noconfirm --clean --windowed \
    --name "mahsang-desktop" \
    --add-data "assets:assets" \
    mahsa_gui.py

# Portable tarball
mkdir -p dist/release
tar -czf "dist/release/MahsaNG-Desktop-v${VERSION}-linux-${ARCH}.tar.gz" -C dist mahsang-desktop

# Debian .deb package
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
Comment=Cross-platform V2Ray/Xray VPN Client with Fragment, DoH & WARP Noise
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
 V2Ray/Xray GUI client with TLS/HTTPS Fragment, DoH over Fragment,
 WireGuard/WARP Noise, MASQUE, Rotating Configs, and CDN/DNS Scanners.
EOF

dpkg-deb --build "${PKG_ROOT}" "dist/release/mahsang-desktop_${VERSION}_${ARCH}.deb"
echo "Linux packages ready in dist/release/"
