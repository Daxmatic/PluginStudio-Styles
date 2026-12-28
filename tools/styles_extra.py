"""styles_extra.py - eight more styles for make_skin.py.

Four with dynamic backgrounds:   aurora, sunburst, circuit, liquid
Four from vintage gear:          walnut (Minimoog-like), tweed (Fender-like amp), pedal (stompbox), tr808 (drum machine)

Each style supplies its own knob, fader, toggle, segment, card and background drawers; make_skin.py calls them
through the style dictionary and then does every check (text fit, contrast, tab count) exactly as for the others.
Needs numpy for the textured backgrounds (wood, tweed, enamel, brushed metal, sunburst rays).
"""

import math
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

M = None   # the make_skin module, set by register()


# ============================================================================================ small helpers
def grad_h(w, h, stops):
    """A horizontal gradient picture (RGBA, w x h). stops: [(position 0..1, (r, g, b)), ...]"""
    xs = np.linspace(0.0, 1.0, max(2, w))
    pos = [p for p, _ in stops]
    chans = [np.interp(xs, pos, [c[i] for _, c in stops]) for i in range(3)]
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    for i in range(3):
        arr[:, :, i] = np.tile(chans[i][:w], (h, 1)).astype(np.uint8)
    arr[:, :, 3] = 255
    return Image.fromarray(arr, "RGBA")


def grad_v(w, h, stops):
    return grad_h(h, w, stops).rotate(90, expand=True).transpose(Image.FLIP_TOP_BOTTOM).transpose(Image.FLIP_TOP_BOTTOM)


def vgrad(w, h, stops):
    ys = np.linspace(0.0, 1.0, max(2, h))
    pos = [p for p, _ in stops]
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    for i in range(3):
        col = np.interp(ys, pos, [c[i] for _, c in stops])
        arr[:, :, i] = np.tile(col.reshape(h, 1), (1, w)).astype(np.uint8)
    arr[:, :, 3] = 255
    return Image.fromarray(arr, "RGBA")


def mask_canvas(cv):
    return Image.new("L", (cv.w * M.SS, cv.h * M.SS), 0)


def fill_through(cv, picture, draw_mask):
    """Composite a picture (output size) onto the canvas through a mask drawn by draw_mask(ImageDraw, SS)."""
    m = mask_canvas(cv)
    draw_mask(ImageDraw.Draw(m), M.SS)
    layer = picture.resize((cv.w * M.SS, cv.h * M.SS), Image.BILINEAR)
    M.paste_over(cv, layer, m)


def rr(d, ss, x, y, w, h, r):
    d.rounded_rectangle([x * ss, y * ss, (x + w) * ss - 1, (y + h) * ss - 1], radius=r * ss, fill=255)


def ring_mask(d, ss, x, y, w, h, r, thick):
    rr(d, ss, x, y, w, h, r)
    d.rounded_rectangle([(x + thick) * ss, (y + thick) * ss, (x + w - thick) * ss - 1, (y + h - thick) * ss - 1],
                        radius=max(0, r - thick) * ss, fill=0)


def specular(cv, cx, cy, rx, ry, a=150):
    g = cv.layer()
    g.d.ellipse([(cx - rx) * M.SS, (cy - ry) * M.SS, (cx + rx) * M.SS, (cy + ry) * M.SS], fill=(255, 255, 255, a))
    blurred = g.im.filter(ImageFilter.GaussianBlur(1.2 * M.SS))
    cv.im = Image.alpha_composite(cv.im, blurred)
    cv.d = ImageDraw.Draw(cv.im, "RGBA")


