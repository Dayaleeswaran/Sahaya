"""Render Sahaya's README identity from the supplied, unmodified logo.

Requires Python 3.10+, fonttools, Pillow and PyMuPDF. Run from any directory:
    python assets/_build/readme_brand.py

Outputs: a 6-second GIF, a static PNG, five local badges and a journey SVG.
The SVG scene is sampled at 15 fps, so motion does not rely on GitHub executing
SVG animation. The first frame is a complete, readable composition.
Fonts are converted to paths; no web fonts or network requests are required.
Defaults use Windows Georgia/Segoe UI; override with SAHAYA_SERIF_FONT and
SAHAYA_SANS_FONT when building on another OS. The supplied artwork is embedded
as-is, with its original background and lettering intact.
"""
from __future__ import annotations

import base64
import io
import math
import os
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

import pymupdf
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets"
SERIF = os.environ.get("SAHAYA_SERIF_FONT", "C:/Windows/Fonts/georgiab.ttf")
SANS = os.environ.get("SAHAYA_SANS_FONT", "C:/Windows/Fonts/segoeui.ttf")
FONTS = {"serif": TTFont(SERIF), "sans": TTFont(SANS)}
CREAM, GOLD, MINT, MUTED = "#fff4de", "#dfb75f", "#a6d5c2", "#abc4b9"
W, H = 1200, 520
LOGO = base64.b64encode((ROOT / "Sahaya_ Hands guiding Sri Lankan access.png").read_bytes()).decode()


@lru_cache(maxsize=256)
def outline(label, size, family="sans", tracking=0):
    font = FONTS[family]
    scale = size / font["head"].unitsPerEm
    glyphset, cmap = font.getGlyphSet(), font.getBestCmap()
    x, paths = 0.0, []
    for ch in label:
        name = cmap.get(ord(ch), ".notdef")
        pen = SVGPathPen(glyphset)
        glyphset[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x, 0)))
        paths.append(pen.getCommands())
        x += font["hmtx"][name][0] * scale + tracking
    return " ".join(paths), x - tracking


def text(label, x, y, size, color=CREAM, family="sans", tracking=0, anchor="start"):
    path, width = outline(label, size, family, tracking)
    x -= width / 2 if anchor == "middle" else width if anchor == "end" else 0
    return f'<path fill="{color}" transform="translate({x:.2f} {y:.2f})" d="{path}"/>'


def doc(w, h, title, body, desc=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc">'
            f'<title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc>{body}</svg>')


