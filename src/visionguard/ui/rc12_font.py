"""Chinese-capable text drawing helpers for the RC12 product console.

This module is display-layer only. It does not touch sensor runtime, fusion,
recording, alerts, or hardware mappings.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Tuple

try:  # pragma: no cover - depends on local desktop image stack
    from PIL import Image, ImageDraw, ImageFont  # type: ignore
except Exception:  # pragma: no cover
    # The project runs from .venv, while DK-2500 desktop images may provide PIL
    # through the system Python packages. This is a read-only import fallback,
    # not a dependency install or upgrade.
    import sys
    for _system_path in ("/usr/lib/python3/dist-packages", "/usr/local/lib/python3/dist-packages"):
        if _system_path not in sys.path and Path(_system_path).exists():
            sys.path.append(_system_path)
    try:
        from PIL import Image, ImageDraw, ImageFont  # type: ignore
    except Exception:
        Image = None  # type: ignore
        ImageDraw = None  # type: ignore
        ImageFont = None  # type: ignore

FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.otf",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/arphic/ukai.ttc",
    "/usr/share/fonts/truetype/arphic/uming.ttc",
]


def find_chinese_font() -> str | None:
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    return None


@lru_cache(maxsize=48)
def _font(size: int) -> Any:
    if ImageFont is None:
        return None
    path = find_chinese_font()
    if not path:
        return None
    try:
        return ImageFont.truetype(path, max(8, int(size)))
    except Exception:
        return None


def font_status() -> Dict[str, Any]:
    path = find_chinese_font()
    return {
        "pil_available": Image is not None and ImageDraw is not None and ImageFont is not None,
        "font_found": bool(path),
        "font_path": path,
        "fallback": None if path else "CN_FONT_NOT_FOUND fallback ascii",
    }


def measure_text_cn(text: str, size: int = 24) -> Tuple[int, int]:
    font = _font(size)
    if font is None or ImageDraw is None or Image is None:
        # Approximate CJK as a little wider than Latin for layout fallback.
        return (max(1, int(len(str(text)) * size * 0.58)), int(size * 1.25))
    dummy = Image.new("RGB", (8, 8))
    draw = ImageDraw.Draw(dummy)
    box = draw.textbbox((0, 0), str(text), font=font)
    return (max(1, box[2] - box[0]), max(1, box[3] - box[1]))


def draw_text_cn(canvas: Any, text: str, x: int, y: int, size: int = 24, color: Tuple[int, int, int] = (255, 255, 255), weight: str = "regular") -> bool:
    """Draw Chinese/ASCII text onto an OpenCV BGR canvas using PIL when possible.

    ``x`` and ``y`` follow the OpenCV convention used by the existing UI: ``y`` is
    treated as the text baseline. If PIL/font is unavailable the caller should
    fall back to ``cv2.putText``.
    """
    if Image is None or ImageDraw is None:
        return False
    font = _font(size)
    if font is None:
        return False
    try:
        image = Image.fromarray(canvas)
        draw = ImageDraw.Draw(image)
        # The canvas is BGR, but PIL writes raw tuple values back into the same
        # array. Passing the existing BGR tuple preserves the intended OpenCV color.
        draw.text((int(x), max(0, int(y - size * 0.86))), str(text), font=font, fill=tuple(int(v) for v in color))
        canvas[:] = image
        return True
    except Exception:
        return False


def draw_text_center_cn(canvas: Any, text: str, cx: int, cy: int, size: int = 24, color: Tuple[int, int, int] = (255, 255, 255)) -> bool:
    """Draw text centered on (cx, cy) using PIL's actual text bounding box."""
    if Image is None or ImageDraw is None:
        return False
    font = _font(size)
    if font is None:
        return False
    try:
        image = Image.fromarray(canvas)
        draw = ImageDraw.Draw(image)
        text_s = str(text)
        box = draw.textbbox((0, 0), text_s, font=font)
        w = max(1, box[2] - box[0])
        h = max(1, box[3] - box[1])
        x = int(cx - w / 2 - box[0])
        y = int(cy - h / 2 - box[1])
        draw.text((x, y), text_s, font=font, fill=tuple(int(v) for v in color))
        canvas[:] = image
        return True
    except Exception:
        return False