def ticks(cv, c, r0, r1, n, col, lit_col=None, t=None, bi=False, width=2.4):
    """Scale marks around a knob; those up to the value are drawn in lit_col."""
    for i in range(n):
        f = i / (n - 1)
        a = math.radians(135 + 270 * f)
        lit = False
        if lit_col is not None and t is not None:
            lit = (f <= t + 0.001) if not bi else ((0.5 - 0.001 <= f <= t + 0.001) or (t - 0.001 <= f <= 0.5 + 0.001))
        big = i in (0, n // 2, n - 1)
        rr0 = r0 - (2 if big else 0)
        cv.line(c + rr0 * math.cos(a), c + rr0 * math.sin(a), c + r1 * math.cos(a), c + r1 * math.sin(a),
                width + (0.8 if big else 0), lit_col if lit else col, cap=False)


def noise(w, h, seed, scale=1.0):
    return np.random.RandomState(seed).randn(h, w) * scale


def to_image(arr):
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


# ============================================================================================ AURORA
def knob_aurora(t, bi, k=None):
    K = M.KNOB
    cv = M.Cv(K, K)
    c = K / 2.0
    R = c - 2
    cv.arc(c, c, R, 135, 405, 9, (30, 54, 82, 255))
    a0, a1 = M.sweep(t, bi)
    if a1 - a0 > 0.1:
        g = cv.layer()
        M.rainbow_arc(g, c, c, R, a0, a1, 9, 0.75, 1.0, 0.42, 0.78)
        cv.glow(g, 3, 1.0)
        M.rainbow_arc(cv, c, c, R, a0, a1, 9, 0.7, 1.0, 0.42, 0.78)
    M.radial_disc(cv, c, c, R - 13, (130, 184, 222), (14, 28, 50))
    cv.ellipse(c, c, R - 13, outline=(160, 228, 245, 255), width=1.8)
    cv.arc(c, c, R - 17, 205, 262, 3, (255, 255, 255, 130))
    M.pointer(cv, c, c, t, 5, R - 18, 4, (255, 255, 255, 255))
    return cv.done()


def fader_aurora(t, w, h, k=None):
    cv = M.Cv(w, h)
    cy = h / 2.0
    pad = 18
    cv.rrect(pad - 8, cy - 8, w - 2 * pad + 16, 16, 8, fill=(30, 54, 82, 255), outline=(80, 130, 170, 255), width=1.5)
    x1 = pad + (w - 2 * pad) * t
    if x1 > pad:
        pic = grad_h(w, h, [(0, (70, 255, 170)), (0.5, (60, 200, 255)), (1, (170, 110, 255))])
        g = cv.layer()
        fill_through(g, pic, lambda d, ss: rr(d, ss, pad - 8, cy - 8, x1 - pad + 8, 16, 8))
        cv.glow(g, 4, 0.9)
        fill_through(cv, pic, lambda d, ss: rr(d, ss, pad - 8, cy - 8, x1 - pad + 8, 16, 8))
    M.radial_disc(cv, x1, cy, 16, (150, 200, 235), (20, 40, 70))
    cv.ellipse(x1, cy, 16, outline=(170, 235, 250, 255), width=2.5)
    cv.ellipse(x1, cy, 5, fill=(110, 255, 200, 255))
    return cv.done()


def toggle_aurora(on):
    w, h = M.TOGGLE
    cv = M.Cv(w, h)
    cx, cy = w / 2, h / 2
    pw, ph = 76, 40
    x, y = cx - pw / 2, cy - ph / 2
    if on:
        pic = grad_h(w, h, [(0.1, (70, 255, 170)), (0.55, (60, 200, 255)), (1, (170, 110, 255))])
        g = cv.layer()
        fill_through(g, pic, lambda d, ss: rr(d, ss, x, y, pw, ph, ph / 2))
        cv.glow(g, 3, 0.9)
        fill_through(cv, pic, lambda d, ss: rr(d, ss, x, y, pw, ph, ph / 2))
        M.radial_disc(cv, x + pw - ph / 2, cy, 15, (255, 255, 255), (180, 215, 240))
    else:
        cv.rrect(x, y, pw, ph, ph / 2, fill=(30, 54, 82, 255), outline=(90, 140, 180, 255), width=2)
        M.radial_disc(cv, x + ph / 2, cy, 15, (170, 205, 230), (70, 100, 130))
    return cv.done()


def seg_aurora(on, n, w):
    h = M.SEG_H
    cv = M.Cv(w, h)
    if on:
        pic = grad_h(w, h, [(0, (70, 255, 170)), (0.5, (60, 200, 255)), (1, (170, 110, 255))])
        g = cv.layer()
        fill_through(g, pic, lambda d, ss: ring_mask(d, ss, 2, 2, w - 4, h - 4, 12, 4))
        cv.glow(g, 3, 1.1)
        cv.rrect(2, 2, w - 4, h - 4, 12, fill=(26, 58, 92, 255))
        fill_through(cv, pic, lambda d, ss: ring_mask(d, ss, 2, 2, w - 4, h - 4, 12, 4))
    else:
        cv.rrect(2, 2, w - 4, h - 4, 12, fill=(18, 34, 56, 255), outline=(70, 112, 150, 255), width=2)
    return cv.done()


def card_aurora(style, kind):
    w, h = M.SLOT_W, M.SLOT_H
    cv = M.Cv(w, h)
    fill_through(cv, vgrad(w, h, [(0, (36, 66, 98)), (1, (18, 34, 56))]), lambda d, ss: rr(d, ss, 2, 2, w - 4, h - 4, 18))
    cv.line(22, 5, w - 22, 5, 2, (255, 255, 255, 60), cap=False)
    pic = grad_h(w, h, [(0, (70, 255, 170)), (0.5, (60, 200, 255)), (1, (170, 110, 255))])
    fill_through(cv, pic, lambda d, ss: ring_mask(d, ss, 2, 2, w - 4, h - 4, 18, 2.5))
    return cv.done()


def bg_aurora(style, w, h):
    rnd = random.Random(11)
    y = np.linspace(0, 1, h).reshape(h, 1)
    base = np.zeros((h, w, 3))
    for i, (a, b) in enumerate(zip((6, 10, 30), (4, 28, 52))):
        base[:, :, i] = (a + (b - a) * y)
    im = to_image(base).convert("RGBA")
    ribbons = [((70, 255, 170), 0.30, 70, 0.0052, 0.0), ((60, 200, 255), 0.42, 60, 0.0042, 1.6),
               ((170, 110, 255), 0.55, 64, 0.0036, 3.1), ((70, 255, 200), 0.22, 50, 0.0063, 4.4)]
    for col, yc, amp, freq, ph in ribbons:
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        for dy in range(-110, 111, 4):
            a = int(46 * (1 - abs(dy) / 110.0) ** 2)
            pts = [(x, h * yc + amp * math.sin(x * freq + ph) + 30 * math.sin(x * freq * 2.3 + ph * 1.7) + dy) for x in range(0, w + 8, 8)]
            d.line(pts, fill=col + (a,), width=5)
        im = Image.alpha_composite(im, layer.filter(ImageFilter.GaussianBlur(7)))
    stars = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stars)
    for _ in range(140):
        x, yy = rnd.randint(0, w), rnd.randint(0, int(h * 0.7))
        r = rnd.choice((1, 1, 2))
        sd.ellipse([x, yy, x + r, yy + r], fill=(220, 240, 255, rnd.randint(90, 220)))
    return Image.alpha_composite(im, stars).convert("RGB")


# ============================================================================================ SUNBURST
BROWN = (58, 30, 12)
CREAM = (244, 228, 193)
SUN_COLS = [(255, 150, 30), (230, 70, 40), (255, 210, 60)]


def knob_sun(t, bi, k=None):
    K = M.KNOB
    cv = M.Cv(K, K)
    c = K / 2.0
    R = c - 2
    cv.ellipse(c, c, R, fill=BROWN + (255,))
    a0, a1 = M.sweep(t, bi)
    for i, col in enumerate(SUN_COLS):
        r = R - 1.5 - i * 4.6
        cv.arc(c, c, r, 135, 405, 3.6, (122, 74, 44, 255), cap=False)
        if a1 - a0 > 0.1:
            cv.arc(c, c, r, a0, a1, 3.6, col + (255,), cap=False)
    body = R - 17
    cv.ellipse(c, c, body, fill=CREAM + (255,), outline=BROWN + (255,), width=3)
    for i in range(10):
        a = math.radians(i * 36 + 18)
        cv.line(c + (body - 9) * math.cos(a), c + (body - 9) * math.sin(a), c + (body - 4) * math.cos(a), c + (body - 4) * math.sin(a), 2, (230, 120, 30, 255), cap=False)
    M.pointer(cv, c, c, t, 2, body - 3, 5, BROWN + (255,))
    return cv.done()


def fader_sun(t, w, h, k=None):
    cv = M.Cv(w, h)
    cy = h / 2.0
    pad = 16
    th = 24
    cv.rrect(pad - 8, cy - th / 2, w - 2 * pad + 16, th, th / 2, fill=BROWN + (255,))
    x1 = pad + (w - 2 * pad) * t
    if x1 > pad:
        for i, col in enumerate(SUN_COLS):
            yy = cy - 6.5 + i * 6.5
            cv.line(pad - 3, yy, x1, yy, 4.6, col + (255,), cap=False)
    cv.ellipse(x1, cy, h / 2 - 4, fill=CREAM + (255,), outline=BROWN + (255,), width=3.5)
    cv.ellipse(x1, cy, 5.5, fill=(255, 150, 30, 255))
    return cv.done()


def toggle_sun(on):
    w, h = M.TOGGLE
    cv = M.Cv(w, h)
    cx, cy = w / 2, h / 2
    pw, ph = 74, 42
    x, y = cx - pw / 2, cy - ph / 2
    cv.rrect(x + 2, y + 3, pw, ph, ph / 2, fill=BROWN + (255,))
    cv.rrect(x, y, pw, ph, ph / 2, fill=((255, 168, 48, 255) if on else CREAM + (255,)), outline=BROWN + (255,), width=3.5)
    kx = x + pw - ph / 2 if on else x + ph / 2
    cv.ellipse(kx, cy, 13, fill=CREAM + (255,) if on else (255, 150, 30, 255), outline=BROWN + (255,), width=3)
    return cv.done()


