"""Text -> SVG path outlines (HarfBuzz shaping + variable-font instancing).

Converting text to outlines means the README SVGs render identically on every
device: GitHub serves SVGs through <img>, which cannot load web fonts, and many
systems have no Sinhala / Tamil font installed.  All fonts used are SIL OFL.
"""
from __future__ import annotations

import os
import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

FONT_DIR = os.environ.get("HELAGOV_FONT_DIR", os.path.join(os.path.dirname(__file__), "fonts"))
FONTS = {
    "latin": "Montserrat.ttf",
    "sinhala": "NotoSinhala.ttf",
    "tamil": "NotoTamil.ttf",
    "mono": "JetBrainsMono.ttf",
}
_cache: dict = {}


def _font(kind: str, wght: int):
    key = (kind, wght)
    if key not in _cache:
        blob = hb.Blob.from_file_path(os.path.join(FONT_DIR, FONTS[kind]))
        face = hb.Face(blob)
        font = hb.Font(face)
        font.set_variations({"wght": wght})
        _cache[key] = (font, face.upem)
    return _cache[key]


def _script_of(ch: str) -> str:
    cp = ord(ch)
    if 0x0D80 <= cp <= 0x0DFF:
        return "sinhala"
    if 0x0B80 <= cp <= 0x0BFF:
        return "tamil"
    return "latin"


def _runs(text: str):
    """Split mixed-script text into runs; spaces/punctuation stick to the current run."""
    runs: list[list] = []
    for ch in text:
        s = _script_of(ch)
        if runs and (s == runs[-1][0] or (s == "latin" and not ch.isalnum())
                     or (runs[-1][0] == "latin" and not runs[-1][1].strip())):
            if runs[-1][0] == "latin" and not runs[-1][1].strip() and s != "latin":
                runs[-1][0] = s
            runs[-1][1] += ch
        else:
            runs.append([s, ch])
    return runs


def glyphs(text: str, size: float, wght: int = 700, tracking: float = 0.0, mono: bool = False, features=None):
    """Return ([ {d, x, adv, char} ... ], total_width).

    Paths are positioned with the pen origin at (x, 0) on the baseline, y down.
    `tracking` is extra px added after every glyph (letter-spacing).
    """
    out, pen_x = [], 0.0
    for kind, chunk in _runs(text):
        if mono and kind == "latin":
            kind = "mono"
        font, upem = _font(kind, wght)
        buf = hb.Buffer()
        buf.add_str(chunk)
        buf.guess_segment_properties()
        hb.shape(font, buf, features or {})
        s = size / upem
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            svg = SVGPathPen(None, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
            ox = pen_x + pos.x_offset * s
            oy = -pos.y_offset * s
            font.draw_glyph_with_pen(info.codepoint, TransformPen(svg, (s, 0, 0, -s, ox, oy)))
            adv = pos.x_advance * s
            out.append({"d": svg.getCommands(), "x": pen_x, "adv": adv,
                        "char": chunk[info.cluster] if info.cluster < len(chunk) else ""})
            pen_x += adv + tracking
    return out, pen_x - (tracking if out else 0)


def text_path(text: str, size: float, wght: int = 700, tracking: float = 0.0, mono=False, features=None):
    """Whole string as one path d + width."""
    gs, w = glyphs(text, size, wght, tracking, mono, features)
    return " ".join(g["d"] for g in gs if g["d"]), w


def text_el(text, x, y, size, wght=700, fill="currentColor", anchor="start",
            tracking=0.0, extra="", mono=False, features=None):
    """An SVG <path> element for `text` with its baseline at (x, y)."""
    d, w = text_path(text, size, wght, tracking, mono, features)
    if anchor == "middle":
        x -= w / 2
    elif anchor == "end":
        x -= w
    return f'<path transform="translate({x:.1f} {y:.1f})" fill="{fill}" d="{d}" {extra}/>', w
