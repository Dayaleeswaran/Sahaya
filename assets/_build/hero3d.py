"""3D hero banner.

GitHub renders README SVGs through <img>, where real CSS 3D does not work, so the
3D is computed here: every solid is a stack of planar slices, and for each slice
the full 3D pipeline (object rotation -> camera yaw/pitch -> projection) is
collapsed into one 2D affine matrix per keyframe.  Browsers then just interpolate
matrices, which gives convincing extruded, rotating solids with tiny files.
"""
from __future__ import annotations

import math

from glyphs import glyphs

PHI = math.radians(12)            # camera pitch (looking slightly down)
CP, SP = math.cos(PHI), math.sin(PHI)


def _hex(c):
    c = c.lstrip("#")
    return [int(c[i:i + 2], 16) for i in (0, 2, 4)]


def mix(a, b, t):
    A, B = _hex(a), _hex(b)
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(A, B))


def affine(fn):
    o, ex, ey = fn(0, 0), fn(1, 0), fn(0, 1)
    return (ex[0] - o[0], ex[1] - o[1], ey[0] - o[0], ey[1] - o[1], o[0], o[1])


def M(m):
    return "matrix({:.4f},{:.4f},{:.4f},{:.4f},{:.2f},{:.2f})".format(*m)


def ease_out_back(u, c1=1.70158):
    c3 = c1 + 1
    return 1 + c3 * (u - 1) ** 3 + c1 * (u - 1) ** 2


