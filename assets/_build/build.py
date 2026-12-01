"""Builds every animated SVG used by the Sahaya README.

    pip install uharfbuzz fonttools
    python assets/_build/fetch_fonts.py      # one-time: downloads the OFL fonts
    python assets/_build/build.py            # writes assets/*.svg (dark + light)

Fonts (all SIL OFL) are read from assets/_build/fonts or $HELAGOV_FONT_DIR:
Montserrat, Noto Sans Sinhala, Noto Sans Tamil, JetBrains Mono (variable TTFs
from github.com/google/fonts).  Text is converted to outlines so the SVGs look
identical everywhere; animations are pure CSS + SMIL (no JS), which GitHub
renders inside <img>.
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass

from glyphs import glyphs, text_el, text_path

OUT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))


# ───────────────────────────── palettes ─────────────────────────────
@dataclass
class P:
    name: str
    bg1: str
    bg2: str
    ink: str      # main text / pillars
    muted: str
    gold: str
    gold2: str
    maroon: str
    line: str
    surface: str
    chat: str
    on_col: str   # text drawn on top of pillars


DARK = P("dark", "#081430", "#13295C", "#F6F0E2", "#A9B6D8", "#E3AE4A", "#C08A2E",
         "#B23434", "rgba(246,240,226,.16)", "rgba(246,240,226,.05)", "#8DB7FF", "#0B1838")
LIGHT = P("light", "#FFFCF5", "#F1E9D8", "#12204A", "#55628A", "#C9952F", "#9E7322",
          "#8A1C1C", "rgba(18,32,74,.16)", "rgba(18,32,74,.045)", "#2F5DB8", "#FFFCF5")

BASE_CSS = (".a{transform-box:fill-box}"
            "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")


def svg_doc(w, h, title, desc, css, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'role="img" aria-labelledby="t d" fill="none">'
            f'<title id="t">{title}</title><desc id="d">{desc}</desc>'
            f'<style>{BASE_CSS}{css}</style>{body}</svg>')


def card(w, h, p: P, rx=26):
    return (f'<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{p.bg1}"/><stop offset="1" stop-color="{p.bg2}"/></linearGradient>'
            f'<pattern id="dots" width="26" height="26" patternUnits="userSpaceOnUse">'
            f'<circle cx="2" cy="2" r="1.1" fill="{p.ink}" opacity=".07"/></pattern>'
            f'<clipPath id="cardclip"><rect x="4" y="4" width="{w-8}" height="{h-8}" rx="{rx}"/></clipPath></defs>'
            f'<rect x="4" y="4" width="{w-8}" height="{h-8}" rx="{rx}" fill="url(#bg)"/>'
            f'<rect x="4" y="4" width="{w-8}" height="{h-8}" rx="{rx}" fill="url(#dots)"/>'
            f'<rect x="4.5" y="4.5" width="{w-9}" height="{h-9}" rx="{rx}" stroke="{p.gold}" stroke-opacity=".28"/>')


def T(text, x, y, size, wght=700, fill="#000", anchor="start", tracking=0.0, extra="", mono=False,
      features=None):
    return text_el(text, x, y, size, wght, fill, anchor, tracking, extra, mono, features)[0]


def W(text, size, wght=700, tracking=0.0, mono=False):
    return text_path(text, size, wght, tracking, mono)[1]


def chip(x, y, label, p: P, cls="", dot=True):
    """Small uppercase pill: '● LABEL'."""
    tw = W(label, 10.5, 700, 2.1)
    w = tw + (40 if dot else 26)
    s = (f'<g class="{cls}"><rect x="{x}" y="{y}" width="{w:.1f}" height="26" rx="13" fill="{p.gold}" '
         f'fill-opacity=".12" stroke="{p.gold}" stroke-opacity=".45"/>')
    if dot:
        s += f'<circle cx="{x+15}" cy="{y+13}" r="3.2" fill="{p.gold}"/>'
    s += T(label, x + (26 if dot else 13), y + 17, 10.5, 700, p.gold, tracking=2.1) + '</g>'
    return s, w


# ───────────────────────────── icons (24×24) ─────────────────────────────
ICON_PHONE = ("M6.6 10.8c1.4 2.8 3.8 5.1 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20"
              "c0 .6-.4 1-1 1C10.6 21 3 13.4 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.5.6 3.6.1.3 0 .7-.2 1z")
ICON_CHAT = "M4 4h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-5 4v-4H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z"
ICON_HOME = "M3 11.5 12 3.5l9 8V21h-6.5v-6h-5v6H3z"
ICON_CHECK = "M5 12.5l4.2 4.2L19 7"
ICON_X = "M7 7l10 10M17 7 7 17"


def icon(d, x, y, s, color, stroke=False, sw=2.4):
    k = s / 24
    if stroke:
        return (f'<path transform="translate({x} {y}) scale({k:.3f})" d="{d}" stroke="{color}" '
                f'stroke-width="{sw/k:.2f}" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')
    return f'<path transform="translate({x} {y}) scale({k:.3f})" d="{d}" fill="{color}"/>'


def icon_globe(x, y, s, color):
    c, r = s / 2, s * 0.42
    return (f'<g transform="translate({x} {y})" stroke="{color}" stroke-width="1.8" fill="none">'
            f'<circle cx="{c}" cy="{c}" r="{r}"/><ellipse cx="{c}" cy="{c}" rx="{r*.45:.1f}" ry="{r}"/>'
            f'<path d="M{c-r} {c}H{c+r}"/></g>')


# ───────────────────────────── the emblem ─────────────────────────────
# Traced from the Sahaya logo (source image coordinates, 1920×822 canvas).
ROOF = "M372 150 612 266H122Z"
ENTAB = "M92 272H650L658 280V306H86V280Z"
COL_L = "M126 322H220V346H204V560H224V582H132V560H150V346H126Z"
COL_R = "M524 322H618V346H594V560H612V582H520V560H540V346H524Z"
MIDDLE = "M248 322H496V346H486V600H426V488H318V600H258V346H248ZM318 346V386H426V346Z"
DOOR_L = "M320 492 352 500V594L320 602Z"
DOOR_R = "M424 492 392 500V594L424 602Z"
BOOK_L = "M96 604Q250 584 372 664V686Q240 624 60 652Z"
BOOK_R = "M648 604Q494 584 372 664V686Q504 624 684 652Z"
DOOR_CX, DOOR_CY = 372, 545


def emblem_static(p: P, x, y, scale, col=None):
    col = col or p.ink
    return (f'<g transform="translate({x} {y}) scale({scale}) translate(-60 -150)">'
            f'<path d="{ROOF}" fill="{p.gold}"/><path d="{ENTAB}" fill="{p.gold2}"/>'
            f'<rect x="318" y="488" width="108" height="112" fill="{p.gold}" opacity=".35"/>'
            f'<path d="{COL_L}" fill="{col}"/><path d="{COL_R}" fill="{col}"/>'
            f'<path d="{MIDDLE}" fill="{col}" fill-rule="evenodd"/>'
            f'<path d="{DOOR_L}" fill="{p.maroon}"/><path d="{DOOR_R}" fill="{p.maroon}"/>'
            f'<path d="{BOOK_L}" fill="{col}"/><path d="{BOOK_R}" fill="{col}"/></g>')


# ═════════════════════════════ 1. HERO (3D) ═════════════════════════════
def hero(p: P):
    import hero3d
    shapes = dict(ROOF=ROOF, ENTAB=ENTAB, COL_L=COL_L, COL_R=COL_R, MIDDLE=MIDDLE,
                  DOOR_L=DOOR_L, DOOR_R=DOOR_R, BOOK_L=BOOK_L, BOOK_R=BOOK_R)
    css, body = hero3d.build(p, card, chip, T, W, shapes)
    return svg_doc(1280, 480, "Sahaya: public services, made simple",
                   "A 3D Sahaya emblem assembles from slices and slowly turns above a moving perspective floor, "
                   "with glowing dots orbiting it. The extruded 3D letters of Sahaya stand up one by one. "
                   "Tagline: Public services, made simple.", css, body)


# ═════════════════════════════ 2. CHANNELS ═════════════════════════════
def channels(p: P):
    Wd, Hd = 1280, 640
    css, b = [], [card(Wd, Hd, p)]
    c, _ = chip(60, 46, "FIVE WAYS IN · ONE BRAIN", p)
    b.append(c)
    b.append(T("Every channel reaches the same tools, so every answer matches.", 60, 112, 26, 700, p.ink))

    chans = [("WhatsApp call", "WebRTC", ICON_PHONE, 196, "v"),
             ("Phone call", "Twilio Media Streams", ICON_PHONE, 256, "v"),
             ("Web call button", "WebRTC", "globe", 316, "v"),
             ("Web chat", "React UI", ICON_CHAT, 432, "c"),
             ("WhatsApp chat", "Cloud API webhook", ICON_CHAT, 492, "c")]
    b.append(T("VOICE", 60, 166, 10, 700, p.muted, tracking=2.4))
    b.append(T("CHAT", 60, 402, 10, 700, p.muted, tracking=2.4))
    VA, CA = (430, 256), (430, 462)
    paths = []
    for i, (lab, sub, ic, y, kind) in enumerate(chans):
        col = p.gold if kind == "v" else p.chat
        b.append(f'<g class="a pop" style="animation-delay:{.15*i:.2f}s">'
                 f'<rect x="60" y="{y-24}" width="250" height="48" rx="14" fill="{p.surface}" stroke="{p.line}"/>'
                 f'<circle cx="86" cy="{y}" r="15" fill="{col}" fill-opacity=".16"/>')
        b.append(icon_globe(77, y - 9, 18, col) if ic == "globe" else icon(ic, 77, y - 9, 18, col))
        b.append(T(lab, 112, y - 2, 14.5, 700, p.ink) + T(sub, 112, y + 14, 10.5, 500, p.muted) + '</g>')
        tx_, ty_ = VA if kind == "v" else CA
        paths.append((f"M310 {y}C370 {y} 370 {ty_} {tx_} {ty_}", col, i * .35))

    def box(x, y, w, h, small, big, sub, sub2, col, delay):
        return (f'<g class="a pop" style="animation-delay:{delay}s">'
                f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="18" fill="{p.surface}" stroke="{col}" '
                f'stroke-opacity=".6"/>'
                + T(small, x + 22, y + 30, 10, 700, col, tracking=2.4)
                + T(big, x + 22, y + 62, 24, 800, p.ink)
                + T(sub, x + 22, y + 86, 12, 500, p.muted, mono=True)
                + T(sub2, x + 22, y + 106, 12, 600, p.ink) + '</g>')
    b.append(box(430, 196, 290, 124, "VOICE AGENT", "Gemini Live", "gemini-3.8-live", "speaks si · ta · en",
                 p.gold, .8))
    b.append(box(430, 402, 290, 124, "CHAT AGENT", "Gemini Flash", "detect style → answer", "si · ta · en · Singlish · Tanglish",
                 p.chat, .95))
    paths.append(("M720 258C760 258 760 300 800 300", p.gold, .2))
    paths.append(("M720 462C760 462 760 420 800 420", p.chat, .5))
    b.append(T("function", 728, 318, 10.5, 500, p.muted, mono=True) + T("calling", 728, 332, 10.5, 500, p.muted, mono=True))

    # tools
    b.append(f'<g class="a pop" style="animation-delay:1.1s">'
             f'<rect x="800" y="196" width="270" height="330" rx="18" fill="{p.surface}" stroke="{p.ink}" '
             f'stroke-opacity=".35"/>'
             + T("SHARED TOOLS", 822, 226, 10, 700, p.gold, tracking=2.4)
             + T("tools.py", 822, 256, 20, 700, p.ink, mono=True))
    fns = ["search_gov_kb()", "check_documents()", "explain_letter()", "prefill_form()"]
    for i, f in enumerate(fns):
        y = 290 + i * 54
        b.append(f'<rect class="a hl" style="animation-delay:{1.6 + i*1.1:.1f}s" x="816" y="{y-6}" width="238" '
                 f'height="40" rx="10" fill="{p.gold}" opacity=".07"/>'
                 + T(f, 832, y + 19, 14, 600, p.ink, mono=True))
    b.append('</g>')
    css.append("@keyframes hl{0%,8%{opacity:.07}14%,26%{opacity:.32}34%,100%{opacity:.07}}"
               ".hl{animation:hl 4.4s ease-in-out infinite both}")
    paths.append(("M1070 360H1130", p.gold, .1))
    # knowledge base cylinder
    kx, ky = 1180, 300
    b.append(f'<g class="a pop" style="animation-delay:1.3s">'
             f'<path d="M{kx-46} {ky}v104c0 12 20.6 22 46 22s46-10 46-22V{ky}" fill="{p.gold}" fill-opacity=".16" '
             f'stroke="{p.gold}" stroke-width="1.6"/>'
             f'<ellipse cx="{kx}" cy="{ky}" rx="46" ry="16" fill="{p.gold}" fill-opacity=".3" stroke="{p.gold}" '
             f'stroke-width="1.6"/>'
             f'<path d="M{kx-46} {ky+36}c0 12 20.6 22 46 22s46-10 46-22M{kx-46} {ky+70}c0 12 20.6 22 46 22s46-10 46-22" '
             f'stroke="{p.gold}" stroke-opacity=".6" stroke-width="1.2"/>'
             + T("Knowledge", kx, ky + 160, 13, 700, p.ink, anchor="middle")
             + T("base", kx, ky + 177, 13, 700, p.ink, anchor="middle")
             + T("official sources", kx, ky + 196, 10, 500, p.muted, anchor="middle") + '</g>')

    # paper-to-knowledge lane
    lane_y = 588
    b.append(T("PAPER-TO-KNOWLEDGE", 60, lane_y + 4, 10, 700, p.muted, tracking=2.4))
    steps = ["Officer snaps a notice", "Gemini vision drafts", "Officer approves", "Goes live in the KB"]
    x = 250
    for i, s in enumerate(steps):
        w = W(s, 12, 600) + 30
        hi = i == 2
        b.append(f'<g class="a pop" style="animation-delay:{1.5 + i*.2:.1f}s"><rect x="{x}" y="{lane_y-17}" '
                 f'width="{w:.0f}" height="30" rx="15" fill="{p.gold if hi else p.surface}" '
                 f'fill-opacity="{.2 if hi else 1}" stroke="{p.gold if hi else p.line}"/>'
                 + T(s, x + 15, lane_y + 3, 12, 600, p.ink) + '</g>')
        x += w
        if i < 3:
            paths.append((f"M{x+4} {lane_y-2}H{x+40}", p.gold, i * .3))
            b.append(f'<path d="M{x+34} {lane_y-7}l6 5-6 5" stroke="{p.gold}" stroke-width="1.5" '
                     f'stroke-linecap="round" stroke-linejoin="round"/>')
            x += 44
    paths.append((f"M{x+6} {lane_y-2}H{kx-20}C{kx} {lane_y-2} {kx} {lane_y-30} {kx} 520", p.gold, .4))

    # wires + packets
    wires = []
    for d, col, delay in paths:
        wires.append(f'<path d="{d}" stroke="{p.line}" stroke-width="1.6"/>'
                     f'<path class="a flow" d="{d}" stroke="{col}" stroke-opacity=".55" stroke-width="1.6" '
                     f'stroke-dasharray="2 10" stroke-linecap="round"/>'
                     f'<circle r="4" fill="{col}"><animateMotion dur="2.4s" begin="{delay:.2f}s" '
                     f'repeatCount="indefinite" path="{d}"/></circle>')
    b.insert(1, "".join(wires))
    css.append("@keyframes pop{from{transform:translateY(12px) scale(.96);opacity:0}to{transform:none;opacity:1}}"
               ".pop{transform-origin:50% 50%;animation:pop .7s cubic-bezier(.2,.8,.2,1) both}"
               "@keyframes flow{to{stroke-dashoffset:-24}}.flow{animation:flow 1s linear infinite}")
    return svg_doc(Wd, Hd, "Five ways in, one brain",
                   "WhatsApp call, phone call and web call go to the Gemini Live voice agent; web chat and WhatsApp "
                   "chat go to the Gemini Flash chat agent. Both call the same shared tools, which read from one "
                   "officer-approved knowledge base.", "".join(css), "".join(b))


# ═════════════════════════════ 3. THE GAP ═════════════════════════════
_odo_id = [0]


def odometer(text, x, base, size, color, delay, wght=800):
    """Rolling-digit counter. Non-digits are static. Returns (markup, width)."""
    out, lh = [], size * 1.18
    digit_d = {str(k): text_path(str(k), size, wght, features={"tnum": True}) for k in range(10)}
    dw = digit_d["0"][1]
    cx = x
    for j, ch in enumerate(text):
        if ch.isdigit():
            _odo_id[0] += 1
            cid = f"od{_odo_id[0]}"
            n = 10 + int(ch)
            out.append(f'<clipPath id="{cid}"><rect x="{cx-2:.1f}" y="{base - lh*.82:.1f}" width="{dw+4:.1f}" '
                       f'height="{lh:.1f}"/></clipPath><g clip-path="url(#{cid})">'
                       f'<g class="a {cid}" transform="translate(0 {-n*lh:.1f})">')
            for k in range(20):
                out.append(f'<path transform="translate({cx:.1f} {base + k*lh:.1f})" d="{digit_d[str(k % 10)][0]}" '
                           f'fill="{color}"/>')
            out.append('</g></g>')
            out.append(f'<style>@keyframes {cid}{{from{{transform:translateY(0)}}to{{transform:translateY({-n*lh:.1f}px)}}}}'
                       f'.{cid}{{animation:{cid} {1.6 + j*.25:.2f}s cubic-bezier(.15,.7,.2,1) {delay}s both}}</style>')
            cx += dw
        else:
            d, w = text_path(ch, size, wght)
            out.append(f'<path transform="translate({cx:.1f} {base})" d="{d}" fill="{color}"/>')
            cx += w
    return "".join(out), cx - x


def gap(p: P):
    Wd, Hd = 1280, 560
    css, b = [], [card(Wd, Hd, p)]
    c, _ = chip(60, 46, "WHO IS AFFECTED · SRI LANKA", p)
    b.append(c)
    b.append(T("The people who most need help are the least able to use apps.", 60, 112, 26, 700, p.ink))

    rows = [("Digital literacy", "whole population", 70.8, p.ink, "70.8%"),
            ("Digital literacy", "ages 60–69", 29.0, p.gold, "29.0%")]
    X0, BW = 330, 640
    for i, (l1, l2, v, col, txt) in enumerate(rows):
        y = 176 + i * 74
        b.append(T(l1, 60, y + 4, 15, 700, p.ink) + T(l2, 60, y + 24, 13, 500, p.muted))
        b.append(f'<rect x="{X0}" y="{y-10}" width="{BW}" height="30" rx="8" fill="{p.surface}" stroke="{p.line}"/>'
                 f'<rect class="a grow" style="animation-delay:{.4 + i*.3}s" x="{X0}" y="{y-10}" '
                 f'width="{BW*v/100:.1f}" height="30" rx="8" fill="{col}"/>')
        o, _ = odometer(txt, X0 + BW + 24, y + 16, 34, col, .4 + i * .3)
        b.append(o)
    # the gap
    gx0, gx1, gy = X0 + BW * .29, X0 + BW * .708, 176 + 74
    b.append(f'<g class="a gapin"><rect x="{gx0+3:.1f}" y="{gy-10}" width="{gx1-gx0-3:.1f}" height="30" rx="8" '
             f'stroke="{p.maroon}" stroke-width="1.8" stroke-dasharray="6 5"/>'
             + T("41.8-point gap", (gx0 + gx1) / 2, gy + 10, 13, 800, p.maroon if p.name == "light" else "#FF8A80",
                 anchor="middle") + '</g>')
    css.append("@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
               ".grow{transform-origin:0 50%;animation:grow 1.6s cubic-bezier(.15,.7,.2,1) both}"
               "@keyframes gapin{0%{opacity:0;transform:scaleX(.2)}100%{opacity:1;transform:scaleX(1)}}"
               ".gapin{transform-origin:0 50%;animation:gapin .8s ease-out 2.2s both}")

    tiles = [("40.3%", "offline", "about 9.4 million people"),
             ("~80%", "live in rural areas", "far from district offices"),
             ("12.6%", "aged 65 and over", "up from 7.9% in 2012"),
             ("~80%", "of devices used online", "are smartphones")]
    tw = (1160 - 3 * 20) / 4
    for i, (v, l1, l2) in enumerate(tiles):
        x = 60 + i * (tw + 20)
        b.append(f'<g class="a pop" style="animation-delay:{1 + i*.15:.2f}s"><rect x="{x:.1f}" y="330" '
                 f'width="{tw:.1f}" height="118" rx="16" fill="{p.surface}" stroke="{p.line}"/></g>')
        o, _ = odometer(v, x + 20, 384, 36, p.gold if i == 0 else p.ink, 1.1 + i * .15)
        b.append(o + T(l1, x + 20, 412, 13.5, 700, p.ink) + T(l2, x + 20, 432, 11.5, 500, p.muted))
    css.append("@keyframes pop{from{transform:translateY(12px);opacity:0}to{transform:none;opacity:1}}"
               ".pop{animation:pop .7s cubic-bezier(.2,.8,.2,1) both}")

    # punchline
    y = 506
    b.append(f'<g transform="translate(60 {y-21})"><g class="a ringing"><circle cx="15" cy="15" r="17" fill="{p.gold}" '
             f'fill-opacity=".18"/>' + icon(ICON_PHONE, 4, 4, 22, p.gold) + '</g></g>')
    css.append("@keyframes ringing{0%,60%,100%{transform:rotate(0)}64%{transform:rotate(-14deg)}68%{transform:rotate(12deg)}"
               "72%{transform:rotate(-10deg)}76%{transform:rotate(8deg)}80%{transform:rotate(0)}}"
               ".ringing{transform-origin:50% 50%;animation:ringing 2.4s ease-in-out infinite}")
    t1 = "…but almost everyone can "
    t2 = "make a call or send a WhatsApp."
    b.append(f'<g class="a fadeup">' + T(t1, 106, y, 21, 600, p.muted)
             + T(t2, 106 + W(t1, 21, 600), y, 21, 800, p.gold) + '</g>')
    css.append("@keyframes fadeup{from{transform:translateY(10px);opacity:0}to{transform:none;opacity:1}}"
               ".fadeup{animation:fadeup .9s ease-out 2.6s both}")
    return svg_doc(Wd, Hd, "The digital gap",
                   "Digital literacy is 70.8% for the whole population but 29.0% for ages 60 to 69. 40.3% are "
                   "offline, about 80% live in rural areas, 12.6% are aged 65+, and about 80% of devices used to go "
                   "online are smartphones. But almost everyone can make a call or send a WhatsApp.",
                   "".join(css), "".join(b))


# ═════════════════════════════ 4. JOURNEY ═════════════════════════════
def journey(p: P):
    Wd, Hd = 1280, 520
    css, b = [], [card(Wd, Hd, p)]
    c, _ = chip(60, 46, "ONE TRIP IS ENOUGH", p)
    b.append(c)
    b.append(T("From trip after trip… to one trip.", 60, 112, 26, 700, p.ink))
    bad = p.maroon if p.name == "light" else "#FF8A80"
    HX, OX = 250, 1080
    DUR = 12

    def lane(y, label, col):
        return (T(label, 60, y + 4, 10.5, 800, col, tracking=2.4)
                + f'<path d="M{HX+30} {y}H{OX-40}" stroke="{p.line}" stroke-width="2" stroke-dasharray="2 8" '
                  f'stroke-linecap="round"/>'
                + f'<circle cx="{HX}" cy="{y}" r="24" fill="{p.surface}" stroke="{p.line}"/>'
                + icon(ICON_HOME, HX - 11, y - 12, 22, p.ink)
                + emblem_static(p, OX - 26, y - 24, 0.085))

    def show(t0, t1, fade=.25):
        k = [0, max(t0 - fade, 0) / DUR, t0 / DUR, t1 / DUR, min(t1 + fade, DUR) / DUR, 1]
        return (f'<animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="{";".join(f"{v:.4f}" for v in k)}" '
                f'dur="{DUR}s" repeatCount="indefinite"/>')

    # ── today ──
    ya = 200
    b.append(lane(ya, "TODAY", bad))
    leg_o = f"Q{(HX+OX)/2} {ya-70} {OX-36} {ya}"
    leg_b = f"Q{(HX+OX)/2} {ya+70} {HX+26} {ya}"
    road = f"M{HX+26} {ya}{leg_o}{leg_b}{leg_o}{leg_b}{leg_o}"
    b.append(f'<path d="{road}" stroke="{bad}" stroke-opacity=".18" stroke-width="1.4"/>')
    b.append(f'<circle r="7" fill="{bad}"><animateMotion dur="{DUR}s" repeatCount="indefinite" '
             f'keyPoints="0;1;1" keyTimes="0;.8333;1" calcMode="linear" path="{road}"/></circle>')
    notes = [(2, 4, "Trip 1 · a document is missing", False),
             (6, 8, "Trip 2 · the form was filled wrong", False),
             (10, 11.75, "Trip 3 · finally done", True)]
    for t0, t1, msg, ok in notes:
        w = W(msg, 12.5, 700) + 46
        x = OX - 60 - w
        col = p.gold if ok else bad
        b.append(f'<g opacity="0">{show(t0, t1)}<rect x="{x:.0f}" y="{ya-62}" width="{w:.0f}" height="32" rx="16" '
                 f'fill="{col}" fill-opacity=".14" stroke="{col}" stroke-opacity=".6"/>'
                 + icon(ICON_CHECK if ok else ICON_X, x + 10, ya - 56, 20, col, stroke=True)
                 + T(msg, x + 34, ya - 41, 12.5, 700, p.ink) + '</g>')

    # ── with Sahaya ──
    yb = 400
    b.append(lane(yb, "WITH SAHAYA", p.gold))
    steps = [(0.6, "Called Sahaya · got the checklist"), (2.0, "Documents checked"), (3.4, "Real form pre-filled")]
    x = HX + 50
    for t0, s in steps:
        w = W(s, 12, 700) + 44
        b.append(f'<g opacity="0">{show(t0, 11.75)}<rect x="{x:.0f}" y="{yb-60}" width="{w:.0f}" height="30" rx="15" '
                 f'fill="{p.gold}" fill-opacity=".14" stroke="{p.gold}" stroke-opacity=".5"/>'
                 + icon(ICON_CHECK, x + 10, yb - 55, 20, p.gold, stroke=True)
                 + T(s, x + 34, yb - 40, 12, 700, p.ink) + '</g>')
        x += w + 12
    one = f"M{HX+26} {yb}Q{(HX+OX)/2} {yb+46} {OX-36} {yb}"
    b.append(f'<circle r="7" fill="{p.gold}"><animateMotion dur="{DUR}s" '
             f'repeatCount="indefinite" keyPoints="0;0;1;1" keyTimes="0;.375;.5833;1" calcMode="linear" '
             f'path="{one}"/></circle>')
    msg = "One trip · done"
    w = W(msg, 12.5, 800) + 46
    b.append(f'<g opacity="0">{show(7.2, 11.75)}<rect x="{OX-60-w:.0f}" y="{yb+22}" width="{w:.0f}" height="32" '
             f'rx="16" fill="{p.gold}" fill-opacity=".22" stroke="{p.gold}"/>'
             + icon(ICON_CHECK, OX - 50 - w, yb + 28, 20, p.gold, stroke=True)
             + T(msg, OX - 26 - w, yb + 43, 12.5, 800, p.ink) + '</g>')
    b.append(T("Illustration of the problem Sahaya targets: missing documents and wrongly filled forms "
               "cause repeat trips.", 60, 494, 10.5, 500, p.muted))
    return svg_doc(Wd, Hd, "From trip after trip to one trip",
                   "Today a citizen travels to the office, is turned away for a missing document, returns with a "
                   "wrongly filled form, and only finishes on the third trip. With Sahaya they call first, get a "
                   "checklist, have documents checked and the real form pre-filled, and finish in one trip.",
                   "".join(css), "".join(b))


# ═════════════════════════════ 5. LANGUAGES ═════════════════════════════
def languages(p: P):
    Wd, Hd = 1280, 580
    css, b = [], [card(Wd, Hd, p)]
    c, _ = chip(60, 46, "CODE-MIXED, THE WAY SRI LANKANS TYPE", p)
    b.append(c)
    b.append(T("Five ways to ask the same question. One grounded answer.", 60, 112, 26, 700, p.ink))
    qs = [("SINHALA", "මගේ NIC එක නැති වුණා. මොකද කරන්න ඕනේ?"),
          ("TAMIL", "என் NIC தொலைந்துவிட்டது. என்ன செய்ய வேண்டும்?"),
          ("ENGLISH", "I lost my NIC. What should I do?"),
          ("SINGLISH", "mage NIC eka nathi una, mokada karanna one?"),
          ("TANGLISH", "en NIC kaanom, enna pannanum?")]
    AX, AY = 880, 352
    wires = []
    for i, (tag, q) in enumerate(qs):
        y = 172 + i * 78
        tw = W(tag, 10, 800, 2) + 26
        qw = W(q, 17, 600)
        bx = 60 + 124
        col = p.chat if tag in ("SINGLISH", "TANGLISH") else p.gold
        b.append(f'<g class="a bub" style="animation-delay:{.3 + i*.45:.2f}s">'
                 f'<rect x="60" y="{y-13}" width="{tw:.0f}" height="26" rx="13" fill="{col}" fill-opacity=".15" '
                 f'stroke="{col}" stroke-opacity=".5"/>' + T(tag, 73, y + 4, 10, 800, col, tracking=2)
                 + f'<path d="M{bx} {y-24}h{qw+36:.0f}a14 14 0 0 1 14 14v20a14 14 0 0 1-14 14H{bx+14}l-14 8V{y-10}'
                   f'a14 14 0 0 1 14-14z" transform="translate(0 0)" fill="{p.surface}" stroke="{p.line}"/>'
                 + T(q, bx + 22, y + 6, 17, 600, p.ink) + '</g>')
        sx = bx + qw + 50
        d = f"M{sx:.0f} {y}C{sx+120:.0f} {y} {AX-120} {AY} {AX} {AY}"
        wires.append(f'<path d="{d}" stroke="{p.line}" stroke-width="1.4"/>'
                     f'<circle r="3.6" fill="{col}" opacity="0"><animateMotion dur="2.6s" begin="{1.2 + i*.5:.1f}s" '
                     f'repeatCount="indefinite" path="{d}"/><set attributeName="opacity" to="1" begin="{1.2 + i*.5:.1f}s"/>'
                     f'</circle>')
    b.insert(1, "".join(wires))
    css.append("@keyframes bub{0%{transform:scale(.6) translateY(14px);opacity:0}70%{transform:scale(1.03)}"
               "100%{transform:none;opacity:1}}.bub{transform-origin:0% 100%;animation:bub .7s ease-out both}")

    # answer card
    x, y, w, h = AX, 182, 340, 340
    b.append(f'<g class="a ans"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="22" fill="{p.surface}" '
             f'stroke="{p.gold}" stroke-opacity=".6"/>'
             + emblem_static(p, x + 22, y + 22, 0.06)
             + T("Sahaya", x + 70, y + 46, 20, 800, p.ink)
             + T("replies in your language & style", x + 22, y + 92, 12.5, 600, p.muted))
    for k in range(3):
        b.append(f'<circle class="a dot" style="animation-delay:{k*.18:.2f}s" cx="{x + w - 70 + k*16}" cy="{y + 40}" '
                 f'r="4.2" fill="{p.gold}"/>')
    lines = [(1, "Grounded only in official documents"), (1, "Sources cited with every answer"),
             (1, "Same tools as the voice agent"), (0, "Not found? Call 1919")]
    for k, (ok, t) in enumerate(lines):
        yy = y + 136 + k * 46
        col = p.gold if ok else p.muted
        b.append(f'<g class="a ln" style="animation-delay:{3.4 + k*.3:.1f}s"><rect x="{x+20}" y="{yy-20}" '
                 f'width="{w-40}" height="34" rx="10" fill="{col}" fill-opacity=".1"/>'
                 + icon(ICON_CHECK if ok else ICON_PHONE, x + 30, yy - 13, 20, col, stroke=bool(ok))
                 + T(t, x + 60, yy + 2, 13, 600, p.ink) + '</g>')
    b.append('</g>')
    css.append("@keyframes ans{from{transform:translateX(30px);opacity:0}to{transform:none;opacity:1}}"
               ".ans{animation:ans .9s ease-out 2.6s both}"
               "@keyframes dot{0%,60%,100%{transform:translateY(0);opacity:.35}30%{transform:translateY(-6px);opacity:1}}"
               ".dot{animation:dot 1.2s ease-in-out infinite}"
               "@keyframes ln{from{transform:translateY(8px);opacity:0}to{transform:none;opacity:1}}"
               ".ln{animation:ln .6s ease-out both}")
    b.append(T("Example questions (“I lost my NIC, what should I do?”) for illustration.", 60, 556, 10.5, 500, p.muted))
    return svg_doc(Wd, Hd, "Five ways to ask",
                   "The same question asked in Sinhala, Tamil, English, Singlish and Tanglish all reaches Sahaya, "
                   "which replies in the same language and style, grounded in official documents with sources, or "
                   "refers the citizen to 1919.", "".join(css), "".join(b))


# ═════════════════════════════ 0. OVERVIEW ═════════════════════════════
def overview(p: P):
    Wd, Hd = 1280, 430
    css, b = [], [card(Wd, Hd, p)]
    c, _ = chip(60, 46, "AT A GLANCE", p)
    b.append(c)
    # the pitch, revealed word by word ("call" in gold)
    lines = [[("A voice-first, trilingual Gemini agent that elderly and", p.ink)],
             [("non-tech-savvy citizens can simply", p.ink), ("call", p.gold), ("to get", p.ink)],
             [("government services right on the first trip.", p.ink)]]
    b.append(f'<path class="a bar" d="M60 96V214" stroke="{p.gold}" stroke-width="4" stroke-linecap="round"/>')
    k, sp = 0, W(" ", 30, 700)
    for li, parts in enumerate(lines):
        x, y = 84, 124 + li * 42
        for text, col in parts:
            for word in text.split(" "):
                d, w = text_path(word, 30, 800 if col == p.gold else 700)
                b.append(f'<g transform="translate({x:.1f} {y})"><path class="a wd" style="animation-delay:{.3 + k*.07:.2f}s" '
                         f'd="{d}" fill="{col}"/></g>')
                if col == p.gold:
                    b.append(f'<path class="a ul" d="M{x:.1f} {y+8}H{x+w:.1f}" stroke="{p.gold}" stroke-width="3" '
                             f'stroke-linecap="round" pathLength="1" stroke-dasharray="1"/>')
                x += w + sp
                k += 1
    css.append("@keyframes wd{from{transform:translateY(14px);opacity:0}to{transform:none;opacity:1}}"
               ".wd{animation:wd .6s cubic-bezier(.2,.8,.2,1) both}"
               "@keyframes ul{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}"
               ".ul{animation:ul .6s ease-out 1.6s both}"
               "@keyframes bar{from{transform:scaleY(0)}to{transform:scaleY(1)}}"
               ".bar{transform-origin:50% 0;animation:bar .9s ease-out .1s both}")
    # ringing emblem on the right
    cx, cy = 1110, 150
    for i in range(3):
        b.append(f'<circle class="a ring" style="animation-delay:{i*1.1:.1f}s" cx="{cx}" cy="{cy}" r="40" '
                 f'stroke="{p.gold}" stroke-width="1.5" opacity="0"/>')
    b.append(f'<circle cx="{cx}" cy="{cy}" r="58" fill="{p.surface}" stroke="{p.line}"/>'
             + emblem_static(p, cx - 34, cy - 31, 0.11))
    css.append("@keyframes ring{0%{transform:scale(1);opacity:0}15%{opacity:.5}100%{transform:scale(2.6);opacity:0}}"
               ".ring{transform-origin:50% 50%;animation:ring 3.3s ease-out infinite}")
    # fact tiles
    tiles = [("TRACK", "Track 1", "Government Digitalisation", False),
             ("TEAM", "Daya · Habi · Paul · Sasi", "four builders, one contract", False),
             ("ORIGIN", "DevFest 2026", "Build something real with Google AI", False),
             ("REPOSITORY", "Dayaleeswaran/Sahaya", "on GitHub", True)]
    tw = (1160 - 3 * 20) / 4
    for i, (lab, v1, v2, mono) in enumerate(tiles):
        x = 60 + i * (tw + 20)
        b.append(f'<g class="a pop" style="animation-delay:{1.2 + i*.15:.2f}s"><rect x="{x:.1f}" y="262" '
                 f'width="{tw:.1f}" height="118" rx="16" fill="{p.surface}" stroke="{p.line}"/>'
                 f'<rect x="{x+1:.1f}" y="284" width="4" height="74" rx="2" fill="{p.gold}"/>'
                 + T(lab, x + 24, 296, 10, 800, p.gold, tracking=2.4)
                 + T(v1, x + 24, 332, 16 if not mono else 15, 700, p.ink, mono=mono)
                 + T(v2, x + 24, 356, 12, 500, p.muted) + '</g>')
    css.append("@keyframes pop{from{transform:translateY(12px);opacity:0}to{transform:none;opacity:1}}"
               ".pop{animation:pop .7s cubic-bezier(.2,.8,.2,1) both}")
    return svg_doc(Wd, Hd, "Sahaya at a glance",
                   "A voice-first, trilingual Gemini agent that elderly and non-tech-savvy citizens can simply call "
                   "to get government services right on the first trip. Track 1: Government Digitalisation. Team: "
                   "Daya, Habi, Paul, Sasi. First built for DevFest 2026. Repository: github.com/Dayaleeswaran/Sahaya.",
                   "".join(css), "".join(b))


# ═════════════════════════════ 7. DIVIDER ═════════════════════════════
def divider(p: P):
    Wd, Hd = 1280, 56
    css, b = [], []
    n = 96
    for i in range(n):
        x = 640 + (i - n / 2 + .5) * 11
        t = abs(i - n / 2 + .5) / (n / 2)
        env = (1 - t) ** 1.4
        h = 6 + 34 * env * (0.55 + 0.45 * abs(math.sin(i * 1.7)))
        col = p.gold if i % 7 else p.maroon
        b.append(f'<rect class="a v" style="animation-delay:{-(i*0.083) % 1.6:.2f}s" x="{x-2.5:.1f}" '
                 f'y="{28-h/2:.1f}" width="5" height="{h:.1f}" rx="2.5" fill="{col}" opacity="{.25 + .75*env:.2f}"/>')
    css.append("@keyframes v{0%,100%{transform:scaleY(.35)}50%{transform:scaleY(1)}}"
               ".v{transform-origin:50% 50%;animation:v 1.6s ease-in-out infinite}")
    return svg_doc(Wd, Hd, "voice divider", "A gently pulsing voice waveform.", "".join(css), "".join(b))


# ═════════════════════════════ 8. FOOTER ═════════════════════════════
def footer(p: P):
    Wd, Hd = 1280, 300
    css, b = [], [card(Wd, Hd, p)]
    b.append(emblem_static(p, 610, 34, 0.1))
    l1 = "Access to public services should depend on"
    l2a, l2b = "nothing more than ", "the ability to ask."
    k = 0
    for line, y, parts in ((l1, 150, [(l1, p.ink)]), (l2a + l2b, 192, [(l2a, p.ink), (l2b, p.gold)])):
        full_w = W(line, 28, 600)
        x0 = 640 - full_w / 2
        b.append(f'<g transform="translate({x0:.1f} {y})">')
        offset = 0.0
        for text, col in parts:
            gs, w = glyphs(text, 28, 700 if col == p.gold else 600)
            for g in gs:
                if g["d"]:
                    b.append(f'<path class="a ch" style="animation-delay:{.4 + k*.03:.2f}s" '
                             f'transform="translate({offset:.1f} 0)" d="{g["d"]}" fill="{col}"/>')
                k += 1
            offset += w
        b.append('</g>')
        if len(parts) == 2:
            ux0 = x0 + W(l2a, 28, 600)
            b.append(f'<path class="a ul" d="M{ux0:.1f} {y+14}Q{ux0 + offset/4:.1f} {y+22} {x0+offset:.1f} {y+12}" '
                     f'stroke="{p.gold}" stroke-width="3" stroke-linecap="round" pathLength="1" '
                     f'stroke-dasharray="1" />')
    css.append("@keyframes ch{0%,4%{opacity:0;filter:blur(4px)}10%,92%{opacity:1;filter:blur(0)}98%,100%{opacity:0}}"
               ".ch{animation:ch 12s ease-out infinite both}"
               "@keyframes ul{0%,22%{stroke-dashoffset:1}30%,92%{stroke-dashoffset:0}98%,100%{stroke-dashoffset:1}}"
               ".ul{animation:ul 12s ease-in-out infinite both}")
    b.append(T("SAHAYA  ·  TRACK 1: GOVERNMENT DIGITALISATION  ·  BUILT WITH GOOGLE GEMINI", 640, 262, 10, 700,
               p.muted, anchor="middle", tracking=2.6))
    return svg_doc(Wd, Hd, "Access to public services should depend on nothing more than the ability to ask.",
                   "Closing line of the Sahaya README.", "".join(css), "".join(b))


# ═════════════════════════════ main ═════════════════════════════
if __name__ == "__main__":
    builders = {"hero": hero, "channels": channels, "gap": gap, "journey": journey,
                "languages": languages, "divider": divider, "footer": footer}
    for name, fn in builders.items():
        for pal in (DARK, LIGHT):
            path = os.path.join(OUT, f"{name}-{pal.name}.svg")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(fn(pal))
            print(f"{os.path.relpath(path, OUT):24s} {os.path.getsize(path)/1024:7.1f} KB")