def seg_sun(on, n, w):
    h = M.SEG_H
    cv = M.Cv(w, h)
    cv.rrect(5, 6, w - 7, h - 8, 12, fill=BROWN + (255,))
    cv.rrect(2, 2 + (3 if on else 0), w - 7, h - 8, 12, fill=(255, 176, 56, 255) if on else CREAM + (255,), outline=BROWN + (255,), width=3.5)
    return cv.done()


def card_sun(style, kind):
    w, h = M.SLOT_W, M.SLOT_H
    cv = M.Cv(w, h)
    cv.rrect(6, 7, w - 8, h - 9, 16, fill=BROWN + (255,))
    cv.rrect(2, 2, w - 8, h - 9, 16, fill=CREAM + (255,), outline=BROWN + (255,), width=4)
    cv.rrect(8, 8, w - 20, h - 21, 10, outline=(236, 150, 60, 255), width=2)
    for i, col in enumerate(SUN_COLS):
        cv.line(22, h - 17 + i * 3.4, w - 30, h - 17 + i * 3.4, 2.6, col + (255,), cap=False)
    return cv.done()


def bg_sun(style, w, h):
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = w / 2.0, h * 1.18
    ang = np.arctan2(yy - cy, xx - cx)
    ray = (np.floor((ang + math.pi) / (math.pi / 22)).astype(int)) % 2
    dist = np.hypot(xx - cx, yy - cy)
    a = np.where(ray == 0, 1.0, 0.0)
    fade = np.clip(1.0 - dist / 1500.0, 0.25, 1.0)
    col = np.zeros((h, w, 3))
    c0, c1 = np.array([150, 62, 18]), np.array([96, 40, 14])
    for i in range(3):
        col[:, :, i] = (a * c0[i] + (1 - a) * c1[i]) * fade
    im = to_image(col).convert("RGBA")
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i, (r, cc) in enumerate(((330, (255, 210, 60)), (290, (255, 150, 30)), (250, (230, 70, 40)), (210, (120, 30, 20)))):
        d.pieslice([cx - r, cy - r, cx + r, cy + r], 180, 360, fill=cc + (120,))
    return Image.alpha_composite(im, layer).convert("RGB")


# ============================================================================================ CIRCUIT
CYAN = (0, 230, 255)
TRACE = (16, 100, 76)


def knob_circuit(t, bi, k=None):
    K = M.KNOB
    cv = M.Cv(K, K)
    c = K / 2.0
    n = 20
    for i in range(n):
        f = i / (n - 1)
        a = math.radians(135 + 270 * f)
        px, py = c + (c - 6) * math.cos(a), c + (c - 6) * math.sin(a)
        lit = (f <= t + 0.001) if not bi else ((0.5 - 0.001 <= f <= t + 0.001) or (t - 0.001 <= f <= 0.5 + 0.001))
        if lit:
            g = cv.layer()
            g.ellipse(px, py, 5, fill=CYAN + (255,))
            cv.glow(g, 3, 1.4)
            cv.ellipse(px, py, 4.4, fill=(150, 250, 255, 255))
        else:
            cv.ellipse(px, py, 4.2, fill=(10, 52, 44, 255), outline=TRACE + (255,), width=1.2)
    s = 17
    cv.rrect(c - s, c - s, 2 * s, 2 * s, 5, fill=(10, 38, 32, 255), outline=(0, 200, 150, 255), width=2)
    for i in range(4):   # chip pins
        o = -9 + i * 6
        cv.line(c - s - 4, c + o, c - s, c + o, 2, (190, 190, 160, 255), cap=False)
        cv.line(c + s, c + o, c + s + 4, c + o, 2, (190, 190, 160, 255), cap=False)
    M.pointer(cv, c, c, t, 0, s + 1, 3.4, CYAN + (255,))
    cv.ellipse(c, c, 3.4, fill=CYAN + (255,))
    return cv.done()


def fader_circuit(t, w, h, k=None):
    cv = M.Cv(w, h)
    cy = h / 2.0
    pad = 22
    x1 = pad + (w - 2 * pad) * t
    cv.line(pad - 8, cy, w - pad + 8, cy, 4, TRACE + (255,), cap=False)
    n = 11
    for i in range(n):
        x = pad + (w - 2 * pad) * i / (n - 1)
        lit = x <= x1 + 0.5
        cv.ellipse(x, cy, 5, fill=(10, 52, 44, 255) if not lit else CYAN + (255,), outline=TRACE + (255,), width=1.2)
    g = cv.layer()
    g.line(pad - 8, cy, x1, cy, 5, CYAN + (255,), cap=False)
    cv.glow(g, 3, 1.2)
    cv.line(pad - 8, cy, x1, cy, 4, (130, 245, 255, 255), cap=False)
    cv.rrect(x1 - 14, cy - 19, 28, 38, 5, fill=(10, 38, 32, 255), outline=CYAN + (255,), width=3)
    for dx in (-5, 0, 5):
        cv.line(x1 + dx, cy - 11, x1 + dx, cy + 11, 2, (0, 200, 150, 255), cap=False)
    return cv.done()


def toggle_circuit(on):
    w, h = M.TOGGLE
    cv = M.Cv(w, h)
    cv.rrect(6, 12, w - 12, h - 24, 5, fill=(20, 72, 150, 255), outline=(120, 170, 240, 255), width=2)
    cv.rrect(14, 21, w - 28, h - 42, 3, fill=(8, 22, 44, 255))
    sx = w - 14 - 26 if on else 14
    cv.rrect(sx, 18, 26, h - 36, 3, fill=(244, 244, 244, 255), outline=(120, 120, 120, 255), width=1.5)
    if on:
        g = cv.layer()
        g.ellipse(w - 14, 12, 5, fill=CYAN + (255,))
        cv.glow(g, 3, 1.5)
    cv.ellipse(w - 14, 12, 3.6, fill=CYAN + (255,) if on else (10, 60, 70, 255))
    return cv.done()


def seg_circuit(on, n, w):
    h = M.SEG_H
    cv = M.Cv(w, h)
    if on:
        g = cv.layer()
        g.rrect(3, 3, w - 6, h - 6, 6, outline=CYAN + (255,), width=4)
        cv.glow(g, 3, 1.4)
        cv.rrect(3, 3, w - 6, h - 6, 6, fill=(8, 56, 56, 255), outline=(130, 245, 255, 255), width=3)
    else:
        cv.rrect(3, 3, w - 6, h - 6, 6, fill=(6, 24, 20, 255), outline=TRACE + (255,), width=2)
    return cv.done()


