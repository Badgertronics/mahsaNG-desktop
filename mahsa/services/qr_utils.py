"""QR Code generation (for server/LAN sharing) and decoding (from image file)."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image

try:
    import qrcode

    HAS_QRCODE = True
except ImportError:  # pragma: no cover
    HAS_QRCODE = False


def generate_qr_png_bytes(data: str, box_size: int = 8, border: int = 2) -> bytes:
    if not HAS_QRCODE:
        raise RuntimeError("qrcode package is not installed. Run: pip install qrcode")
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def save_qr_png(data: str, output_path: Path | str) -> Path:
    out = Path(output_path)
    out.write_bytes(generate_qr_png_bytes(data))
    return out


def decode_qr_from_image(image_path: Path | str) -> str:
    """Decode QR code text from an image file using cv2 or pyzbar if installed."""
    path = Path(image_path)
    if not path.is_file():
        raise FileNotFoundError(str(path))

    try:
        import cv2  # type: ignore

        img = cv2.imread(str(path))
        detector = cv2.QRCodeDetector()
        text, _, _ = detector.detectAndDecode(img)
        if text:
            return text
    except ImportError:
        pass

    try:
        from pyzbar.pyzbar import decode as zbar_decode  # type: ignore

        with Image.open(path) as im:
            decoded = zbar_decode(im)
            if decoded:
                return decoded[0].data.decode("utf-8", errors="replace")
    except ImportError:
        pass

    raise RuntimeError(
        "No QR decoder backend found (install 'opencv-python-headless' or 'pyzbar') — "
        "or paste the URI directly via Import from Clipboard."
    )