def scene(t=0.0):
    phase = t / 6 * math.tau
    b = ['<defs><linearGradient id="bg" x2="1" y2="1"><stop stop-color="#061e1b"/>'
         '<stop offset="1" stop-color="#123d32"/></linearGradient>'
         '<clipPath id="frame"><rect x="1" y="1" width="1198" height="518" rx="24"/></clipPath>'
         '<clipPath id="seal"><rect x="-153" y="-153" width="306" height="306" rx="153"/></clipPath></defs>',
         '<rect x="1" y="1" width="1198" height="518" rx="24" fill="#0b2923" stroke="#35604d"/>',
         '<g clip-path="url(#frame)">']
    # Sparse cartographic grid, rather than a second competing illustration.
    for x in range(30, 1200, 40):
        for y in range(30, 520, 40):
            b.append(f'<circle cx="{x}" cy="{y}" r=".7" fill="{MINT}" opacity=".11"/>')
    b += ['<path d="M410 43H1160M410 465H1160" stroke="#416154" stroke-width="1"/>',
          text("SAHAYA / CITIZEN ACCESS", 42, 37, 10, MINT, tracking=2),
          text("SRI LANKA  /  DEVFEST 2026", 1158, 37, 10, MINT, tracking=1.8, anchor="end")]
    # The original logo remains intact inside a warm seal; its slow tilt is
    # surrounded by moving conversation particles and signal rings.
    bob = 4 * math.sin(phase)
    b.append(f'<g transform="translate(211 {251 + bob:.3f})">')
    b.append('<circle r="182" fill="none" stroke="#8e7844" stroke-opacity=".32"/>')
    b.append('<circle r="169" fill="none" stroke="#dfb75f" stroke-dasharray="2 14" stroke-opacity=".6"/>')
    for i, color in enumerate((GOLD, MINT, "#cf7885")):
        a = phase + i * math.tau / 3
        px, py = 182 * math.cos(a), 182 * math.sin(a)
        b.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="5" fill="{color}"/>')
        b.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="10" fill="none" stroke="{color}" opacity=".25"/>')
    b.append(f'<g transform="rotate({1.8 * math.sin(phase):.3f})">')
    b.append('<rect x="-147" y="-147" width="294" height="294" fill="#fdf5e7" stroke="#dfb75f" stroke-width="2"/>')
    b.append(f'<image x="-143" y="-143" width="286" height="286" '
             f'xlink:href="data:image/png;base64,{LOGO}"/></g></g>')
    b += [text("THREE LANGUAGES. ONE OPEN DOOR.", 211, 472, 9, GOLD, tracking=1.25, anchor="middle"),
          '<rect x="437" y="80" width="228" height="25" rx="12.5" fill="#244c3b" stroke="#46634a"/>',
          '<circle cx="451" cy="92.5" r="3" fill="#dfb75f"/>',
          text("PUBLIC SERVICES, MADE SIMPLE", 462, 96, 8.5, CREAM, tracking=1.2)]
    # Each letter has its own orbit: vertical drift, sideways drift, seesaw,
    # diagonal drift, counter-turn and a small final lift. No blank first frame.
    x = 432
    motions = ((0, 7, -3), (5, 0, 2), (0, -6, 2.5), (-4, 5, -2), (4, -5, 3), (0, 6, -1.5))
    for i, ch in enumerate("Sahaya"):
        d, width = outline(ch, 100, "serif")
        wave = math.sin(phase + i * .7)
        dx, dy, tilt = motions[i]
        b.append(f'<g transform="translate({x:.2f} 210)"><g transform="translate({dx*wave:.3f} {dy*wave:.3f}) '
                 f'rotate({tilt*wave:.3f} {width/2:.2f} -35)"><path d="{d}" fill="{CREAM if i < 3 else GOLD}"/></g></g>')
        x += width - 3
    b += [text("Ask before you go.", 437, 260, 29, CREAM),
          text("Leave home ready.", 437, 298, 29, MINT),
          text("A voice-first guide to Sri Lankan government services.", 439, 337, 15, MUTED),
          '<path d="M438 362H1142" stroke="#416154"/>']
    for i, (label, sub, cx) in enumerate((("01 / ASK", "Call or chat", 439), ("02 / PREPARE", "Check your papers", 685), ("03 / VISIT", "Go with confidence", 931))):
        b += [text(label, cx, 393, 10, GOLD, tracking=1.6), text(sub, cx, 419, 16, CREAM)]
        if i < 2:
            ax = cx + 195
            flow = 3 * math.sin(phase - i * .9)
            b.append(f'<path transform="translate({flow:.2f} 0)" d="M{ax} 404h22m-5-5 5 5-5 5" '
                     f'fill="none" stroke="{MINT}" stroke-width="1.5"/>')
    b += [text("VOICE + CHAT + DOCUMENTS", 439, 488, 9, MINT, tracking=1.7),
          text("DESIGNED AROUND PEOPLE", 1158, 488, 9, MINT, tracking=1.5, anchor="end"), '</g>']
    return doc(W, H, "Sahaya — Public services, made simple.", "".join(b),
               "The supplied Sahaya logo floats inside a conversation orbit. Six independently moving letters accompany a three-step journey: ask, prepare, visit.")


