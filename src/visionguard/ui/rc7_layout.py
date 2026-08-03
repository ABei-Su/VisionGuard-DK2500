from __future__ import annotations

HEADER_H = 76
FOOTER_H = 40
MARGIN = 16
GAP = 14


def content_rect(width: int, height: int) -> tuple[int, int, int, int]:
    return MARGIN, HEADER_H + MARGIN, width - 2 * MARGIN, height - HEADER_H - FOOTER_H - 2 * MARGIN


def grid(rect: tuple[int, int, int, int], cols: int, rows: int, gap: int = GAP) -> list[tuple[int, int, int, int]]:
    x, y, w, h = rect
    cell_w = (w - gap * (cols - 1)) // cols
    cell_h = (h - gap * (rows - 1)) // rows
    out = []
    for r in range(rows):
        for c in range(cols):
            out.append((x + c * (cell_w + gap), y + r * (cell_h + gap), cell_w, cell_h))
    return out


def split_cols(rect: tuple[int, int, int, int], weights: list[float], gap: int = GAP) -> list[tuple[int, int, int, int]]:
    x, y, w, h = rect
    total = float(sum(weights)) or 1.0
    usable = w - gap * (len(weights) - 1)
    out = []
    cursor = x
    for i, wt in enumerate(weights):
        cw = int(usable * wt / total) if i < len(weights) - 1 else x + w - cursor
        out.append((cursor, y, cw, h))
        cursor += cw + gap
    return out


def split_rows(rect: tuple[int, int, int, int], weights: list[float], gap: int = GAP) -> list[tuple[int, int, int, int]]:
    x, y, w, h = rect
    total = float(sum(weights)) or 1.0
    usable = h - gap * (len(weights) - 1)
    out = []
    cursor = y
    for i, wt in enumerate(weights):
        ch = int(usable * wt / total) if i < len(weights) - 1 else y + h - cursor
        out.append((x, cursor, w, ch))
        cursor += ch + gap
    return out


def inset(rect: tuple[int, int, int, int], pad: int) -> tuple[int, int, int, int]:
    x, y, w, h = rect
    return x + pad, y + pad, max(1, w - 2 * pad), max(1, h - 2 * pad)