def card_circuit(style, kind):
    w, h = M.SLOT_W, M.SLOT_H
    cv = M.Cv(w, h)
    cv.rrect(2, 2, w - 4, h - 4, 8, fill=(7, 28, 22, 255), outline=(0, 170, 130, 255), width=2)
    for x0, y0, dx, dy in ((8, 8, 1, 1), (w - 9, 8, -1, 1), (8, h - 9, 1, -1), (w - 9, h - 9, -1, -1)):
        cv.ellipse(x0, y0, 3.5, outline=(0, 230, 255, 255), width=1.6)
        cv.line(x0 + 4 * dx, y0 + 4 * dy, x0 + 16 * dx, y0 + 16 * dy, 1.6, (0, 170, 130, 255), cap=False)
    return cv.done()


def bg_circuit(style, w, h):
    rnd = random.Random(5)
    im = Image.new("RGBA", (w, h), (4, 16, 13, 255))
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for _ in range(70):
        x, y = rnd.randrange(0, w, 20), rnd.randrange(0, h, 20)
        pts = [(x, y)]
        dx, dy = rnd.choice(((1, 0), (-1, 0), (0, 1), (0, -1)))
        for _seg in range(rnd.randint(2, 5)):
            ln = rnd.randint(2, 7) * 20
            x, y = x + dx * ln, y + dy * ln
            pts.append((x, y))
            if rnd.random() < 0.6:   # a 45 degree bend
                x, y = x + dy * 20 + dx * 20, y + dx * 20 + dy * 20
                pts.append((x, y))
            dx, dy = (dy, dx) if rnd.random() < 0.5 else (-dy, -dx)
        d.line(pts, fill=(14, 92, 70, 230), width=3, joint="curve")
        for p in (pts[0], pts[-1]):
            d.ellipse([p[0] - 6, p[1] - 6, p[0] + 6, p[1] + 6], outline=(20, 120, 90, 255), width=3)
    for _ in range(7):   # chips
        x, y = rnd.randrange(40, w - 120, 20), rnd.randrange(40, h - 80, 20)
        cw, ch = rnd.choice((60, 80, 100)), rnd.choice((40, 60))
        d.rectangle([x, y, x + cw, y + ch], fill=(6, 22, 18, 255), outline=(20, 120, 90, 255), width=2)
        for px in range(x + 8, x + cw - 4, 12):
            d.line([px, y - 6, px, y], fill=(150, 150, 120, 200), width=2)
            d.line([px, y + ch, px, y + ch + 6], fill=(150, 150, 120, 200), width=2)
    im = Image.alpha_composite(im, lay)
    pulses = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pulses)
    for _ in range(26):
        x, y = rnd.randint(0, w), rnd.randint(0, h)
        pd.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(0, 230, 255, 255))
    im = Image.alpha_composite(im, pulses.filter(ImageFilter.GaussianBlur(4)))
    im = Image.alpha_composite(im, pulses)
    return im.convert("RGB")


# ============================================================================================ LIQUID
PINK, ORANGE = (255, 60, 170), (255, 160, 40)


def knob_liquid(t, bi, k=None):
    K = M.KNOB
    cv = M.Cv(K, K)
    c = K / 2.0
    R = c - 2
    cv.arc(c, c, R, 135, 405, 11, (70, 24, 120, 255))
    a0, a1 = M.sweep(t, bi)
    if a1 - a0 > 0.1:
        g = cv.layer()
        M.rainbow_arc(g, c, c, R, a0, a1, 11, 0.8, 1.0, 0.92, 1.08)
        cv.glow(g, 3, 1.0)
        M.rainbow_arc(cv, c, c, R, a0, a1, 11, 0.78, 1.0, 0.92, 1.08)
    M.radial_disc(cv, c, c, R - 15, (170, 70, 210), (36, 10, 74))
    cv.ellipse(c, c, R - 15, outline=(255, 150, 215, 255), width=1.8)
    specular(cv, c - 7, c - 11, 11, 5, 150)
    M.pointer(cv, c, c, t, 6, R - 19, 4.6, (255, 255, 255, 255))
    return cv.done()


def fader_liquid(t, w, h, k=None):
    cv = M.Cv(w, h)
    cy = h / 2.0
    pad = 18
    cv.rrect(pad - 8, cy - 10, w - 2 * pad + 16, 20, 10, fill=(40, 12, 80, 255), outline=(150, 60, 200, 255), width=1.5)
    x1 = pad + (w - 2 * pad) * t
    if x1 > pad:
        pic = grad_h(w, h, [(0, PINK), (1, ORANGE)])
        fill_through(cv, pic, lambda d, ss: rr(d, ss, pad - 6, cy - 8, x1 - pad + 6, 16, 8))
        cv.line(pad - 2, cy - 4, x1 - 2, cy - 4, 2.4, (255, 255, 255, 120), cap=False)
    M.radial_disc(cv, x1, cy, 17, (255, 205, 235), (190, 40, 140))
    cv.ellipse(x1, cy, 17, outline=(255, 255, 255, 220), width=2)
    specular(cv, x1 - 5, cy - 7, 7, 3.6, 170)
    return cv.done()


def toggle_liquid(on):
    w, h = M.TOGGLE
    cv = M.Cv(w, h)
    cx, cy = w / 2, h / 2
    pw, ph = 76, 40
    x, y = cx - pw / 2, cy - ph / 2
    if on:
        fill_through(cv, grad_h(w, h, [(0.1, PINK), (1, ORANGE)]), lambda d, ss: rr(d, ss, x, y, pw, ph, ph / 2))
        cv.line(x + 14, y + 9, x + pw - 14, y + 9, 3, (255, 255, 255, 120), cap=False)
        M.radial_disc(cv, x + pw - ph / 2, cy, 15, (255, 255, 255), (230, 170, 210))
    else:
        cv.rrect(x, y, pw, ph, ph / 2, fill=(54, 18, 100, 255), outline=(170, 80, 220, 255), width=2)
        M.radial_disc(cv, x + ph / 2, cy, 15, (230, 190, 245), (110, 60, 160))
    return cv.done()


def seg_liquid(on, n, w):
    h = M.SEG_H
    cv = M.Cv(w, h)
    if on:
        cv.rrect(2, 2, w - 4, h - 4, 16, fill=(70, 20, 120, 255))
        fill_through(cv, grad_h(w, h, [(0, PINK), (1, ORANGE)]), lambda d, ss: ring_mask(d, ss, 2, 2, w - 4, h - 4, 16, 4))
        cv.line(14, 9, w - 14, 9, 2.4, (255, 255, 255, 90), cap=False)
    else:
        cv.rrect(2, 2, w - 4, h - 4, 16, fill=(40, 12, 80, 255), outline=(150, 60, 200, 255), width=2)
    return cv.done()