ICONS = {
    "languages": '<path d="M4 5h10M9 3v2m-3 0c0 5 5 8 7 9M12 5c0 5-5 8-8 10m9 1 3-8 3 8m-5-3h4"/>',
    "channels": '<path d="M4 4h15v10h-8l-5 4v-4H4z"/><circle cx="8" cy="9" r=".6"/><circle cx="12" cy="9" r=".6"/><circle cx="16" cy="9" r=".6"/>',
    "ai": '<path d="m11 2 2.5 6.5L20 11l-6.5 2.5L11 20l-2.5-6.5L2 11l6.5-2.5z"/>',
    "scope": '<path d="M5 3h12v16H5zM8 7h6M8 11h6M8 15h4"/>',
    "status": '<circle cx="11" cy="11" r="8"/><path d="M11 6v5l3 2"/>',
}


def badge(key, label, value, color):
    _, a = outline(label, 11)
    _, v = outline(value, 11)
    split, w = int(a + 41), int(a + v + 63)
    b = [f'<defs><clipPath id="c"><rect width="{w}" height="29" rx="5"/></clipPath></defs>',
         f'<g clip-path="url(#c)"><rect width="{w}" height="29" fill="#233d36"/>',
         f'<rect x="{split}" width="{w-split}" height="29" fill="{color}"/></g>',
         f'<g transform="translate(7 4) scale(.9)" fill="none" stroke="#d4e5dc" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round">{ICONS[key]}</g>',
         text(label, 31, 19, 11, CREAM), text(value, split + 11, 19, 11, "#ffffff")]
    return doc(w, 29, f"{label}: {value}", "".join(b))


def journey():
    b = ['<rect x="1" y="1" width="1198" height="198" rx="16" fill="#0b2923" stroke="#355247"/>',
         text("FROM A QUESTION TO A PREPARED VISIT", 33, 35, 10, GOLD, tracking=2)]
    for i, (title, line1, line2) in enumerate((("Ask naturally", "Call in Sinhala, Tamil or English.", "Or type in Singlish / Tanglish."),
                                             ("Prepare with clarity", "Get sources, a document checklist", "and help with the official form."),
                                             ("Visit with confidence", "Bring the right papers and know", "what to ask at the counter."))):
        x = 34 + i * 398
        b += [text(f"0{i+1}", x, 83, 26, GOLD, "serif"), text(title, x + 49, 82, 21, CREAM),
              text(line1, x, 124, 15, MUTED), text(line2, x, 148, 15, MUTED)]
        if i < 2:
            b.append(f'<path d="M{x+356} 67v90" stroke="#355247"/>')
    return doc(1200, 200, "Ask, prepare, visit", "".join(b))


def render(svg, width=1200):
    with pymupdf.open(stream=svg.encode(), filetype="svg") as source:
        pdf = source.convert_to_pdf()
    with pymupdf.open("pdf", pdf) as document:
        pix = document[0].get_pixmap(matrix=pymupdf.Matrix(width / W, width / W), alpha=False)
        return Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    render(scene()).save(OUT / "sahaya-hero-static.png", optimize=True)
    # Shared palette prevents frame-to-frame color shimmer in the original logo.
    palette = render(scene(), 960).quantize(colors=192)
    frames = []
    for n in range(90):
        frame = render(scene(n / 15), 960).quantize(palette=palette, dither=Image.Dither.NONE)
        frames.append(frame)
        if n % 30 == 0:
            print(f"Rendering frame {n + 1}/90", flush=True)
    frames[0].save(OUT / "sahaya-hero.gif", save_all=True, append_images=frames[1:],
                   duration=[70, 60, 70] * 30, loop=0, optimize=True, disposal=1)
    for args in (("languages", "voice", "si / ta / en", "#336750"),
                 ("channels", "channels", "call + chat + web", "#346b70"),
                 ("ai", "AI", "Google Gemini", "#85612f"),
                 ("scope", "pilot scope", "3 services", "#824652"),
                 ("status", "status", "in development", "#536947")):
        (OUT / f"badge-{args[0]}.svg").write_text(badge(*args), encoding="utf-8")
    (OUT / "sahaya-journey.svg").write_text(journey(), encoding="utf-8")
    for name in ("sahaya-hero.gif", "sahaya-hero-static.png", "sahaya-journey.svg"):
        print(f"{name}: {(OUT / name).stat().st_size / 1024:.0f} KB")