def build(p, card, chip, T, W, shapes):
    """shapes: dict of emblem path data (ROOF, ENTAB, COL_L, COL_R, MIDDLE, DOOR_L, DOOR_R, BOOK_L, BOOK_R)."""
    Wd, Hd = 1280, 480
    dark = p.name == "dark"
    css, b = [], [card(Wd, Hd, p)]

    def side(c, f):
        """Colour of an extruded side slice; f = 0 (near front) … 1 (back)."""
        if dark:
            return mix(c, "#000000", .30 + .28 * f)
        if c == p.ink:
            return mix(c, "#8C9CCB", .46 - .22 * f)
        return mix(c, "#000000", .22 + .22 * f)

    # ── defs ──
    s = shapes
    b.append(
        '<defs>'
        f'<path id="eRoof" d="{s["ROOF"]}"/><path id="eEnt" d="{s["ENTAB"]}"/>'
        f'<path id="ePil" fill-rule="evenodd" d="{s["COL_L"]}{s["COL_R"]}{s["MIDDLE"]}"/>'
        f'<path id="eDoor" d="{s["DOOR_L"]}{s["DOOR_R"]}"/><path id="eBook" d="{s["BOOK_L"]}{s["BOOK_R"]}"/>'
        '<path id="eGlow" d="M318 488H426V600H318Z"/>'
        '<filter id="soft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="9"/></filter>'
        '<filter id="soft4" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="4"/></filter>'
        f'<radialGradient id="halo"><stop offset="0" stop-color="{p.gold}" stop-opacity="{.26 if dark else .2}"/>'
        f'<stop offset="1" stop-color="{p.gold}" stop-opacity="0"/></radialGradient>'
        f'<linearGradient id="doorglow" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFF1C7"/>'
        f'<stop offset="1" stop-color="{p.gold}"/></linearGradient>'
        '<linearGradient id="sheen" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="220" y2="0">'
        '<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".38"/>'
        '<stop offset="1" stop-color="#fff" stop-opacity="0"/>'
        '<animateTransform attributeName="gradientTransform" type="translate" values="-300 0;820 0;820 0" '
        'keyTimes="0;.35;1" dur="6s" begin="2.2s" repeatCount="indefinite"/></linearGradient>'
        '<radialGradient id="ffade" cx="235" cy="380" r="250" gradientUnits="userSpaceOnUse">'
        '<stop offset="0" stop-color="#fff" stop-opacity=".95"/><stop offset=".55" stop-color="#fff" stop-opacity=".4"/>'
        '<stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
        '<mask id="fmask"><rect width="1280" height="480" fill="url(#ffade)"/></mask>'
        '</defs>')

    # ── stage: halo, perspective floor that glides toward the viewer, shadow ──
    ECX, ECY, ES = 235, 214, 0.46
    b.append('<g clip-path="url(#cardclip)">')
    b.append(f'<circle cx="{ECX}" cy="{ECY}" r="230" fill="url(#halo)"/>')
    VX, HY, F = ECX, 292, 380
    fl = [f'<g mask="url(#fmask)" stroke="{p.gold}" stroke-opacity="{.45 if dark else .55}" stroke-width="1">']
    for k in range(-10, 11):
        fl.append(f'<path d="M{VX + k*5} {HY}L{VX + k*78} 520"/>')

    def half_w(y):
        return 10 * (5 + 73 * (y - HY) / (520 - HY))
    zs = [24 - i * (24 - 2.2) / 15 for i in range(16)]
    ys = [HY + F / z for z in zs]
    yv = ";".join(f"{y:.1f}" for y in ys)
    x1 = ";".join(f"{VX - half_w(y):.1f}" for y in ys)
    x2 = ";".join(f"{VX + half_w(y):.1f}" for y in ys)
    for j in range(8):
        beg = -j * 6 / 8
        fl.append(f'<line x1="0" y1="0" x2="0" y2="0">'
                  f'<animate attributeName="y1" values="{yv}" dur="6s" begin="{beg:.2f}s" repeatCount="indefinite"/>'
                  f'<animate attributeName="y2" values="{yv}" dur="6s" begin="{beg:.2f}s" repeatCount="indefinite"/>'
                  f'<animate attributeName="x1" values="{x1}" dur="6s" begin="{beg:.2f}s" repeatCount="indefinite"/>'
                  f'<animate attributeName="x2" values="{x2}" dur="6s" begin="{beg:.2f}s" repeatCount="indefinite"/>'
                  '</line>')
    fl.append('</g>')
    b.extend(fl)
    b.append(f'<ellipse class="a shd" cx="{ECX}" cy="368" rx="150" ry="17" fill="#000" '
             f'opacity="{.5 if dark else .2}" filter="url(#soft)"/>')
    css.append("@keyframes shd{0%,100%{transform:scaleX(1)}50%{transform:scaleX(.86)}}"
               ".shd{transform-origin:50% 50%;animation:shd 9s ease-in-out infinite}")
    pts = [(28, 60), (380, 52), (1240, 70), (1180, 140), (400, 440), (700, 60), (1010, 40),
           (1250, 300), (1130, 450), (640, 455), (30, 250), (860, 470)]
    for i, (x, y) in enumerate(pts):
        b.append(f'<circle class="a tw" style="animation-delay:{(i*0.73) % 5:.2f}s" cx="{x}" cy="{y}" '
                 f'r="{1.4 + (i % 3)*0.6:.1f}" fill="{p.gold}" opacity=".35"/>')
    css.append("@keyframes tw{0%,100%{opacity:.12}50%{opacity:.8}}.tw{animation:tw 5s ease-in-out infinite}")
    b.append('</g>')

    # ── orbit ring (back half behind the building, front half in front) ──
    RCX, RCY, RX, RY = ECX, 258, 200, 38
    back_arc = f"M{RCX-RX} {RCY}A{RX} {RY} 0 0 1 {RCX+RX} {RCY}"
    front_arc = f"M{RCX+RX} {RCY}A{RX} {RY} 0 0 1 {RCX-RX} {RCY}"
    loop = back_arc + f"A{RX} {RY} 0 0 1 {RCX-RX} {RCY}"
    dots = [(p.gold, 0), (p.chat, -2.4), ("#FF8A80" if dark else p.maroon, -4.8)]

    def orbit_dots():
        return "".join(
            f'<g><circle r="9" fill="{c}" opacity=".25" filter="url(#soft4)"/><circle r="4.6" fill="{c}"/>'
            f'<animateMotion dur="7.2s" begin="{bg}s" repeatCount="indefinite" path="{loop}"/></g>'
            for c, bg in dots)
    b.append(f'<path d="{back_arc}" stroke="{p.gold}" stroke-opacity=".35" stroke-width="1.4"/>' + orbit_dots())

    # ── the extruded emblem: slices assemble from depth, then it turns like a turntable ──
    D, N = 72, 26
    TH0, AMP, TSW, STOPS = math.radians(-20), math.radians(24), 9.0, 24

    def eproj(z, th):
        def f(x, y):
            X, Y = x - 372, y - 420
            Xr = X * math.cos(th) + z * math.sin(th)
            Zr = -X * math.sin(th) + z * math.cos(th)
            return ECX + ES * Xr, ECY + ES * (Y * CP + Zr * SP)
        return affine(f)

    dirx, diry = ES * math.sin(TH0), ES * math.cos(TH0) * SP
    parts = [("eBook", p.ink), ("ePil", p.ink), ("eRoof", p.gold), ("eEnt", p.gold2)]
    for k in range(N):
        f = k / (N - 1)
        z = -D * (1 - f)
        front = k == N - 1
        inner = []
        if k == 0:
            inner.append('<use href="#eGlow" fill="url(#doorglow)"/>')
        for pid, c in parts:
            inner.append(f'<use href="#{pid}" fill="{c if front else side(c, 1 - f)}"/>')
        if z > -12:
            inner.append(f'<use href="#eDoor" fill="{p.maroon if front else side(p.maroon, 1 - f)}"/>')
        if front:
            inner.append('<g fill="url(#sheen)"><use href="#eRoof"/><use href="#eEnt"/><use href="#ePil"/>'
                         '<use href="#eBook"/></g>')
        kf = "".join(f"{i/STOPS*100:.2f}%{{transform:{M(eproj(z, TH0 + AMP*math.sin(2*math.pi*i/STOPS)))}}}"
                     for i in range(STOPS + 1))
        extra = z * 9 - 380
        ox, oy = dirx * extra, diry * extra
        css.append(f"@keyframes e{k}{{{kf}}}.e{k}{{animation:e{k} {TSW}s linear infinite}}"
                   f"@keyframes x{k}{{from{{transform:translate({ox:.1f}px,{oy:.1f}px);opacity:0}}"
                   f"to{{transform:translate(0px,0px);opacity:1}}}}"
                   f".x{k}{{animation:x{k} 1.1s cubic-bezier(.2,.8,.2,1) {(N-1-k)*.032:.3f}s both}}")
        b.append(f'<g class="x{k}"><g class="e{k}" transform="{M(eproj(z, TH0))}">{"".join(inner)}</g></g>')

    b.append(f'<clipPath id="frontclip"><rect x="0" y="{RCY}" width="640" height="240"/></clipPath>'
             f'<path d="{front_arc}" stroke="{p.gold}" stroke-opacity=".6" stroke-width="1.6"/>'
             f'<g clip-path="url(#frontclip)">{orbit_dots()}</g>')

    # ── chip ──
    c, _ = chip(446, 84, "TRACK 1 · GOVERNMENT DIGITALISATION", p, cls="a fadeup")
    b.append(c)
    css.append("@keyframes fadeup{from{transform:translateY(10px);opacity:0}to{transform:translateY(0);opacity:1}}"
               ".fadeup{animation:fadeup .8s ease-out 1.6s both}")

    # ── 3D letters: lying flat, they stand up one by one; then a 3D wave rocks through them ──
    SIZE, WX, WY = 136, 446, 238
    gs, word_w = glyphs("Sahaya", SIZE, 800)
    LD, LN = 26, 10
    THV = math.radians(-14)
    A0, STEP, STAND = 1.0, .13, 1.0
    T_END = A0 + (len(gs) - 1) * STEP + STAND + .25
    TW, RDUR = 7.0, 1.6

    def lproj(z, hx, psi, th):
        def f(x, y):
            X, Y, Z = x - hx, y, z
            Y1 = Y * math.cos(psi) - Z * math.sin(psi)
            Z1 = Y * math.sin(psi) + Z * math.cos(psi)
            t = THV + th
            X2 = X * math.cos(t) + Z1 * math.sin(t)
            Z2 = -X * math.sin(t) + Z1 * math.cos(t)
            return WX + hx + X2, WY + Y1 * CP + Z2 * SP
        return affine(f)

    b.append('<defs>' + "".join(f'<path id="g{i}" d="{g["d"]}"/>' for i, g in enumerate(gs)) + '</defs>')
    b.append(f'<ellipse cx="{WX + word_w/2:.0f}" cy="{WY + 10}" rx="{word_w/2:.0f}" ry="7" fill="#000" '
             f'opacity="{.45 if dark else .14}" filter="url(#soft4)"/>')
    intro, idle = [], []
    for i, g in enumerate(gs):
        hx = g["x"] + g["adv"] / 2
        base = p.gold if i == 0 else p.ink
        ts = A0 + i * STEP
        ti = .35 + i * .16
        for k in range(LN):
            f = k / (LN - 1)
            z = -LD * (1 - f)
            front = k == LN - 1
            col = base if front else side(base, 1 - f)
            extra = ' stroke="#fff" stroke-opacity=".22" stroke-width="1"' if (front and dark) else ""
            nm = f"l{i}_{k}"
            rest = M(lproj(z, hx, 0, 0))
            # intro (stand up)
            fr = [f"0%,{ts/T_END*100:.2f}%{{transform:{M(lproj(z, hx, math.pi/2, 0))};opacity:0}}"]
            for j in range(1, 13):
                u = j / 12
                psi = math.pi / 2 * (1 - ease_out_back(u))
                op = ";opacity:1" if j == 1 else ""
                fr.append(f"{(ts + u*STAND)/T_END*100:.2f}%{{transform:{M(lproj(z, hx, psi, 0))}{op}}}")
            fr.append(f"99.6%{{transform:{rest};opacity:1}}100%{{transform:{rest};opacity:0}}")
            css.append(f"@keyframes i{nm}{{{''.join(fr)}}}.i{nm}{{animation:i{nm} {T_END:.2f}s linear both}}")
            intro.append(f'<use class="i{nm}" href="#g{i}" fill="{col}" opacity="0"{extra}/>')
            # idle wave
            fw = [f"0%,{ti/TW*100:.2f}%{{transform:{rest}}}"]
            for j in range(1, 11):
                u = j / 10
                th = math.radians(46) * math.sin(2 * math.pi * u) * (1 - u) ** 1.3
                fw.append(f"{(ti + u*RDUR)/TW*100:.2f}%{{transform:{M(lproj(z, hx, 0, th))}}}")
            fw.append(f"100%{{transform:{rest}}}")
            css.append(f"@keyframes w{nm}{{{''.join(fw)}}}"
                       f".w{nm}{{animation:w{nm} {TW}s ease-in-out {T_END:.2f}s infinite}}")
            idle.append(f'<use class="w{nm}" href="#g{i}" fill="{col}" transform="{rest}"{extra}/>')
    b.append('<g>' + "".join(intro) + '</g>')
    b.append('<g class="appear">' + "".join(idle) + '</g>')
    css.append(f"@keyframes appear{{0%,99%{{opacity:0}}100%{{opacity:1}}}}"
               f".appear{{animation:appear {T_END:.2f}s linear both}}")

    # ── voice wave that settles into the tagline ──
    tg, tgw = glyphs("PUBLIC SERVICES, MADE SIMPLE", 19, 600, 5.6)
    wave = ["M406 292"]
    for k in range(0, 640, 4):
        x = 406 + k
        env = math.sin(math.pi * min(max((x - 446) / tgw, 0), 1)) ** 1.2
        wave.append(f"L{x} {292 - 13*env*math.sin(k/40*2*math.pi):.1f}")
    b.append(f'<clipPath id="waveclip"><rect x="446" y="268" width="560" height="48"/></clipPath>'
             f'<g clip-path="url(#waveclip)"><g class="a wv" opacity="0"><path class="a wvi" d="{" ".join(wave)}" '
             f'stroke="{p.gold}" stroke-width="2.2" stroke-linecap="round"/></g></g>')
    css.append("@keyframes wv{0%{opacity:0;transform:scaleY(.1)}30%,55%{opacity:.95;transform:scaleY(1)}"
               "85%,100%{opacity:0;transform:scaleY(0)}}"
               f".wv{{transform-origin:50% 50%;animation:wv 1.8s ease-in-out {T_END - .9:.2f}s both}}"
               "@keyframes wvi{from{transform:translateX(0)}to{transform:translateX(-40px)}}"
               ".wvi{animation:wvi .5s linear infinite}")
    b.append('<g transform="translate(448 302)">')
    for i, g in enumerate(tg):
        if g["d"]:
            b.append(f'<path class="a tg" style="animation-delay:{T_END + i*0.035:.3f}s" d="{g["d"]}" fill="{p.ink}"/>')
    b.append('</g>')
    css.append("@keyframes tg{0%{transform:translateY(0);opacity:0}20%{transform:translateY(-10px);opacity:1}"
               "38%{transform:translateY(11px)}56%{transform:translateY(-6px)}74%{transform:translateY(3px)}"
               "90%,100%{transform:translateY(0);opacity:1}}"
               ".tg{animation:tg 1.4s ease-in-out both}")

    # ── trilingual greeting ticker ──
    greet = [("ආයුබෝවන්", 0), ("வணக்கம்", 1), ("Hello", 2)]
    gw = max(W(t, 19, 600) for t, _ in greet)
    px, py, pw = 446, 332, gw + 64
    b.append(f'<g class="a fadeup2"><rect x="{px}" y="{py}" width="{pw:.0f}" height="40" rx="20" fill="{p.surface}" '
             f'stroke="{p.line}"/>'
             f'<circle cx="{px+20}" cy="{py+20}" r="4.5" fill="{p.gold}"/>'
             f'<circle class="a ping" cx="{px+20}" cy="{py+20}" r="4.5" stroke="{p.gold}" stroke-width="1.5"/>'
             f'<clipPath id="gclip"><rect x="{px+30}" y="{py+2}" width="{pw-34:.0f}" height="36"/></clipPath>'
             f'<g clip-path="url(#gclip)">')
    for t, k in greet:
        b.append(f'<g class="a gr" style="animation-delay:{k*3}s" opacity="{1 if k == 2 else 0}">'
                 + T(t, px + 36 + gw / 2, py + 27, 19, 600, p.ink, anchor="middle") + '</g>')
    b.append('</g>' + T("Just call and ask, in Sinhala, Tamil or English.", px + pw + 18, py + 26, 16.5, 500,
                        p.muted) + '</g>')
    css.append(
        "@keyframes gr{0%{transform:translateY(16px);opacity:0}5%,28%{transform:translateY(0);opacity:1}"
        "33%,100%{transform:translateY(-16px);opacity:0}}.gr{animation:gr 9s ease-in-out infinite both}"
        "@keyframes ping{from{transform:scale(1);opacity:.9}to{transform:scale(3.2);opacity:0}}"
        ".ping{transform-origin:50% 50%;animation:ping 1.6s ease-out infinite}"
        f".fadeup2{{animation:fadeup .8s ease-out {T_END:.2f}s both}}")

    # ── flow row ──
    b.append(f'<path class="a rule" d="M446 394H1226" stroke="{p.line}"/>')
    css.append("@keyframes rule{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
               f".rule{{transform-origin:0 50%;animation:rule 1s ease-out {T_END:.2f}s both}}")
    x, y = 446, 430
    row = ['<g class="a fadeup3">']
    for i, t in enumerate(["CALL", "CHAT", "SHOW A DOCUMENT"]):
        row.append(T(t, x, y, 11.5, 700, p.ink, tracking=2.4))
        x += W(t, 11.5, 700, 2.4)
        if i < 2:
            row.append(f'<circle cx="{x+14}" cy="{y-4}" r="2.2" fill="{p.gold}"/>')
            x += 28
    ax0, ax1 = x + 22, x + 150
    row.append(f'<path d="M{ax0} {y-4}H{ax1}" stroke="{p.line}" stroke-width="1.5"/>'
               f'<path class="a flow" d="M{ax0} {y-4}H{ax1}" stroke="{p.gold}" stroke-width="1.5" stroke-dasharray="6 8"/>'
               f'<path d="M{ax1-7} {y-9}l7 5-7 5" stroke="{p.gold}" stroke-width="1.6" stroke-linecap="round" '
               f'stroke-linejoin="round"/>'
               f'<circle r="3.5" fill="{p.gold}"><animateMotion dur="2.2s" repeatCount="indefinite" '
               f'path="M{ax0} {y-4}H{ax1}"/></circle>')
    x = ax1 + 18
    row.append(T("ONE OFFICE TRIP", x, y, 11.5, 800, p.gold, tracking=2.4))
    x += W("ONE OFFICE TRIP", 11.5, 800, 2.4) + 10
    row.append(f'<path class="a tick" d="M{x} {y-5}l4 4 8-9" stroke="{p.gold}" stroke-width="2.2" '
               f'stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="20"/></g>')
    b.extend(row)
    css.append(f".fadeup3{{animation:fadeup .8s ease-out {T_END + .2:.2f}s both}}"
               "@keyframes flow{to{stroke-dashoffset:-28}}.flow{animation:flow 1s linear infinite}"
               "@keyframes tick{0%,30%{stroke-dashoffset:20}45%,100%{stroke-dashoffset:0}}"
               f".tick{{animation:tick 4s ease-out {T_END:.2f}s infinite both}}")
    b.append(T("A TRILINGUAL GEMINI ASSISTANT FOR SRI LANKAN GOVERNMENT SERVICES", 1236, 462, 9, 600, p.muted,
               anchor="end", tracking=2.2))
    return "".join(css), "".join(b)