def card_liquid(style, kind):
    w, h = M.SLOT_W, M.SLOT_H
    cv = M.Cv(w, h)
    fill_through(cv, vgrad(w, h, [(0, (52, 18, 104)), (1, (30, 8, 62))]), lambda d, ss: rr(d, ss, 2, 2, w - 4, h - 4, 20))
    g = cv.layer()
    g.d.ellipse([20 * M.SS, -h * 0.55 * M.SS, (w - 20) * M.SS, h * 0.45 * M.SS], fill=(255, 255, 255, 26))
    cv.over(g)
    fill_through(cv, grad_h(w, h, [(0, PINK), (1, ORANGE)]), lambda d, ss: ring_mask(d, ss, 2, 2, w - 4, h - 4, 20, 2.6))
    return cv.done()


def bg_liquid(style, w, h):
    y = np.linspace(0, 1, h).reshape(h, 1)
    base = np.zeros((h, w, 3))
    for i, (a, b) in enumerate(zip((34, 8, 70), (12, 6, 34))):
        base[:, :, i] = a + (b - a) * y
    im = to_image(base).convert("RGBA")
    waves = [((200, 30, 150), 0.30, 60, 0.0047, 0.0, 100), ((100, 40, 200), 0.46, 70, 0.0038, 1.7, 110),
             ((40, 80, 230), 0.62, 56, 0.0050, 3.3, 100), ((255, 130, 40), 0.78, 50, 0.0042, 0.8, 110),
             ((220, 40, 150), 0.92, 44, 0.0058, 2.4, 100)]
    for col, yc, amp, freq, ph, a in waves:
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        pts = [(x, h * yc + amp * math.sin(x * freq + ph) + 24 * math.sin(x * freq * 2.1 + ph * 1.3)) for x in range(0, w + 8, 8)]
        d.polygon(pts + [(w, h), (0, h)], fill=col + (a,))
        im = Image.alpha_composite(im, layer.filter(ImageFilter.GaussianBlur(3)))
    im = Image.alpha_composite(im, Image.new("RGBA", (w, h), (10, 0, 30, 96)))
    return im.convert("RGB")


# ============================================================================================ WALNUT
CREAM_W = (236, 226, 196)
MOOG_ORANGE = (255, 140, 30)


def knob_walnut(t, bi, k=None):
    K = M.KNOB
    cv = M.Cv(K, K)
    c = K / 2.0
    ticks(cv, c, c - 8, c - 1.5, 11, (150, 140, 118, 255), MOOG_ORANGE + (255,), t, bi)
    skirt = c - 11
    M.radial_disc(cv, c, c, skirt, (250, 242, 220), (170, 160, 134))
    cv.ellipse(c, c, skirt, outline=(40, 36, 30, 255), width=1.5)
    cap = skirt - 5
    M.radial_disc(cv, c, c, cap, (70, 66, 62), (14, 12, 12))
    for i in range(30):
        a = math.radians(i * 12)
        cv.line(c + (cap - 3) * math.cos(a), c + (cap - 3) * math.sin(a), c + cap * math.cos(a), c + cap * math.sin(a), 1.2, (110, 104, 96, 255), cap=False)
    M.pointer(cv, c, c, t, 3, skirt - 2, 4.4, (255, 255, 255, 255))
    return cv.done()


def fader_walnut(t, w, h, k=None):
    cv = M.Cv(w, h)
    cy = h / 2.0
    pad = 16
    n = 11
    for i in range(n):
        x = pad + (w - 2 * pad) * i / (n - 1)
        cv.line(x, 3, x, 9 if i % 5 else 14, 2, (170, 160, 134, 255), cap=False)
    cv.rrect(pad - 8, cy - 4, w - 2 * pad + 16, 8, 4, fill=(4, 4, 4, 255), outline=(120, 112, 96, 255), width=1.3)
    x1 = pad + (w - 2 * pad) * t
    cv.rrect(pad - 6, cy - 2, x1 - pad + 6, 4, 2, fill=MOOG_ORANGE + (255,))
    cv.rrect(x1 - 10, cy - 20, 20, 40, 3, fill=(24, 22, 22, 255), outline=(230, 220, 190, 255), width=1.8)
    cv.line(x1, cy - 16, x1, cy + 16, 3.2, (255, 255, 255, 255), cap=False)
    return cv.done()


def toggle_walnut(on):
    w, h = M.TOGGLE
    cv = M.Cv(w, h)
    cv.rrect(10, 8, w - 20, h - 16, 5, fill=(10, 9, 9, 255), outline=(210, 198, 168, 255), width=2)
    if on:
        cv.rrect(14, 12, w - 28, (h - 24) / 2 + 2, 3, fill=MOOG_ORANGE + (255,))
        cv.rrect(14, h / 2 + 2, w - 28, (h - 24) / 2 - 2, 3, fill=(50, 46, 42, 255))
    else:
        cv.rrect(14, 12, w - 28, (h - 24) / 2 - 2, 3, fill=(50, 46, 42, 255))
        cv.rrect(14, h / 2 - 2, w - 28, (h - 24) / 2 + 2, 3, fill=(232, 222, 192, 255))
    return cv.done()


def seg_walnut(on, n, w):
    h = M.SEG_H
    cv = M.Cv(w, h)
    cv.rrect(2, 2, w - 4, h - 4, 5, fill=(32, 28, 26, 255) if on else (18, 16, 16, 255),
             outline=(230, 220, 190, 255) if on else (112, 104, 90, 255), width=2.5 if on else 2)
    if on:
        cv.rrect(8, h - 14, w - 16, 7, 2, fill=MOOG_ORANGE + (255,))
    return cv.done()


def card_walnut(style, kind):
    w, h = M.SLOT_W, M.SLOT_H
    cv = M.Cv(w, h)
    fill_through(cv, vgrad(w, h, [(0, (34, 32, 32)), (1, (20, 18, 18))]), lambda d, ss: rr(d, ss, 2, 2, w - 4, h - 4, 7))
    cv.rrect(2, 2, w - 4, h - 4, 7, outline=(214, 202, 172, 255), width=2)
    cv.rrect(6, 6, w - 12, h - 12, 4, outline=(60, 56, 52, 255), width=1)
    return cv.done()


