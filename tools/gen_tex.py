#!/usr/bin/env python3
"""Make the Herald's paper, moss, torn-edge, vine and meadow art in assets/tex/.

Everything here is decoration, drawn from fixed random seeds, so a rerun gives
the same files. Run it only if you want to change the look:

    python3 tools/gen_tex.py        (needs: pip install numpy pillow)

paper.webp / paper-dark.webp   tileable aged paper (day / candlelight)
moss.webp                      a mossy corner with alpha, flipped for each corner
edge-l/r/t/b.svg               torn deckle edges, used as CSS mask tiles
vine.svg / vine-candle.svg     a vine with plum flowers that tiles down the page edge
meadow.svg / meadow-candle.svg the overgrown strip at the foot of the sheet
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent.parent / "assets" / "tex"
OUT.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------- paper
def fnoise(n, beta, seed, lo=0, hi=None):
    """Tileable noise whose spectrum falls off as 1/f^beta (bigger beta = softer blobs)."""
    r = np.random.default_rng(seed)
    f = np.fft.fft2(r.standard_normal((n, n)))
    fx = np.fft.fftfreq(n)[:, None]
    fy = np.fft.fftfreq(n)[None, :]
    k = np.sqrt(fx * fx + fy * fy)
    k[0, 0] = 1
    amp = k ** (-beta / 2)
    if lo:
        amp[k < lo / n] = 0
    if hi:
        amp *= np.exp(-(k * n / hi) ** 2)      # soft roll-off, no ringing
    amp[0, 0] = 0
    x = np.real(np.fft.ifft2(f * amp))
    return (x - x.mean()) / x.std()


def wrap_blur(a, radius):
    """Gaussian blur that wraps round the edges, so the tile still tiles."""
    n = a.shape[0]
    fx = np.fft.fftfreq(n)[:, None]
    fy = np.fft.fftfreq(n)[None, :]
    g = np.exp(-2 * (math.pi * radius) ** 2 * (fx * fx + fy * fy))
    return np.real(np.fft.ifft2(np.fft.fft2(a) * g))


N = 768


def paper(dark=False):
    yy, xx = np.mgrid[0:N, 0:N]
    blot = fnoise(N, 3.4, 1, hi=14)            # big, slow mottling: where the sheet has yellowed
    cloud = fnoise(N, 2.6, 2, lo=3, hi=40)     # softer, smaller clouds inside it
    tooth = fnoise(N, 1.2, 3, lo=24, hi=150)   # the paper's tooth: fine but soft, never salt-and-pepper

    # long rag fibres pressed into the sheet: few, faint, blurred
    fib = Image.new("L", (N * 3, N * 3), 0)
    d = ImageDraw.Draw(fib)
    r = np.random.default_rng(5)
    for _ in range(520):
        x, y = r.uniform(0, N, 2)
        a = r.normal(0, 0.5) + (math.pi / 2 if r.random() < 0.18 else 0)
        length = r.uniform(14, 60)
        bend = r.normal(0, 0.16)
        pts, px, py = [], x, y
        for s in range(7):
            pts.append((px, py))
            px += math.cos(a + bend * s) * length / 6
            py += math.sin(a + bend * s) * length / 6
        v = int(r.uniform(70, 200))
        for ox in (0, N, 2 * N):
            for oy in (0, N, 2 * N):
                d.line([(p[0] + ox, p[1] + oy) for p in pts], fill=v, width=1)
    fib = np.asarray(fib.filter(ImageFilter.GaussianBlur(0.9)).crop((N, N, 2 * N, 2 * N)), float) / 255
    fsign = np.where(fnoise(N, 2.2, 11, hi=30) > 0.2, 1.0, -1.0)   # some fibres darker, some paler

    # laid lines and chain lines from the paper mould, barely there
    laid = np.sin(yy * 2 * math.pi / (N / 128))
    chain = np.exp(-(((xx + 40) % (N / 6)) - N / 12) ** 2 / 3.0)

    # foxing: a few soft rust freckles, gathered in the yellowed patches
    fox = np.zeros((N, N))
    r2 = np.random.default_rng(9)
    made = 0
    while made < 46:
        x, y = r2.integers(0, N, 2)
        if blot[y, x] + 0.6 * cloud[y, x] < 0.5 and r2.random() > 0.08:
            continue
        rad = r2.choice([1.6, 2.2, 3, 4.2, 6, 9], p=[.26, .26, .22, .14, .08, .04])
        s = r2.uniform(.18, .5) * (0.7 if rad > 5 else 1)
        dx = np.minimum(abs(xx - x), N - abs(xx - x))
        dy = np.minimum(abs(yy - y), N - abs(yy - y))
        dist = np.sqrt(dx * dx + dy * dy)
        fox += s * np.clip(1.25 - dist / rad, 0, 1) ** 1.6     # soft-edged spot with a slightly denser heart
        made += 1
    fox = wrap_blur(np.clip(fox, 0, 1), 0.8)

    # tide marks: the darker rim a dried water stain leaves behind
    lvl = blot * 0.8 + cloud * 0.5
    tide = np.exp(-((lvl - 1.25) / 0.10) ** 2) * 0.6 + np.exp(-((lvl + 1.5) / 0.08) ** 2) * 0.35
    tide = wrap_blur(tide, 1.2)
    stain = np.clip(lvl - 1.25, 0, 1.2)

    if not dark:
        base = np.array([234, 221, 190], float)
        v = 1 + 0.017 * blot + 0.009 * cloud + 0.007 * tooth - 0.05 * fib * fsign - 0.004 * laid - 0.010 * chain
        img = base[None, None, :] * v[:, :, None]
        warm = np.clip(-blot * 0.45 - cloud * 0.2, 0, 2)          # shaded patches go warmer, not greyer
        img -= warm[:, :, None] * np.array([0.5, 3, 8])
        img -= stain[:, :, None] * np.array([5, 9, 17])
        img -= tide[:, :, None] * np.array([11, 16, 26])
        img -= fox[:, :, None] * np.array([52, 74, 96])
    else:
        base = np.array([39, 31, 31], float)
        v = 1 + 0.06 * blot + 0.03 * cloud + 0.02 * tooth + 0.12 * fib * fsign - 0.012 * laid - 0.03 * chain
        img = base[None, None, :] * v[:, :, None]
        img += np.clip(blot, 0, 2)[:, :, None] * np.array([3, 1.5, 0])
        img += tide[:, :, None] * np.array([7, 5, 3])
        img += fox[:, :, None] * np.array([20, 11, 5])
    return Image.fromarray(np.clip(img, 0, 255).astype("uint8"))


# ---------------------------------------------------------------- moss corner
def moss():
    W, H, M = 640, 520, 1024
    a = fnoise(M, 2.8, 31)[:H, :W]
    b = fnoise(M, 2.0, 32, lo=10, hi=90)[:H, :W]
    c = fnoise(M, 1.0, 33, lo=40, hi=170)[:H, :W]       # cushiony tufts instead of pinprick stipple
    tone = fnoise(M, 2.4, 34, lo=4, hi=60)[:H, :W]
    yy, xx = np.mgrid[0:H, 0:W]
    dl, dt = xx / W, yy / H
    corner = 1 - np.sqrt((dl / 0.42) ** 2 + (dt / 0.5) ** 2)
    top = (1 - dt / 0.20) * (1 - (dl / 0.97) ** 3)
    left = (1 - dl / 0.17) * (1 - (dt / 0.97) ** 3)
    edge = np.maximum(np.maximum(top, left), corner)
    win = np.clip((1 - dl) / 0.12, 0, 1) * np.clip((1 - dt) / 0.12, 0, 1)
    field = edge * 1.1 - 0.30 + 0.34 * a + 0.24 * b + 0.05 * c
    alpha = np.clip(field * 2.4, 0, 1) * win
    alpha *= np.clip(0.86 + 0.16 * c, 0, 1)
    g_deep, g_mid, g_dark, g_hi = (np.array(v, float) for v in ([58, 70, 30], [108, 120, 58], [38, 46, 23], [146, 148, 82]))
    t = np.clip(0.5 + 0.3 * tone + 0.2 * c, 0, 1)[:, :, None]
    col = g_dark * (1 - t) + g_mid * t
    hi = np.clip((c - 1.3) * 1.4, 0, 1)[:, :, None]
    col = col * (1 - 0.7 * hi) + g_hi * 0.7 * hi
    depth = np.clip(field, 0, 1)[:, :, None]
    col = col * (1 - 0.35 * depth) + g_deep * 0.35 * depth
    rgba = np.dstack([np.clip(col, 0, 255), alpha * 225]).astype("uint8")
    return Image.fromarray(rgba, "RGBA")


# ---------------------------------------------------------------- torn edges
def rng(seed):
    return np.random.default_rng(seed)


def edge_profile(r, length=600):
    pts, v, i = [], 4.0, 0.0
    while i < length:
        v += (r.random() - .5) * 3.4
        if r.random() < .07:
            v += (r.random() - .5) * 7
        v = max(.5, min(9, v))
        pts.append((i, v))
        i += 3 + r.random() * 9
    pts.append((length, pts[0][1]))
    return pts


def edges():
    r = rng(20261212)
    svg = "<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}'><path d='{d}'/></svg>"
    f = lambda n: f"{n:.1f}"
    e = edge_profile(r)
    (OUT / "edge-l.svg").write_text(svg.format(w=14, h=600, d="M14 0" + "".join(f"L{f(v)} {f(i)}" for i, v in e) + "L14 600Z"))
    e = edge_profile(r)
    (OUT / "edge-r.svg").write_text(svg.format(w=14, h=600, d="M0 0" + "".join(f"L{f(14 - v)} {f(i)}" for i, v in e) + "L0 600Z"))
    e = edge_profile(r)
    (OUT / "edge-t.svg").write_text(svg.format(w=600, h=14, d="M0 14" + "".join(f"L{f(i)} {f(v)}" for i, v in e) + "L600 14Z"))
    e = edge_profile(r)
    (OUT / "edge-b.svg").write_text(svg.format(w=600, h=14, d="M0 0" + "".join(f"L{f(i)} {f(14 - v)}" for i, v in e) + "L600 0Z"))


# ---------------------------------------------------------------- vines, flowers, meadow
PAL = {
    "day": dict(a="#1d0a1b", b="#4c1d45", c="#743868", stem="#414b22", pollen="#d9a23f", vein="#1d2410",
                greens=["#4d5a2a", "#5f6b33", "#3f4a22", "#6f7a3d", "#56602f"]),
    "candle": dict(a="#3a1636", b="#8a4480", c="#c88abf", stem="#6f7c48", pollen="#e0b45c", vein="#1d2410",
                   greens=["#66733c", "#78854a", "#56622f", "#869255", "#6c7841"]),
}


def defs(p):
    petal = ("<g id='p'><path d='M0 0C-7.5-3-9-11.5 0-14 9-11.5 7.5-3 0 0Z' fill='url(#pg)' stroke='{a}' stroke-width='.5'/>"
             "<path d='M0-2V-11' stroke='{c}' stroke-width='.5' opacity='.55' fill='none'/></g>")
    return ("<defs><radialGradient id='pg' cx='50%' cy='100%' r='100%'><stop offset='0' stop-color='{a}'/>"
            "<stop offset='.55' stop-color='{b}'/><stop offset='1' stop-color='{c}'/></radialGradient>" + petal +
            "<g id='f'><use href='#p'/><use href='#p' transform='rotate(72)'/><use href='#p' transform='rotate(144)'/>"
            "<use href='#p' transform='rotate(216)'/><use href='#p' transform='rotate(288)'/><circle r='2.6' fill='{a}'/>"
            "<g fill='{pollen}'><circle cy='-3.6' r='.85'/><circle cx='3.4' cy='-1.1' r='.85'/><circle cx='2.1' cy='2.9' r='.85'/>"
            "<circle cx='-2.1' cy='2.9' r='.85'/><circle cx='-3.4' cy='-1.1' r='.85'/></g></g>"
            "<g id='b'><path d='M0 0C-3.4-3-2.6-8.6 0-10 2.6-8.6 3.4-3 0 0Z' fill='url(#pg)' stroke='{a}' stroke-width='.4'/>"
            "<path d='M-2.4-1.6C-1.4-.2 1.4-.2 2.4-1.6 1.6 1-1.6 1-2.4-1.6Z' fill='{stem}'/></g>"
            + "".join("<g id='l%d'><path d='M0 0C5-8.2 15-8 22 0 15 7 5 7.2 0 0Z' fill='%s'/><path d='M1 0H20M7-.2l3-3.4M12-.2l3-3M7 .2l3 3M12 .2l3 2.6' "
                      "stroke='{vein}' stroke-opacity='.45' stroke-width='.6' fill='none' stroke-linecap='round'/></g>" % (i, g)
                      for i, g in enumerate(p["greens"])) + "</defs>").format(**p)


n1 = lambda n: f"{n:.1f}"


def smooth(p):
    d = f"M{n1(p[0][0])} {n1(p[0][1])}"
    for i in range(len(p) - 1):
        a = p[i - 1] if i else p[i]
        b, c = p[i], p[i + 1]
        e = p[i + 2] if i + 2 < len(p) else c
        d += (f"C{n1(b[0] + (c[0] - a[0]) / 6)} {n1(b[1] + (c[1] - a[1]) / 6)} "
              f"{n1(c[0] - (e[0] - b[0]) / 6)} {n1(c[1] - (e[1] - b[1]) / 6)} {n1(c[0])} {n1(c[1])}")
    return d


def use(kind, x, y, a, s):
    return f"<use href='#{kind}' transform='translate({n1(x)} {n1(y)}) rotate({n1(a)}) scale({s:.2f})'/>"


def vine(mode, H=1560, W=96):
    """One tile of vine. The stems meet themselves at top and bottom, so it repeats down the page.
    Growth comes in three loose clumps with quiet stretches between, to keep it subtle beside the text."""
    p, r = PAL[mode], rng(41)
    waves = 6                                              # whole sine waves per tile, so the ends join
    sx = lambda y, sign=1: 11 + sign * 6 * math.sin(2 * math.pi * waves * y / H + 1.3)
    clump = lambda y: max(0.0, math.cos(2 * math.pi * (y / H) * 3 - 0.9)) ** 2     # 0..1, three swells per tile
    a, b, lines, leaves, blooms = [], [], "", "", ""
    y = 0.0
    while y <= H:
        d = clump(y)
        x = sx(y) + d * 3
        a.append((x if 0 < y < H else sx(y), y))
        b.append((9 - 6 * math.sin(2 * math.pi * waves * y / H + 1.3), y))
        if 30 < y < H - 30:
            L = lambda: f"l{r.integers(0, 5)}"
            if r.random() < .40 + .5 * d:
                leaves += use(L(), x, y, -58 + r.random() * 70, .46 + r.random() * .4 + .35 * d)
            if r.random() < .16 + .5 * d:
                leaves += use(L(), x, y + 6, 18 + r.random() * 60, .42 + r.random() * .36 + .3 * d)
            if r.random() < .08 + .2 * d:
                leaves += use(L(), x, y, 160 + r.random() * 50, .4 + r.random() * .3)
            if r.random() < .04 + .2 * d:
                ln, k = (14 + r.random() * 26) * (.5 + d), (-1 if r.random() < .5 else 1)
                lines += (f"<path class='t' d='M{n1(x)} {n1(y)}c{n1(ln * .5)} {-6 * k} {n1(ln)} {-3 * k} {n1(ln)} {7 * k}"
                          f"c0 {6 * k} -8 {6 * k} -8 0c0 {-3 * k} 3 {-4 * k} 5 {-2 * k}'/>")
            q = r.random()
            if q < .03 + .24 * d:
                fx, fy = x + 5 + r.random() * (4 + 8 * d), y + (r.random() - .5) * 24
                lines += f"<path class='s2' d='M{n1(x)} {n1(y)}Q{n1((x + fx) / 2)} {n1(fy - 9)} {n1(fx)} {n1(fy)}'/>"
                blooms += use("f", fx, fy, r.random() * 72, .58 + r.random() * .36 + .35 * d)
            elif q < .09 + .3 * d:
                fx, fy = x + 6 + r.random() * 14, y - 4 - r.random() * 10
                lines += f"<path class='s2' d='M{n1(x)} {n1(y)}Q{n1(x + 2)} {n1(fy + 2)} {n1(fx)} {n1(fy)}'/>"
                blooms += use("b", fx, fy, 20 + r.random() * 50, .8 + r.random() * .5)
        y += 26 if y + 52 > H else 26 + r.random() * 22
        if H - 26 < y < H:
            y = H
    style = (f"<style>.s{{fill:none;stroke:{p['stem']};stroke-width:2.1;stroke-linecap:round}}"
             f".s2{{fill:none;stroke:{p['stem']};stroke-width:1.1;stroke-linecap:round;opacity:.85}}"
             f".t{{fill:none;stroke:{p['stem']};stroke-width:.9;stroke-linecap:round;opacity:.8}}</style>")
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' viewBox='0 0 {W} {H}'>{style}{defs(p)}"
            f"<path class='s2' d='{smooth(b)}'/><path class='s' d='{smooth(a)}'/>{lines}{leaves}{blooms}</svg>")


def meadow(mode, W=1400, H=150):
    """Stems, leaves and plum flowers growing up from the foot of the sheet, thickest at the corners."""
    p, r = PAL[mode], rng(77)
    lines = leaves = blooms = ""
    x = 10.0
    while x < W - 6:
        side = min(1, abs(x - W / 2) / (W / 2))
        w = .22 + .78 * side * side
        h = (26 + r.random() * 74) * (.45 + .9 * w)
        lean = (r.random() - .5) * 36
        tx, ty = x + lean, H - h
        lines += f"<path class='{'s' if h > 60 else 's2'}' d='M{n1(x)} {H + 4}Q{n1(x - lean * .3)} {n1(H - h * .55)} {n1(tx)} {n1(ty)}'/>"
        steps = max(1, int(h / 22))
        for i in range(1, steps + 1):
            t = i / (steps + 1)
            px, py = x + (tx - x) * t * t, H - h * t
            leaves += use(f"l{r.integers(0, 5)}", px, py, (-1 if i % 2 else 1) * (40 + r.random() * 30) - 90 + (70 if i % 2 else -70), .45 + r.random() * .45)
        q = r.random()
        if h > 44 and q < .5:
            blooms += use("f", tx, ty, r.random() * 72, .7 + r.random() * .55 * w + .2)
        elif q < .8:
            blooms += use("b", tx, ty + 2, lean, 1 + r.random() * .5)
        else:
            leaves += use(f"l{r.integers(0, 5)}", tx, ty, -90 + lean, .6)
        x += (9 + r.random() * 22) / (.3 + w)
    style = (f"<style>.s{{fill:none;stroke:{p['stem']};stroke-width:2.1;stroke-linecap:round}}"
             f".s2{{fill:none;stroke:{p['stem']};stroke-width:1.1;stroke-linecap:round;opacity:.85}}</style>")
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' viewBox='0 0 {W} {H}' preserveAspectRatio='xMidYMax slice'>"
            f"{style}{defs(p)}{lines}{leaves}{blooms}</svg>")


if __name__ == "__main__":
    paper().save(OUT / "paper.webp", quality=93, method=6)
    paper(True).save(OUT / "paper-dark.webp", quality=93, method=6)
    moss().save(OUT / "moss.webp", quality=72, method=6)
    edges()
    for mode in PAL:
        suffix = "" if mode == "day" else "-candle"
        (OUT / f"vine{suffix}.svg").write_text(vine(mode))
        (OUT / f"meadow{suffix}.svg").write_text(meadow(mode))
    total = 0
    for f in sorted(OUT.iterdir()):
        total += f.stat().st_size
        print(f"{f.name:20} {f.stat().st_size / 1024:7.1f} KB")
    print(f"{'total':20} {total / 1024:7.1f} KB")
