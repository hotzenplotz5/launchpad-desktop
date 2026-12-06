"""One original vector asset for window, tray and Windows packaging."""
from pathlib import Path
import struct


ASSET = Path(__file__).resolve().parent / "assets" / "app.svg"
ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)


def render_icon(size):
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    renderer = QSvgRenderer(str(ASSET))
    if not renderer.isValid():
        raise ValueError("Invalid application icon asset")
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        renderer.render(painter, QRectF(0, 0, size, size))
    finally:
        painter.end()
    return image


def app_icon():
    from PySide6.QtGui import QIcon, QPixmap

    icon = QIcon()
    for size in ICON_SIZES:
        icon.addPixmap(QPixmap.fromImage(render_icon(size)))
    return icon


def encode_ico(images):
    """Encode bottom-up 32-bit Windows DIB entries from top-down BGRA pixels."""
    images = tuple(images)
    if not images or len(images) > 65535:
        raise ValueError("Invalid icon image count")
    entries, payloads = [], []
    offset = 6 + 16 * len(images)
    for size, pixels in images:
        if not 1 <= size <= 256 or len(pixels) != size * size * 4:
            raise ValueError("Invalid icon dimensions")
        stride = size * 4
        mask_stride = ((size + 31) // 32) * 4
        bitmap = bytearray()
        mask = bytearray()
        for y in range(size - 1, -1, -1):
            row = pixels[y * stride:(y + 1) * stride]
            bitmap.extend(row)
            bits = bytearray(mask_stride)
            for x in range(size):
                if row[x * 4 + 3] == 0:
                    bits[x // 8] |= 0x80 >> (x % 8)
            mask.extend(bits)
        dib = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0,
                          len(bitmap) + len(mask), 0, 0, 0, 0) + bitmap + mask
        entries.append(struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0,
                                   1, 32, len(dib), offset))
        payloads.append(dib)
        offset += len(dib)
    return struct.pack("<HHH", 0, 1, len(images)) + b"".join(entries + payloads)


def write_windows_icon(path):
    """Called by the Windows x64 build helper, not at application runtime."""
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication.instance() or QGuiApplication([])
    images = []
    for size in ICON_SIZES:
        image = render_icon(size)
        images.append((size, image.bits().tobytes()))
    Path(path).write_bytes(encode_ico(images))