def bg_walnut(style, w, h):
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    warp = 7 * np.sin(xx * 0.006 + yy * 0.02) + 3 * np.sin(xx * 0.017 - yy * 0.05)
    rings = np.sin((yy + warp) * 0.085) * 0.5 + np.sin((yy + warp) * 0.31 + 1.3) * 0.25
    fine = noise(w, h, 3, 1.0)
    fine = np.array(Image.fromarray(((fine - fine.min()) / (fine.max() - fine.min()) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8)), dtype=float) / 255.0
    streak = np.array(Image.fromarray((np.random.RandomState(9).rand(h, 1) * 255).astype(np.uint8)).resize((w, h)), dtype=float) / 255.0
    v = 0.62 + 0.22 * rings + 0.22 * (fine - 0.5) + 0.12 * (streak - 0.5)
    col = np.zeros((h, w, 3))
    base = np.array([112, 62, 30])
    for i in range(3):
        col[:, :, i] = base[i] * v
    vig = 1.0 - 0.35 * (((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) / 2
    col *= vig[:, :, None]
    return to_image(col)


# ============================================================================================ TWEED
GOLD = (214, 175, 70)


def knob_tweed(t, bi, k=None):
    K = M.KNOB
    cv = M.Cv(K, K)
    c = K / 2.0
    ticks(cv, c, c - 7, c - 1.5, 11, (150, 126, 70, 255), (255, 214, 110, 255), t, bi)
    skirt = c - 10
    M.radial_disc(cv, c, c, skirt, (74, 70, 64), (12, 11, 10))
    cv.ellipse(c, c, skirt, outline=(214, 214, 220, 255), width=2.4)
    a = math.radians(135 + 270 * t)
    ux, uy = math.cos(a), math.sin(a)
    px, py = -uy, ux
    tip = skirt - 1
    pts = [(c + px * 8, c + py * 8), (c + ux * tip + px * 2.2, c + uy * tip + py * 2.2),
           (c + ux * (tip + 2.5), c + uy * (tip + 2.5)), (c + ux * tip - px * 2.2, c + uy * tip - py * 2.2),
           (c - px * 8, c - py * 8)]
    cv.poly(pts, fill=(246, 238, 212, 255))
    cv.d.line([(x * M.SS, y * M.SS) for x, y in pts + [pts[0]]], fill=(40, 30, 20, 255), width=int(1.6 * M.SS))
    cv.ellipse(c, c, 4, fill=(214, 214, 220, 255), outline=(40, 30, 20, 255), width=1.2)
    return cv.done()


def fader_tweed(t, w, h, k=None):
    cv = M.Cv(w, h)
    cy = h / 2.0
    pad = 18
    for i in range(11):
        x = pad + (w - 2 * pad) * i / 10
        cv.line(x, 3, x, 9 if i % 5 else 14, 2, GOLD + (255,), cap=False)
    cv.rrect(pad - 8, cy - 5, w - 2 * pad + 16, 10, 5, fill=(10, 8, 6, 255), outline=GOLD + (255,), width=1.6)
    x1 = pad + (w - 2 * pad) * t
    cap = vgrad(w, h, [(0.15, (240, 240, 246)), (0.5, (170, 170, 178)), (0.85, (110, 110, 120))])
    fill_through(cv, cap, lambda d, ss: rr(d, ss, x1 - 13, cy - 20, 26, 40, 4))
    cv.rrect(x1 - 13, cy - 20, 26, 40, 4, outline=(30, 26, 22, 255), width=1.8)
    cv.line(x1, cy - 14, x1, cy + 14, 3, (20, 16, 14, 255), cap=False)
    return cv.done()


def toggle_tweed(on):
    w, h = M.TOGGLE
    cv = M.Cv(w, h)
    cx, cy = w / 2, h / 2
    cv.ellipse(cx, cy, 28, fill=(60, 58, 54, 255))
    cv.ellipse(cx, cy, 28, outline=(214, 214, 220, 255), width=3)
    if on:
        g = cv.layer()
        g.ellipse(cx, cy, 21, fill=(255, 50, 40, 255))
        cv.glow(g, 6, 1.6)
        M.radial_disc(cv, cx, cy, 21, (255, 170, 150), (210, 20, 16))
    else:
        M.radial_disc(cv, cx, cy, 21, (150, 50, 46), (60, 8, 8))
    cv.ellipse(cx, cy, 21, outline=(40, 8, 8, 255), width=1.5)
    specular(cv, cx - 7, cy - 9, 7, 4, 150 if on else 70)
    return cv.done()


def seg_tweed(on, n, w):
    h = M.SEG_H
    cv = M.Cv(w, h)
    if on:
        cv.rrect(2, 2, w - 4, h - 4, 7, fill=(112, 76, 22, 255), outline=(255, 214, 110, 255), width=3)
        cv.line(10, 9, w - 10, 9, 2, (255, 224, 150, 160), cap=False)
    else:
        cv.rrect(2, 2, w - 4, h - 4, 7, fill=(44, 36, 28, 255), outline=(150, 120, 60, 255), width=2)
    return cv.done()


def card_tweed(style, kind):
    w, h = M.SLOT_W, M.SLOT_H
    cv = M.Cv(w, h)
    cv.rrect(2, 2, w - 4, h - 4, 12, fill=(26, 22, 18, 255), outline=GOLD + (255,), width=3)
    for x in range(18, w - 14, 10):   # stitching
        cv.line(x, 9, x + 5, 9, 1.4, (214, 175, 70, 150), cap=False)
        cv.line(x, h - 10, x + 5, h - 10, 1.4, (214, 175, 70, 150), cap=False)
    return cv.done()


def bg_tweed(style, w, h):
    yy, xx = np.mgrid[0:h, 0:w]
    weave = (((xx // 3) + (yy // 3)) % 2).astype(float)
    thread = 0.5 + 0.5 * np.sin(xx * 1.1) * np.sin(yy * 1.1)
    n = noise(w, h, 4, 1.0)
    v = 0.45 + 0.22 * weave + 0.14 * thread + 0.06 * n
    col = np.zeros((h, w, 3))
    base = np.array([196, 168, 116])
    for i in range(3):
        col[:, :, i] = base[i] * v
    for y0 in (22, 34, h - 40, h - 28):   # dark stripes
        col[y0:y0 + 6, :, :] = np.array([40, 26, 16])
    return to_image(col)


# ============================================================================================ PEDAL
def knob_pedal(t, bi, k=None):
    K = M.KNOB
    cv = M.Cv(K, K)
    c = K / 2.0
    ticks(cv, c, c - 7, c - 1.5, 11, (190, 205, 195, 255), (255, 255, 255, 255), t, bi)
    skirt = c - 10
    cv.ellipse(c, c, skirt, fill=(20, 22, 22, 255))
    for i in range(36):
        a = math.radians(i * 10)
        cv.line(c + (skirt - 4) * math.cos(a), c + (skirt - 4) * math.sin(a), c + skirt * math.cos(a), c + skirt * math.sin(a), 1.6, (96, 100, 104, 255), cap=False)
    top = skirt - 5
    M.radial_disc(cv, c, c, top, (250, 250, 255), (74, 78, 88))
    cv.ellipse(c, c, top, outline=(30, 32, 36, 255), width=1.5)
    specular(cv, c - 7, c - 10, 12, 5, 140)
    M.pointer(cv, c, c, t, 2, top - 2, 4.4, (20, 22, 24, 255))
    return cv.done()


def fader_pedal(t, w, h, k=None):
    cv = M.Cv(w, h)
    cy = h / 2.0
    pad = 18
    cv.rrect(pad - 8, cy - 6, w - 2 * pad + 16, 12, 6, fill=(8, 12, 10, 255), outline=(200, 214, 204, 255), width=1.6)
    x1 = pad + (w - 2 * pad) * t
    cv.rrect(pad - 5, cy - 3, x1 - pad + 5, 6, 3, fill=(255, 255, 255, 255))
    cap = vgrad(w, h, [(0.1, (250, 250, 255)), (0.5, (160, 164, 174)), (0.9, (90, 94, 104))])
    fill_through(cv, cap, lambda d, ss: rr(d, ss, x1 - 12, cy - 20, 24, 40, 8))
    cv.rrect(x1 - 12, cy - 20, 24, 40, 8, outline=(24, 26, 30, 255), width=2)
    cv.line(x1, cy - 12, x1, cy + 12, 3, (20, 22, 24, 255), cap=False)
    return cv.done()


def toggle_pedal(on):
    w, h = M.TOGGLE
    cv = M.Cv(w, h)
    cx, cy = w / 2 - 4, h / 2 + 2
    hexpts = [(cx + 29 * math.cos(math.radians(60 * i + 30)), cy + 29 * math.sin(math.radians(60 * i + 30))) for i in range(6)]
    cv.poly(hexpts, fill=(122, 126, 136, 255))
    cv.d.line([(x * M.SS, y * M.SS) for x, y in hexpts + [hexpts[0]]], fill=(30, 32, 36, 255), width=int(2 * M.SS))
    inner = (232, 232, 240) if not on else (170, 172, 182)
    M.radial_disc(cv, cx, cy, 22, inner, (70, 72, 82))
    cv.ellipse(cx, cy, 22, outline=(24, 26, 30, 255), width=2)
    if on:
        g = cv.layer()
        g.ellipse(w - 12, 11, 6.5, fill=(255, 40, 40, 255))
        cv.glow(g, 4, 1.8)
    cv.ellipse(w - 12, 11, 5.2, fill=(255, 70, 70, 255) if on else (90, 14, 14, 255), outline=(20, 20, 20, 255), width=1.2)
    return cv.done()


def seg_pedal(on, n, w):
    h = M.SEG_H
    cv = M.Cv(w, h)
    cv.rrect(2, 2, w - 4, h - 4, 10, fill=(40, 52, 44, 255) if on else (20, 28, 22, 255),
             outline=(255, 255, 255, 255) if on else (120, 140, 126, 255), width=3 if on else 2)
    if on:
        g = cv.layer()
        g.ellipse(w / 2, 9, 4.6, fill=(255, 40, 40, 255))
        cv.glow(g, 3, 1.6)
        cv.ellipse(w / 2, 9, 3.4, fill=(255, 90, 90, 255))
    return cv.done()


def card_pedal(style, kind):
    w, h = M.SLOT_W, M.SLOT_H
    cv = M.Cv(w, h)
    cv.rrect(2, 2, w - 4, h - 4, 12, fill=(14, 20, 16, 255), outline=(244, 244, 244, 255), width=3)
    for sx, sy in ((11, 11), (w - 11, 11), (11, h - 11), (w - 11, h - 11)):
        M.radial_disc(cv, sx, sy, 4.2, (240, 240, 245), (100, 104, 112))
        cv.line(sx - 2.6, sy + 1, sx + 2.6, sy - 1, 1.1, (40, 42, 48, 255), cap=False)
    return cv.done()


def bg_pedal(style, w, h):
    rng = np.random.RandomState(12)
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    dents = np.zeros((h, w))
    for _ in range(260):   # hammered finish
        cx, cy, r = rng.randint(0, w), rng.randint(0, h), rng.randint(18, 44)
        d = np.hypot(xx - cx, yy - cy)
        dents += np.where(d < r, np.cos(d / r * math.pi / 2) * rng.uniform(-0.08, 0.08), 0)
    n = noise(w, h, 6, 0.03)
    v = 0.78 + dents + n
    col = np.zeros((h, w, 3))
    base = np.array([22, 128, 66])
    for i in range(3):
        col[:, :, i] = base[i] * v
    speck = rng.rand(h, w)
    col[speck > 0.9985] = (255, 255, 255)
    col[speck < 0.0015] = (0, 30, 10)
    return to_image(col)


# ============================================================================================ TR808
RED808, ORANGE808, YELLOW808, CREAM808 = (224, 50, 40), (250, 140, 30), (250, 210, 50), (240, 232, 206)


def knob_tr808(t, bi, k=None):
    K = M.KNOB
    cv = M.Cv(K, K)
    c = K / 2.0
    R = c - 3
    cv.arc(c, c, R, 135, 405, 4.4, (120, 114, 100, 255), cap=False)
    a0, a1 = M.sweep(t, bi)
    if a1 - a0 > 0.1:
        cv.arc(c, c, R, a0, a1, 4.4, (RED808 if not bi else ORANGE808) + (255,), cap=True)
    cap = R - 9
    M.radial_disc(cv, c, c, cap, (92, 92, 92), (16, 16, 16))
    cv.ellipse(c, c, cap, outline=(8, 8, 8, 255), width=2)
    cv.ellipse(c, c, cap - 7, outline=(60, 60, 60, 255), width=1.2)
    M.pointer(cv, c, c, t, 4, cap - 1, 5, (250, 250, 250, 255))
    return cv.done()


def fader_tr808(t, w, h, k=None):
    cv = M.Cv(w, h)
    cy = h / 2.0
    pad = 16
    for i in range(11):
        x = pad + (w - 2 * pad) * i / 10
        cv.line(x, 4, x, 10 if i % 5 else 15, 2, (70, 66, 58, 255), cap=False)
        cv.line(x, h - 10 if i % 5 else h - 15, x, h - 4, 2, (70, 66, 58, 255), cap=False)
    cv.rrect(pad - 6, cy - 5, w - 2 * pad + 12, 10, 5, fill=(24, 22, 20, 255), outline=(70, 66, 58, 255), width=1.5)
    x1 = pad + (w - 2 * pad) * t
    cv.rrect(x1 - 10, cy - 21, 20, 42, 3, fill=(24, 24, 24, 255), outline=(0, 0, 0, 255), width=1.5)
    cv.rrect(x1 - 8, cy - 19, 16, 8, 2, fill=(70, 70, 70, 255))
    cv.line(x1, cy - 17, x1, cy + 17, 3.4, (250, 250, 250, 255), cap=False)
    return cv.done()


def toggle_tr808(on):
    w, h = M.TOGGLE
    cv = M.Cv(w, h)
    x, y, bw, bh = 12, 10, w - 24, h - 20
    cv.rrect(x + 1, y + 3, bw, bh, 6, fill=(30, 28, 24, 255))
    if on:
        fill_through(cv, vgrad(w, h, [(0, (255, 120, 100)), (0.2, (236, 56, 44)), (1, (170, 20, 16))]), lambda d, ss: rr(d, ss, x, y, bw, bh, 6))
        cv.line(x + 8, y + 8, x + bw - 8, y + 8, 3, (255, 210, 200, 200), cap=False)
    else:
        fill_through(cv, vgrad(w, h, [(0, (150, 46, 40)), (1, (96, 24, 20))]), lambda d, ss: rr(d, ss, x, y + 2, bw, bh - 2, 6))
    cv.rrect(x, y + (0 if on else 2), bw, bh - (0 if on else 2), 6, outline=(10, 8, 8, 255), width=2.5)
    return cv.done()


def seg_tr808(on, n, w):
    h = M.SEG_H
    cv = M.Cv(w, h)
    cv.rrect(3, 6, w - 5, h - 8, 7, fill=(30, 28, 24, 255))
    cv.rrect(2, 2 + (3 if on else 0), w - 5, h - 8, 7, fill=(255, 156, 44, 255) if on else CREAM808 + (255,), outline=(10, 8, 8, 255), width=3)
    return cv.done()


def card_tr808(style, kind):
    w, h = M.SLOT_W, M.SLOT_H
    cv = M.Cv(w, h)
    cv.rrect(2, 2, w - 4, h - 4, 8, fill=(186, 180, 164, 255), outline=(66, 62, 54, 255), width=2.5)
    stripe = {"knob": RED808, "knobbi": ORANGE808, "fader": YELLOW808, "toggle": CREAM808, "radio": RED808}[kind]
    cv.rrect(2, 2, 9, h - 4, 4, fill=stripe + (255,), outline=(66, 62, 54, 255), width=1.5)
    return cv.done()


def bg_tr808(style, w, h):
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    n = noise(w, h, 8, 1.0)
    n = np.array(Image.fromarray(np.clip(n * 40 + 128, 0, 255).astype(np.uint8)).resize((w // 40 + 1, h)).resize((w, h)), dtype=float) / 255.0
    v = 0.9 + 0.08 * (n - 0.5)
    col = np.zeros((h, w, 3))
    base = np.array([214, 208, 192])
    for i in range(3):
        col[:, :, i] = base[i] * v
    for i, c in enumerate((RED808, ORANGE808, YELLOW808, CREAM808)):   # the four stripes of the original, top and bottom
        col[6 + i * 7:12 + i * 7, :, :] = c
        col[h - 34 + i * 7:h - 28 + i * 7, :, :] = c
    return to_image(col)


# ============================================================================================ registration
def register(S, mod):
    global M
    M = mod
    none = {k: (0, 0, 0) for k in ("knob", "knobbi", "fader", "toggle", "radio")}

    def add(**kw):
        kw.setdefault("kind_colour", none)
        kw.setdefault("toggle", None)
        kw.setdefault("toggle_col", None)
        kw.setdefault("seg", None)
        kw.setdefault("seg_col", None)
        S[kw["id"]] = kw

    add(id="aurora", tab="AURORA", title="Aurora Glass", bg="06101e", card="1c3450", name="b8f0ff", value="ffffff", head="ffffff",
        focus="70ffc0", font="Titillium Web", weight_name="Regular", weight_value="SemiBold", knob_side="L", fader="H",
        knob=knob_aurora, fader_fn=fader_aurora, toggle_fn=toggle_aurora, seg_fn=seg_aurora, card_fn=card_aurora, bg_fn=bg_aurora)
    add(id="sunburst", tab="SUNBURST", title="70s Sunburst", bg="3a1c0a", card="f4e4c1", name="4a2410", value="2a1204", head="ffe9b8",
        focus="3a1c08", font="Titillium Web", weight_name="SemiBold", weight_value="Bold", knob_side="R", fader="V",
        knob=knob_sun, fader_fn=fader_sun, toggle_fn=toggle_sun, seg_fn=seg_sun, card_fn=card_sun, bg_fn=bg_sun)
    add(id="circuit", tab="CIRCUIT", title="Circuit Board", bg="04100d", card="071c16", name="8cffdc", value="ffffff", head="8cffdc",
        focus="00e6ff", font="Roboto", weight_name="Regular", weight_value="Bold", knob_side="L", fader="H",
        knob=knob_circuit, fader_fn=fader_circuit, toggle_fn=toggle_circuit, seg_fn=seg_circuit, card_fn=card_circuit, bg_fn=bg_circuit)
    add(id="liquid", tab="LIQUID", title="Liquid Gloss", bg="1c0840", card="2e105c", name="ffd0f0", value="ffffff", head="ffffff",
        focus="ffb0e0", font="Titillium Web", weight_name="Regular", weight_value="Bold", knob_side="R", fader="H",
        knob=knob_liquid, fader_fn=fader_liquid, toggle_fn=toggle_liquid, seg_fn=seg_liquid, card_fn=card_liquid, bg_fn=bg_liquid)
    add(id="walnut", tab="WALNUT", title="Walnut Mono Synth", bg="703e1e", card="1c1a1a", name="ece2c4", value="ffffff", head="ffffff",
        focus="ff8c1e", font="Roboto", weight_name="Regular", weight_value="Bold", knob_side="L", fader="V",
        knob=knob_walnut, fader_fn=fader_walnut, toggle_fn=toggle_walnut, seg_fn=seg_walnut, card_fn=card_walnut, bg_fn=bg_walnut)
    add(id="tweed", tab="TWEED", title="Tweed Amp", bg="6a5a3a", card="181512", name="eecd78", value="fff4dc", head="fff4dc",
        focus="ffd070", font="Titillium Web", weight_name="SemiBold", weight_value="Bold", knob_side="R", fader="H",
        knob=knob_tweed, fader_fn=fader_tweed, toggle_fn=toggle_tweed, seg_fn=seg_tweed, card_fn=card_tweed, bg_fn=bg_tweed)
    add(id="pedal", tab="PEDAL", title="Stompbox Enamel", bg="167f42", card="0e1410", name="e1f0e6", value="ffffff", head="ffffff",
        focus="ffffff", font="Roboto", weight_name="Regular", weight_value="Bold", knob_side="L", fader="H",
        knob=knob_pedal, fader_fn=fader_pedal, toggle_fn=toggle_pedal, seg_fn=seg_pedal, card_fn=card_pedal, bg_fn=bg_pedal)
    add(id="tr808", tab="TR808", title="Drum Machine Grey", bg="d6d0c0", card="bab4a4", name="26221c", value="000000", head="26221c",
        focus="e03228", font="Roboto", weight_name="Regular", weight_value="Bold", knob_side="R", fader="V",
        kind_colour={"knob": RED808, "knobbi": ORANGE808, "fader": YELLOW808, "toggle": CREAM808, "radio": RED808},
        knob=knob_tr808, fader_fn=fader_tr808, toggle_fn=toggle_tr808, seg_fn=seg_tr808, card_fn=card_tr808, bg_fn=bg_tr808)
