#!/usr/bin/env python3
"""make_skin.py - draw the AllUIStuff style library and write a hand-written skin (skins/) from it.

WHAT IT MAKES
    Sixteen complete control styles (eight here, eight more in styles_extra.py), each with its own film strips,
    buttons, cards and page background:
        rainbow-dark   dark confetti night, rainbow arcs, light text
        rainbow-light  warm paper, pastel rainbow, dark text
        neon           black, glowing neon tubes
        amber          dark hardware panel, ticks, screws, amber lamps
        candy          pop-art colour blocks, thick black outlines
        crt            green phosphor, LED segments, Roboto
        synthwave      sunset gradient, chrome, grid floor
        blueprint      blue line drawing, white hairlines
        aurora         glass cards over drifting aurora ribbons          (dynamic background)
        sunburst       70s rays and concentric stripes, cream cards      (dynamic background)
        circuit        PCB traces, chips, lit pads                       (dynamic background)
        liquid         glossy gel controls over flowing waves            (dynamic background)
        walnut         Minimoog-like: wood grain, black panel, rockers   (vintage)
        tweed          Fender-like: woven tweed, chickenhead knobs       (vintage)
        pedal          stompbox: hammered green enamel, chrome, LED      (vintage)
        tr808          drum machine: grey panel, colour stripes, steps   (vintage)
    Per style: unipolar knob, bipolar knob, menu knob, fader, toggle, 2/3/4-way segment switch, heading.

HOW IT STAYS SAFE (the MPC rejects a whole TUI.json for one wrong key, and shows a black screen)
    * Every JSON shape comes from the SDK's own gen_ui.py builders (entry, component_definition, knob_overlay_data, ...),
      which also write the duplicate "version" keys the overlays need. Nothing here writes JSON by hand except the
      font object, which has the four keys the MPC needs, in order.
    * At most 6 tabs. The SDK notes that the MPC has six function keys and that tabs beyond the sixth are untested.
    * Text is at least 30 px everywhere. Names, values and captions are measured with the real fonts and the run stops
      if one would not fit its box. Text and card colours must have 4.5:1 contrast.
    * Every picture is drawn at exactly the size it is shown at (the MPC never scales them).
    * Buttons get an invisible hit area over their captions, so the captions do not take the taps.

USAGE (from anywhere; build once first so build/params.json exists)
    python3 tools/make_skin.py                      # mixed: a different style on each page, plus two gallery pages
    python3 tools/make_skin.py --preset dynamic     # aurora/sunburst/circuit/liquid pages (or: vintage, classic)
    python3 tools/make_skin.py --mix walnut,tweed,pedal,tr808 --gallery <8 ids>
    python3 tools/make_skin.py --theme neon         # every page in one style (swap a style in or out)
    python3 tools/make_skin.py --pages main         # only the four synth pages
    python3 tools/make_skin.py --sheet              # also write build/skin-preview/contact-sheet.png
    python3 tools/make_skin.py --list               # the styles
Then build:  python3 <sdk>/tools/build.py <project>   (skins/ is copied as it is; ui.json is then not used)
"""

import argparse
import colorsys
import math
import os
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))   # styles_extra.py lives next to this file


def load_sdk(explicit):
    candidates = [explicit, os.environ.get("MPC_PLUGIN_SDK"), "~/Development/sdks/mpc-plugin-builder-sdk"]
    for c in candidates:
        if not c:
            continue
        tools = Path(c).expanduser() / "tools"
        if (tools / "gen_ui.py").exists():
            sys.path.insert(0, str(tools))
            import gen_ui
            return gen_ui, tools
    sys.exit("make_skin: cannot find the Plugin Builder SDK. Pass --sdk <folder> or set MPC_PLUGIN_SDK.")


# ============================================================================================ constants
TEXT_MIN = 30            # px. Nothing on the touch screen is smaller (the user's stage needs 30).
FRAMES = 96              # film-strip frames for knobs and faders
SS = 3                   # supersampling for smooth drawing
MAX_TABS = 6             # the MPC has six function keys; more tabs are untested (gen_ui.py says so)
SLOT_W, SLOT_H = 278, 107
KNOB = 78                # knob frame size (>= 48 px touch target; the whole slot also takes the touch)
FADER_H = (248, 50)      # horizontal fader frame
FADER_V = (56, 99)       # vertical fader frame
TOGGLE = (84, 68)        # toggle button
SEG_H = 56


# ============================================================================================ colour helpers
def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def argb(h, a=255):
    r, g, b = rgb(h) if isinstance(h, str) else h[:3]
    return "%02x%02x%02x%02x" % (a, r, g, b)


def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def hsv(h, s=1.0, v=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return (int(r * 255), int(g * 255), int(b * 255))


def alpha(c, a):
    return (c[0], c[1], c[2], int(a))


# ============================================================================================ drawing canvas
class Cv:
    """A supersampled RGBA canvas. Coordinates are in output pixels; it is shrunk by SS when finished."""

    def __init__(self, w, h, bg=(0, 0, 0, 0)):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w * SS, h * SS), bg)
        self.d = ImageDraw.Draw(self.im, "RGBA")

    @staticmethod
    def _s(v):
        return v * SS

    def rrect(self, x, y, w, h, r, fill=None, outline=None, width=0):
        self.d.rounded_rectangle([x * SS, y * SS, (x + w) * SS - 1, (y + h) * SS - 1], radius=r * SS, fill=fill,
                                 outline=outline, width=int(width * SS))

    def ellipse(self, cx, cy, r, fill=None, outline=None, width=0):
        self.d.ellipse([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS - 1, (cy + r) * SS - 1], fill=fill,
                       outline=outline, width=int(width * SS))

    def arc(self, cx, cy, r, a0, a1, width, col, cap=True):
        """An arc whose OUTER radius is r, width px thick, from angle a0 to a1 (degrees, clockwise from 3 o'clock)."""
        if a1 <= a0:
            return
        self.d.arc([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS - 1, (cy + r) * SS - 1], a0, a1, fill=col,
                   width=max(1, int(width * SS)))
        if cap:
            mid = r - width / 2.0
            for a in (a0, a1):
                px, py = cx + mid * math.cos(math.radians(a)), cy + mid * math.sin(math.radians(a))
                self.ellipse(px, py, width / 2.0, fill=col)

    def line(self, x0, y0, x1, y1, width, col, cap=True):
        self.d.line([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=col, width=max(1, int(width * SS)))
        if cap:
            for px, py in ((x0, y0), (x1, y1)):
                self.ellipse(px, py, width / 2.0, fill=col)

    def poly(self, pts, fill=None, outline=None):
        self.d.polygon([(x * SS, y * SS) for x, y in pts], fill=fill, outline=outline)

    def layer(self):
        return Cv(self.w, self.h)

    def glow(self, layer, radius, strength=1.0):
        """Blur a drawn layer and add it underneath what is already here."""
        blurred = layer.im.filter(ImageFilter.GaussianBlur(radius * SS))
        if strength != 1.0:
            a = blurred.getchannel("A").point(lambda v: min(255, int(v * strength)))
            blurred.putalpha(a)
        self.im = Image.alpha_composite(blurred, self.im)
        self.d = ImageDraw.Draw(self.im, "RGBA")

    def over(self, layer):
        self.im = Image.alpha_composite(self.im, layer.im)
        self.d = ImageDraw.Draw(self.im, "RGBA")

    def done(self):
        return self.im.resize((self.w, self.h), Image.LANCZOS)


def vertical_gradient(w, h, top, bottom):
    im = Image.new("RGBA", (w, h))
    px = im.load()
    for y in range(h):
        c = mix(top, bottom, y / max(1, h - 1))
        for x in range(w):
            px[x, y] = c + (255,)
    return im


def rounded_mask(w, h, r):
    m = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=r * SS, fill=255)
    return m


def paste_over(cv, layer, mask):
    """Composite a layer onto the canvas through a mask. (Image.paste with a mask would overwrite the card with the
    layer's transparent pixels.)"""
    layer = layer.copy()
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), mask))
    cv.im = Image.alpha_composite(cv.im, layer)
    cv.d = ImageDraw.Draw(cv.im, "RGBA")


def sweep(t, bipolar):
    """Start and end angle of the value arc for a knob at value t (0..1), PIL degrees."""
    end = 135 + 270 * t
    if not bipolar:
        return 135, max(end, 135 + 1.5)
    return (270, end) if end >= 270 else (end, 270)


def rainbow_arc(cv, cx, cy, r, a0, a1, width, sat=1.0, val=1.0, h0=0.0, h1=0.82, cap=True):
    """An arc coloured by its position along the whole 270 degree sweep: red at the start, violet at the end."""
    if a1 <= a0:
        return
    steps = max(2, int((a1 - a0) / 2.5))
    for i in range(steps):
        s0 = a0 + (a1 - a0) * i / steps
        s1 = min(a1, a0 + (a1 - a0) * (i + 1) / steps + 1.2)
        mid = (s0 + s1) / 2
        frac = (mid - 135) / 270.0
        cv.arc(cx, cy, r, s0, s1, width, hsv(h0 + (h1 - h0) * frac, sat, val) + (255,), cap=False)
    if cap:
        for a in (a0, a1):
            frac = (a - 135) / 270.0
            col = hsv(h0 + (h1 - h0) * frac, sat, val) + (255,)
            mid = r - width / 2.0
            cv.ellipse(cx + mid * math.cos(math.radians(a)), cy + mid * math.sin(math.radians(a)), width / 2.0, fill=col)


def pointer(cv, cx, cy, t, r0, r1, width, col):
    a = math.radians(135 + 270 * t)
    cv.line(cx + r0 * math.cos(a), cy + r0 * math.sin(a), cx + r1 * math.cos(a), cy + r1 * math.sin(a), width, col)


def radial_disc(cv, cx, cy, r, inner, outer, highlight=None):
    """A disc shaded from a light spot (upper left) to the edge."""
    size = int(r * 2 * SS)
    disc = Image.new("RGBA", (size, size))
    px = disc.load()
    hx, hy = size * 0.38, size * 0.32
    maxd = size * 0.75
    for y in range(size):
        for x in range(size):
            d = min(1.0, math.hypot(x - hx, y - hy) / maxd)
            px[x, y] = mix(inner, outer, d) + (255,)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
    cv.im.paste(disc, (int((cx - r) * SS), int((cy - r) * SS)), mask)


# ============================================================================================ style: knobs
# Every knob function draws ONE frame: knob(t, bipolar) -> Image(KNOB x KNOB).
def knob_rainbow(t, bi, light=False):
    cv = Cv(KNOB, KNOB)
    c = KNOB / 2.0
    R = c - 2
    track = (222, 215, 236) if light else (52, 47, 92)
    cv.arc(c, c, R, 135, 405, 10, track + (255,))
    a0, a1 = sweep(t, bi)
    if abs(a1 - a0) > 0.1:
        rainbow_arc(cv, c, c, R, a0, a1, 10, sat=0.95, val=0.88 if light else 1.0)
    body = (255, 255, 255) if light else (32, 28, 66)
    edge = (205, 198, 222) if light else (14, 12, 34)
    radial_disc(cv, c, c, R - 14, body, edge)
    cv.ellipse(c, c, R - 14, outline=(150, 140, 175, 255) if light else (92, 84, 150, 255), width=1.5)
    pointer(cv, c, c, t, 6, R - 19, 4, (28, 24, 48, 255) if light else (255, 255, 255, 255))
    if bi:   # a small notch at the top marks the centre
        cv.line(c, 1, c, 7, 2.5, (28, 24, 48, 255) if light else (255, 255, 255, 255), cap=False)
    return cv.done()


def knob_neon(t, bi, col):
    cv = Cv(KNOB, KNOB)
    c = KNOB / 2.0
    R = c - 4
    dim = alpha(col, 60)
    cv.arc(c, c, R, 135, 405, 4, dim, cap=False)
    a0, a1 = sweep(t, bi)
    g = cv.layer()
    g.arc(c, c, R, a0, a1, 6, alpha(col, 255))
    g.ellipse(c, c, R - 13, outline=alpha(col, 255), width=3)
    pointer(g, c, c, t, 5, R - 16, 4, alpha(col, 255))
    cv.glow(g, 4, 1.6)
    cv.ellipse(c, c, R - 13, fill=(4, 5, 10, 255))
    cv.arc(c, c, R, a0, a1, 4, alpha(mix(col, (255, 255, 255), 0.55), 255))
    cv.ellipse(c, c, R - 13, outline=alpha(mix(col, (255, 255, 255), 0.35), 255), width=2)
    pointer(cv, c, c, t, 5, R - 16, 3, (255, 255, 255, 255))
    return cv.done()


def knob_hardware(t, bi):
    cv = Cv(KNOB, KNOB)
    c = KNOB / 2.0
    n = 13
    for i in range(n):
        f = i / (n - 1)
        a = math.radians(135 + 270 * f)
        lit = (f <= t + 0.001) if not bi else ((f >= 0.5 - 0.001 and f <= t + 0.001) or (f <= 0.5 + 0.001 and f >= t - 0.001))
        col = (255, 176, 40, 255) if lit else (92, 74, 48, 255)
        r0, r1 = c - 9, c - 1.5
        w = 3.2 if i in (0, n // 2, n - 1) else 2.4
        cv.line(c + r0 * math.cos(a), c + r0 * math.sin(a), c + r1 * math.cos(a), c + r1 * math.sin(a), w, col, cap=False)
    skirt = c - 12
    radial_disc(cv, c, c, skirt, (74, 68, 62), (14, 12, 10))
    for i in range(24):   # knurling
        a = math.radians(i * 15)
        cv.line(c + (skirt - 5) * math.cos(a), c + (skirt - 5) * math.sin(a), c + (skirt - 1) * math.cos(a),
                c + (skirt - 1) * math.sin(a), 1.4, (120, 112, 102, 255), cap=False)
    radial_disc(cv, c, c, skirt - 7, (58, 52, 46), (16, 14, 12))
    cv.ellipse(c, c, skirt - 7, outline=(150, 140, 126, 255), width=1.2)
    pointer(cv, c, c, t, 3, skirt - 9, 4.2, (255, 244, 220, 255))
    return cv.done()


def knob_candy(t, bi, fill):
    cv = Cv(KNOB, KNOB)
    c = KNOB / 2.0
    R = c - 3
    black = (17, 17, 17, 255)
    cv.ellipse(c + 2, c + 3, R, fill=black)                 # hard offset shadow
    cv.ellipse(c, c, R, fill=(255, 255, 255, 255), outline=black, width=4)
    a0, a1 = sweep(t, bi)
    if a1 - a0 > 0.5:
        w = Image.new("RGBA", (KNOB * SS, KNOB * SS), (0, 0, 0, 0))
        ImageDraw.Draw(w).pieslice([(c - R + 4) * SS, (c - R + 4) * SS, (c + R - 4) * SS, (c + R - 4) * SS], a0, a1,
                                   fill=fill + (255,))
        cv.im = Image.alpha_composite(cv.im, w)
        cv.d = ImageDraw.Draw(cv.im, "RGBA")
        cv.ellipse(c, c, R, outline=black, width=4)
    cv.ellipse(c, c, R * 0.38, fill=(255, 255, 255, 255), outline=black, width=3.5)
    pointer(cv, c, c, t, R * 0.38, R - 5, 5.5, black)
    return cv.done()


def knob_led(t, bi):
    cv = Cv(KNOB, KNOB)
    c = KNOB / 2.0
    n = 21
    on = (108, 255, 143, 255)
    off = (14, 56, 28, 255)
    for i in range(n):
        f = i / (n - 1)
        a = 135 + 270 * f
        lit = (f <= t + 0.001) if not bi else ((0.5 - 0.001 <= f <= t + 0.001) or (t - 0.001 <= f <= 0.5 + 0.001))
        r = c - 3
        cv.arc(c, c, r, a - 5.2, a + 5.2, 9, on if lit else off, cap=False)
    cv.ellipse(c, c, c - 16, fill=(3, 16, 8, 255), outline=(60, 160, 90, 255), width=1.5)
    pointer(cv, c, c, t, 4, c - 22, 3, on)
    return cv.done()


def knob_synth(t, bi):
    cv = Cv(KNOB, KNOB)
    c = KNOB / 2.0
    R = c - 2
    cv.arc(c, c, R, 135, 405, 9, (58, 24, 92, 255))
    a0, a1 = sweep(t, bi)
    if a1 - a0 > 0.1:
        g = cv.layer()
        rainbow_arc(g, c, c, R, a0, a1, 9, sat=0.85, val=1.0, h0=0.11, h1=0.83)
        cv.glow(g, 3, 1.0)
        rainbow_arc(cv, c, c, R, a0, a1, 9, sat=0.8, val=1.0, h0=0.11, h1=0.83)
    radial_disc(cv, c, c, R - 13, (214, 190, 245), (44, 18, 84))
    cv.ellipse(c, c, R - 13, outline=(255, 214, 120, 255), width=2)
    pointer(cv, c, c, t, 5, R - 18, 4.5, (255, 230, 90, 255))
    return cv.done()


def knob_blueprint(t, bi):
    cv = Cv(KNOB, KNOB)
    c = KNOB / 2.0
    R = c - 3
    white = (236, 247, 255, 255)
    cyan = (120, 214, 255, 255)
    cv.arc(c, c, R, 135, 405, 2, alpha(cyan, 150), cap=False)
    for i in range(0, 28):   # fine ruler ticks
        a = math.radians(135 + 270 * i / 27.0)
        long = i % 9 == 0
        cv.line(c + (R - (8 if long else 4)) * math.cos(a), c + (R - (8 if long else 4)) * math.sin(a),
                c + R * math.cos(a), c + R * math.sin(a), 1.6, white if long else alpha(cyan, 190), cap=False)
    a0, a1 = sweep(t, bi)
    cv.arc(c, c, R - 11, a0, a1, 5, white, cap=False)
    cv.ellipse(c, c, R - 20, outline=white, width=2)
    pointer(cv, c, c, t, 0, R - 11, 2.4, white)
    cv.ellipse(c, c, 3, fill=white)
    return cv.done()


# ============================================================================================ style: faders
# fader(t, w, h) draws a HORIZONTAL fader (value grows to the right); vertical variants are the same drawing rotated.
def fader_rainbow(t, w, h, light=False):
    cv = Cv(w, h)
    cy = h / 2.0
    pad = 17
    th = 16
    track = (222, 215, 236, 255) if light else (52, 47, 92, 255)
    cv.rrect(pad - 6, cy - th / 2, w - 2 * pad + 12, th, th / 2, fill=track)
    x1 = pad + (w - 2 * pad) * t
    if x1 > pad + 1:
        grad = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        px = ImageDraw.Draw(grad)
        for x in range(int((pad - 6) * SS), int(x1 * SS)):
            col = hsv(0.82 * (x / SS - pad + 6) / max(1, w - 2 * pad + 12), 0.95, 0.9 if light else 1.0) + (255,)
            px.line([x, 0, x, h * SS], fill=col)
        mask = Image.new("L", (w * SS, h * SS), 0)
        ImageDraw.Draw(mask).rounded_rectangle([(pad - 6) * SS, (cy - th / 2) * SS, x1 * SS, (cy + th / 2) * SS],
                                               radius=th / 2 * SS, fill=255)
        cv.im.paste(grad, (0, 0), mask)
    cap = (255, 255, 255, 255) if not light else (28, 24, 48, 255)
    cv.ellipse(x1, cy, 16, fill=cap, outline=(20, 18, 40, 255) if not light else (255, 255, 255, 255), width=3)
    cv.ellipse(x1, cy, 6, fill=hsv(0.82 * t, 0.9, 1.0) + (255,))
    return cv.done()


def fader_neon(t, w, h, col):
    cv = Cv(w, h)
    cy = h / 2.0
    pad = 16
    x1 = pad + (w - 2 * pad) * t
    cv.line(pad, cy, w - pad, cy, 3, alpha(col, 70))
    g = cv.layer()
    g.line(pad, cy, x1, cy, 6, alpha(col, 255))
    g.ellipse(x1, cy, 13, outline=alpha(col, 255), width=4)
    cv.glow(g, 4, 1.7)
    cv.line(pad, cy, x1, cy, 3.5, alpha(mix(col, (255, 255, 255), 0.5), 255))
    cv.ellipse(x1, cy, 13, fill=(4, 5, 10, 255), outline=alpha(mix(col, (255, 255, 255), 0.4), 255), width=3)
    cv.ellipse(x1, cy, 4, fill=(255, 255, 255, 255))
    return cv.done()


def fader_hardware(t, w, h):
    cv = Cv(w, h)
    cy = h / 2.0
    pad = 20
    n = 11
    for i in range(n):
        x = pad + (w - 2 * pad) * i / (n - 1)
        big = i in (0, n // 2, n - 1)
        cv.line(x, 2 if big else 5, x, 9 if big else 8, 2, (255, 176, 40, 255) if x <= pad + (w - 2 * pad) * t + 1 else (110, 88, 56, 255), cap=False)
    cv.rrect(pad - 8, cy - 5, w - 2 * pad + 16, 10, 5, fill=(8, 6, 5, 255), outline=(98, 84, 66, 255), width=1.5)
    x1 = pad + (w - 2 * pad) * t
    cv.rrect(pad - 8, cy - 2.5, x1 - pad + 8, 5, 2.5, fill=(255, 176, 40, 255))
    cv.rrect(x1 - 15, cy - 20, 30, 40, 5, fill=(34, 30, 27, 255), outline=(150, 138, 120, 255), width=2)
    cv.rrect(x1 - 12, cy - 17, 24, 8, 3, fill=(74, 68, 62, 255))
    cv.line(x1, cy - 17, x1, cy + 17, 3.2, (255, 244, 220, 255), cap=False)
    return cv.done()


def fader_candy(t, w, h, fill):
    cv = Cv(w, h)
    cy = h / 2.0
    pad = 20
    black = (17, 17, 17, 255)
    th = 24
    cv.rrect(pad - 8 + 2, cy - th / 2 + 3, w - 2 * pad + 16, th, th / 2, fill=black)
    cv.rrect(pad - 8, cy - th / 2, w - 2 * pad + 16, th, th / 2, fill=(255, 255, 255, 255), outline=black, width=4)
    x1 = pad + (w - 2 * pad) * t
    if x1 > pad:
        cv.rrect(pad - 4, cy - th / 2 + 4, x1 - pad + 4, th - 8, (th - 8) / 2, fill=fill + (255,))
    cv.rrect(x1 - 16 + 2, cy - 20 + 3, 32, 40, 8, fill=black)
    cv.rrect(x1 - 16, cy - 20, 32, 40, 8, fill=(255, 255, 255, 255), outline=black, width=4)
    cv.line(x1 - 6, cy - 8, x1 + 6, cy - 8, 3, black, cap=False)
    cv.line(x1 - 6, cy + 8, x1 + 6, cy + 8, 3, black, cap=False)
    return cv.done()


def fader_led(t, w, h):
    cv = Cv(w, h)
    cy = h / 2.0
    n = 26
    gap = 3
    pad = 8
    bw = (w - 2 * pad - gap * (n - 1)) / n
    for i in range(n):
        x = pad + i * (bw + gap)
        lit = (i + 0.5) / n <= t + 0.5 / n - 0.001
        cv.rrect(x, cy - 15, bw, 30, 1.5, fill=(108, 255, 143, 255) if lit else (12, 50, 26, 255))
    cv.rrect(2, 2, w - 4, h - 4, 3, outline=(60, 160, 90, 255), width=1.5)
    return cv.done()


def fader_synth(t, w, h):
    cv = Cv(w, h)
    cy = h / 2.0
    pad = 18
    cv.rrect(pad - 8, cy - 8, w - 2 * pad + 16, 16, 8, fill=(58, 24, 92, 255))
    x1 = pad + (w - 2 * pad) * t
    if x1 > pad:
        grad = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        dr = ImageDraw.Draw(grad)
        for x in range(int((pad - 8) * SS), int(x1 * SS)):
            f = (x / SS - pad + 8) / max(1, w - 2 * pad + 16)
            dr.line([x, 0, x, h * SS], fill=mix((255, 214, 80), (255, 60, 170), min(1, f * 1.4)) + (255,))
        mask = Image.new("L", (w * SS, h * SS), 0)
        ImageDraw.Draw(mask).rounded_rectangle([(pad - 8) * SS, (cy - 8) * SS, x1 * SS, (cy + 8) * SS], radius=8 * SS, fill=255)
        g = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        g.paste(grad, (0, 0), mask)
        glow = g.filter(ImageFilter.GaussianBlur(4 * SS))
        cv.im = Image.alpha_composite(glow, cv.im)
        cv.im = Image.alpha_composite(cv.im, g)
        cv.d = ImageDraw.Draw(cv.im, "RGBA")
    radial_disc(cv, x1, cy, 17, (255, 255, 255), (150, 120, 200))
    cv.ellipse(x1, cy, 17, outline=(255, 214, 120, 255), width=2.5)
    cv.ellipse(x1, cy, 5, fill=(255, 60, 170, 255))
    return cv.done()


def fader_blueprint(t, w, h):
    cv = Cv(w, h)
    cy = h / 2.0 + 4
    pad = 16
    white = (236, 247, 255, 255)
    cyan = (120, 214, 255, 255)
    cv.line(pad, cy, w - pad, cy, 2, alpha(cyan, 200), cap=False)
    n = 21
    for i in range(n):
        x = pad + (w - 2 * pad) * i / (n - 1)
        long = i % 5 == 0
        cv.line(x, cy - (13 if long else 7), x, cy, 1.8, white if long else alpha(cyan, 200), cap=False)
    x1 = pad + (w - 2 * pad) * t
    cv.line(pad, cy, x1, cy, 5, white, cap=False)
    cv.poly([(x1 - 11, cy + 20), (x1 + 11, cy + 20), (x1, cy + 4)], fill=white)
    cv.line(x1, cy - 20, x1, cy + 4, 2.4, white, cap=False)
    return cv.done()


# ============================================================================================ style: buttons
def toggle_img(kind, on, col):
    """A toggle drawn into the whole 84 x 68 button, so the whole picture is the tap area."""
    w, h = TOGGLE
    cv = Cv(w, h)
    cx, cy = w / 2.0, h / 2.0
    if kind == "pill":
        pw, ph = 76, 40
        x, y = cx - pw / 2, cy - ph / 2
        if on:
            if col == "rainbow":
                grad = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
                dr = ImageDraw.Draw(grad)
                for px_ in range(int(x * SS), int((x + pw) * SS)):
                    dr.line([px_, 0, px_, h * SS], fill=hsv(0.82 * (px_ / SS - x) / pw, 0.95, 1.0) + (255,))
                mask = rounded_mask(w, h, 0)
                m = Image.new("L", (w * SS, h * SS), 0)
                ImageDraw.Draw(m).rounded_rectangle([x * SS, y * SS, (x + pw) * SS, (y + ph) * SS], radius=ph / 2 * SS, fill=255)
                cv.im.paste(grad, (0, 0), m)
            else:
                cv.rrect(x, y, pw, ph, ph / 2, fill=col + (255,))
            cv.ellipse(x + pw - ph / 2, cy, 15, fill=(255, 255, 255, 255), outline=(20, 18, 40, 255), width=2.5)
        else:
            cv.rrect(x, y, pw, ph, ph / 2, fill=(52, 47, 92, 255) if col != "light" else (214, 207, 228, 255),
                     outline=(110, 102, 160, 255), width=2)
            cv.ellipse(x + ph / 2, cy, 15, fill=(170, 164, 200, 255), outline=(20, 18, 40, 255), width=2.5)
    elif kind == "pill-light":
        pw, ph = 76, 40
        x, y = cx - pw / 2, cy - ph / 2
        if on:
            grad = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
            dr = ImageDraw.Draw(grad)
            for px_ in range(int(x * SS), int((x + pw) * SS)):
                dr.line([px_, 0, px_, h * SS], fill=hsv(0.82 * (px_ / SS - x) / pw, 0.85, 0.92) + (255,))
            m = Image.new("L", (w * SS, h * SS), 0)
            ImageDraw.Draw(m).rounded_rectangle([x * SS, y * SS, (x + pw) * SS, (y + ph) * SS], radius=ph / 2 * SS, fill=255)
            cv.im.paste(grad, (0, 0), m)
            cv.ellipse(x + pw - ph / 2, cy, 15, fill=(255, 255, 255, 255), outline=(28, 24, 48, 255), width=3)
        else:
            cv.rrect(x, y, pw, ph, ph / 2, fill=(226, 220, 236, 255), outline=(120, 112, 140, 255), width=2.5)
            cv.ellipse(x + ph / 2, cy, 15, fill=(255, 255, 255, 255), outline=(60, 54, 84, 255), width=3)
    elif kind == "neon":
        pw, ph = 76, 40
        x, y = cx - pw / 2, cy - ph / 2
        if on:
            g = cv.layer()
            g.rrect(x, y, pw, ph, ph / 2, outline=alpha(col, 255), width=4)
            g.ellipse(x + pw - ph / 2, cy, 12, fill=alpha(col, 255))
            cv.glow(g, 4, 1.7)
            cv.rrect(x, y, pw, ph, ph / 2, fill=(4, 5, 10, 255), outline=alpha(mix(col, (255, 255, 255), 0.5), 255), width=3)
            cv.ellipse(x + pw - ph / 2, cy, 12, fill=(255, 255, 255, 255))
        else:
            cv.rrect(x, y, pw, ph, ph / 2, outline=alpha(col, 110), width=3)
            cv.ellipse(x + ph / 2, cy, 12, outline=alpha(col, 110), width=3)
    elif kind == "rocker":
        cv.rrect(6, 6, w - 12, h - 12, 9, fill=(26, 23, 20, 255), outline=(150, 138, 120, 255), width=2)
        lit = (255, 176, 40, 255) if on else (84, 66, 42, 255)
        cv.rrect(14, 14, w - 28, h - 28, 6, fill=(60, 55, 50, 255))
        if on:
            cv.poly([(16, h - 16), (w - 16, h - 16), (w - 22, 24), (22, 24)], fill=(88, 82, 74, 255))
            cv.line(26, 30, w - 26, 30, 3, (255, 244, 220, 255), cap=False)
        else:
            cv.poly([(22, h - 24), (w - 22, h - 24), (w - 16, 16), (16, 16)], fill=(36, 32, 29, 255))
            cv.line(26, h - 30, w - 26, h - 30, 3, (120, 110, 98, 255), cap=False)
        cv.ellipse(w - 16, 14, 5, fill=lit)
        if on:
            g = cv.layer()
            g.ellipse(w - 16, 14, 6, fill=(255, 176, 40, 255))
            cv.glow(g, 4, 1.4)
    elif kind == "key":   # candy: a chunky square key
        black = (17, 17, 17, 255)
        cv.rrect(10 + 3, 8 + 4, w - 20, h - 16, 10, fill=black)
        cv.rrect(10, 8 + (4 if on else 0), w - 20, h - 16 - (0 if on else 4), 10,
                 fill=col + (255,) if on else (255, 255, 255, 255), outline=black, width=4)
        mark = black
        if on:
            cv.line(cx - 12, cy + 6, cx - 3, cy + 15, 5, mark)
            cv.line(cx - 3, cy + 15, cx + 14, cy - 4, 5, mark)
        else:
            cv.line(cx - 10, cy - 2, cx + 10, cy - 2, 5, mark)
    elif kind == "bracket":   # crt
        green = (108, 255, 143, 255)
        dim = (30, 96, 52, 255)
        cv.rrect(6, 8, w - 12, h - 16, 3, fill=(8, 40, 20, 255) if on else (2, 12, 6, 255), outline=green if on else dim, width=2.5)
        if on:
            cv.rrect(cx - 4, cy - 14, 28, 28, 2, fill=green)
            cv.line(cx - 28, cy, cx - 12, cy, 4, green, cap=False)
        else:
            cv.rrect(cx - 30, cy - 14, 28, 28, 2, outline=dim, width=3)
    elif kind == "gradient":   # synthwave
        pw, ph = 76, 40
        x, y = cx - pw / 2, cy - ph / 2
        if on:
            grad = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
            dr = ImageDraw.Draw(grad)
            for px_ in range(int(x * SS), int((x + pw) * SS)):
                dr.line([px_, 0, px_, h * SS], fill=mix((255, 214, 80), (255, 60, 170), (px_ / SS - x) / pw) + (255,))
            m = Image.new("L", (w * SS, h * SS), 0)
            ImageDraw.Draw(m).rounded_rectangle([x * SS, y * SS, (x + pw) * SS, (y + ph) * SS], radius=ph / 2 * SS, fill=255)
            g = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
            g.paste(grad, (0, 0), m)
            glow = g.filter(ImageFilter.GaussianBlur(4 * SS))
            cv.im = Image.alpha_composite(glow, cv.im)
            cv.im = Image.alpha_composite(cv.im, g)
            cv.d = ImageDraw.Draw(cv.im, "RGBA")
            radial_disc(cv, x + pw - ph / 2, cy, 15, (255, 255, 255), (170, 140, 210))
        else:
            cv.rrect(x, y, pw, ph, ph / 2, fill=(58, 24, 92, 255), outline=(140, 90, 190, 255), width=2)
            radial_disc(cv, x + ph / 2, cy, 15, (210, 190, 240), (110, 80, 160))
    elif kind == "schematic":   # blueprint: a switch symbol
        white = (236, 247, 255, 255)
        cyan = (120, 214, 255, 255)
        cv.ellipse(14, cy + 8, 5, outline=white, width=2.5)
        cv.ellipse(w - 14, cy + 8, 5, outline=white, width=2.5)
        cv.line(2, cy + 8, 9, cy + 8, 2.5, white, cap=False)
        cv.line(w - 9, cy + 8, w - 2, cy + 8, 2.5, white, cap=False)
        if on:
            cv.line(18, cy + 6, w - 18, cy + 6, 3.5, white)
            cv.rrect(4, 4, w - 8, h - 8, 4, outline=alpha(cyan, 255), width=2)
        else:
            cv.line(18, cy + 5, w - 22, cy - 18, 3.5, alpha(cyan, 220))
            cv.rrect(4, 4, w - 8, h - 8, 4, outline=alpha(cyan, 90), width=2)
    return cv.done()


def seg_img(kind, on, n, w, col):
    h = SEG_H
    cv = Cv(w, h)
    if kind == "rainbow-glow":   # dark rainbow: dark block, rainbow outline when on
        if on:
            g = cv.layer()
            g.rrect(3, 3, w - 6, h - 6, 12, outline=hsv(0.12 + 0.15 * n, 1, 1) + (255,), width=4)
            cv.glow(g, 3, 1.4)
            rb = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
            dr = ImageDraw.Draw(rb)
            for x in range(w * SS):
                dr.line([x, 0, x, h * SS], fill=hsv(0.82 * x / (w * SS), 0.95, 1.0) + (255,))
            m = Image.new("L", (w * SS, h * SS), 0)
            md = ImageDraw.Draw(m)
            md.rounded_rectangle([2 * SS, 2 * SS, (w - 2) * SS, (h - 2) * SS], radius=12 * SS, fill=255)
            md.rounded_rectangle([6 * SS, 6 * SS, (w - 6) * SS, (h - 6) * SS], radius=9 * SS, fill=0)
            cv.im.paste(rb, (0, 0), m)
            cv.rrect(6, 6, w - 12, h - 12, 9, fill=(62, 56, 120, 255))
        else:
            cv.rrect(2, 2, w - 4, h - 4, 12, fill=(30, 27, 62, 255), outline=(78, 72, 130, 255), width=2)
    elif kind == "pastel":   # light rainbow: pastel fill when on
        if on:
            rb = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
            dr = ImageDraw.Draw(rb)
            for x in range(w * SS):
                dr.line([x, 0, x, h * SS], fill=hsv(0.82 * x / (w * SS), 0.42, 1.0) + (255,))
            m = rounded_mask(w, h, 12)
            cv.im.paste(rb, (0, 0), m)
            cv.rrect(2, 2, w - 4, h - 4, 12, outline=(28, 24, 48, 255), width=3.5)
        else:
            cv.rrect(2, 2, w - 4, h - 4, 12, fill=(255, 255, 255, 255), outline=(150, 142, 170, 255), width=2.5)
    elif kind == "neon":
        if on:
            g = cv.layer()
            g.rrect(4, 4, w - 8, h - 8, 10, outline=alpha(col, 255), width=4)
            cv.glow(g, 3, 1.7)
            cv.rrect(4, 4, w - 8, h - 8, 10, fill=alpha(col, 70), outline=alpha(mix(col, (255, 255, 255), 0.5), 255), width=3)
        else:
            cv.rrect(4, 4, w - 8, h - 8, 10, outline=alpha(col, 100), width=2.5)
    elif kind == "pushbutton":   # amber
        cv.rrect(2, 4, w - 4, h - 6, 7, fill=(46, 41, 36, 255) if not on else (74, 60, 40, 255),
                 outline=(150, 138, 120, 255), width=2)
        cv.rrect(7, 9, w - 14, h - 16, 4, fill=(30, 27, 24, 255) if not on else (58, 46, 28, 255))
        led_w = min(w - 24, 34)
        if on:
            g = cv.layer()
            g.rrect((w - led_w) / 2, 5, led_w, 5, 2, fill=(255, 176, 40, 255))
            cv.glow(g, 3, 1.6)
        cv.rrect((w - led_w) / 2, 5, led_w, 5, 2, fill=(255, 190, 70, 255) if on else (80, 64, 40, 255))
    elif kind == "flat":   # candy
        black = (17, 17, 17, 255)
        cv.rrect(5, 6, w - 7, h - 8, 10, fill=black)
        cv.rrect(2, 2 + (3 if on else 0), w - 7, h - 8, 10, fill=col + (255,) if on else (255, 255, 255, 255), outline=black, width=4)
    elif kind == "bracket":   # crt
        green = (108, 255, 143, 255)
        cv.rrect(2, 2, w - 4, h - 4, 3, fill=(14, 82, 40, 255) if on else (2, 12, 6, 255),
                 outline=green if on else (30, 96, 52, 255), width=2.5 if on else 2)
    elif kind == "gradient":   # synthwave
        if on:
            rb = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
            dr = ImageDraw.Draw(rb)
            for y in range(h * SS):
                dr.line([0, y, w * SS, y], fill=mix((255, 120, 60), (200, 40, 170), y / (h * SS)) + (255,))
            m = rounded_mask(w, h, 12)
            g = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
            g.paste(rb, (0, 0), m)
            cv.im = Image.alpha_composite(cv.im, g)
            cv.d = ImageDraw.Draw(cv.im, "RGBA")
            cv.rrect(2, 2, w - 4, h - 4, 12, outline=(255, 230, 120, 255), width=2.5)
        else:
            cv.rrect(2, 2, w - 4, h - 4, 12, fill=(44, 18, 74, 255), outline=(140, 90, 190, 255), width=2)
    elif kind == "hatch":   # blueprint
        white = (236, 247, 255, 255)
        cyan = (120, 214, 255, 255)
        if on:
            cv.rrect(3, 3, w - 6, h - 6, 4, fill=(24, 84, 160, 255), outline=white, width=3)
            for x in range(-h, w, 9):
                cv.line(max(4, x), h - 4 if x >= 4 else h - 4 - (4 - x), min(w - 4, x + h - 8), 4 if x + h - 8 <= w - 4 else 4 + (x + h - 8 - (w - 4)), 1.2, alpha(cyan, 120), cap=False)
        else:
            cv.rrect(3, 3, w - 6, h - 6, 4, outline=alpha(cyan, 200), width=2)
    return cv.done()


# ============================================================================================ cards and backgrounds
def card_img(style, kind):
    """The 278 x 107 panel behind one control, drawn per style and per control kind."""
    if style.get("card_fn"):
        return style["card_fn"](style, kind)
    w, h = SLOT_W, SLOT_H
    cv = Cv(w, h)
    sid = style["id"]
    acc = style["kind_colour"][kind]
    if sid == "rainbow-dark":
        cv.rrect(2, 2, w - 4, h - 4, 18, fill=(28, 25, 54, 255))
        m = Image.new("L", (w * SS, h * SS), 0)
        ImageDraw.Draw(m).rounded_rectangle([2 * SS, 2 * SS, (w - 2) * SS, (h - 2) * SS], radius=18 * SS, fill=255)
        bar = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        dr = ImageDraw.Draw(bar)
        for x in range(w * SS):
            dr.line([x, 2 * SS, x, 7 * SS], fill=hsv(0.85 * x / (w * SS), 0.95, 1.0) + (255,))
        paste_over(cv, bar, m)
        cv.rrect(2, 2, w - 4, h - 4, 18, outline=(64, 58, 118, 255), width=1.5)
    elif sid == "rainbow-light":
        sh = cv.layer()
        sh.rrect(4, 7, w - 8, h - 9, 18, fill=(70, 50, 120, 90))
        cv.glow(sh, 4, 1.0)
        cv.rrect(2, 2, w - 5, h - 6, 18, fill=(255, 255, 255, 255), outline=(206, 198, 224, 255), width=1.5)
        m = Image.new("L", (w * SS, h * SS), 0)
        ImageDraw.Draw(m).rounded_rectangle([2 * SS, 2 * SS, (w - 3) * SS, (h - 4) * SS], radius=18 * SS, fill=255)
        bar = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        dr = ImageDraw.Draw(bar)
        for x in range(w * SS):
            dr.line([x, (h - 11) * SS, x, (h - 4) * SS], fill=hsv(0.85 * x / (w * SS), 0.8, 0.95) + (255,))
        paste_over(cv, bar, m)
    elif sid == "neon":
        g = cv.layer()
        g.rrect(4, 4, w - 8, h - 8, 16, outline=alpha(acc, 255), width=3)
        cv.glow(g, 4, 1.5)
        cv.rrect(4, 4, w - 8, h - 8, 16, fill=(5, 6, 12, 255), outline=alpha(mix(acc, (255, 255, 255), 0.45), 255), width=2)
    elif sid == "amber":
        panel = vertical_gradient(w, h, (50, 44, 38), (34, 29, 25))
        m = rounded_mask(w, h, 10)
        cv.im.paste(panel.resize((w * SS, h * SS)), (0, 0), m.point(lambda v: v))
        cv.rrect(1, 1, w - 2, h - 2, 10, outline=(110, 98, 84, 255), width=2)
        cv.rrect(3, 3, w - 6, h - 6, 8, outline=(18, 15, 12, 255), width=1.5)
        for sx, sy in ((9, 9), (w - 9, 9), (9, h - 9), (w - 9, h - 9)):
            cv.ellipse(sx, sy, 4.2, fill=(110, 102, 92, 255), outline=(18, 15, 12, 255), width=1)
            cv.line(sx - 2.4, sy - 2.4, sx + 2.4, sy + 2.4, 1.2, (30, 26, 22, 255), cap=False)
    elif sid == "candy":
        black = (17, 17, 17, 255)
        cv.rrect(7, 8, w - 9, h - 10, 14, fill=black)
        cv.rrect(2, 2, w - 9, h - 10, 14, fill=acc + (255,), outline=black, width=4)
    elif sid == "crt":
        green = (108, 255, 143, 255)
        cv.rrect(2, 2, w - 4, h - 4, 4, fill=(3, 18, 9, 255), outline=(40, 120, 66, 255), width=1.5)
        for x0, y0, dx, dy in ((2, 2, 1, 1), (w - 3, 2, -1, 1), (2, h - 3, 1, -1), (w - 3, h - 3, -1, -1)):
            cv.line(x0, y0, x0 + 14 * dx, y0, 3, green, cap=False)
            cv.line(x0, y0, x0, y0 + 14 * dy, 3, green, cap=False)
    elif sid == "synthwave":
        m = rounded_mask(w, h, 18)
        panel = vertical_gradient(w, h, (62, 22, 104), (30, 12, 64))
        cv.im.paste(panel.resize((w * SS, h * SS)), (0, 0), m)
        edge = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        ImageDraw.Draw(edge).rounded_rectangle([2 * SS, 2 * SS, (w - 3) * SS, (h - 3) * SS], radius=18 * SS,
                                               outline=(255, 90, 170, 255), width=3 * SS)
        g = edge.filter(ImageFilter.GaussianBlur(3 * SS))
        cv.im = Image.alpha_composite(cv.im, g)
        cv.im = Image.alpha_composite(cv.im, edge)
        cv.d = ImageDraw.Draw(cv.im, "RGBA")
        cv.line(22, 2, w - 22, 2, 3, (255, 214, 90, 255), cap=False)
    elif sid == "blueprint":
        white = (236, 247, 255, 255)
        cv.rrect(2, 2, w - 4, h - 4, 3, fill=(14, 66, 136, 255), outline=alpha((120, 214, 255), 230), width=1.5)
        for x0, y0, dx, dy in ((2, 2, 1, 1), (w - 3, 2, -1, 1), (2, h - 3, 1, -1), (w - 3, h - 3, -1, -1)):
            cv.line(x0 - dx, y0, x0 + 16 * dx, y0, 3, white, cap=False)
            cv.line(x0, y0 - dy, x0, y0 + 16 * dy, 3, white, cap=False)
    return cv.done()


def background_img(style, w=1280, h=628):
    """The page background (opaque). Each style has its own. Shapes are drawn on transparent layers and composited,
    because PIL overwrites (does not blend) translucent colours drawn straight onto an RGBA picture."""
    if style.get("bg_fn"):
        return style["bg_fn"](style, w, h)
    import random
    rnd = random.Random(sum(map(ord, style["id"])))
    sid = style["id"]
    base = rgb(style["bg"])
    state = {"im": Image.new("RGBA", (w, h), base + (255,))}

    def paint(fn, blur=0):
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        fn(ImageDraw.Draw(layer))
        if blur:
            layer = layer.filter(ImageFilter.GaussianBlur(blur))
        state["im"] = Image.alpha_composite(state["im"], layer)

    if sid == "rainbow-dark":
        def blobs(d):
            for _ in range(12):
                x, y, r = rnd.randint(0, w), rnd.randint(0, h), rnd.randint(120, 240)
                d.ellipse([x - r, y - r, x + r, y + r], fill=hsv(rnd.random(), 0.85, 0.9) + (46,))
        paint(blobs, 70)

        def confetti(d):
            for _ in range(120):
                x, y = rnd.randint(0, w), rnd.randint(0, h)
                s_ = rnd.choice((3, 4, 5, 6))
                col = hsv(rnd.random(), 0.8, 1.0) + (rnd.randint(90, 170),)
                if rnd.random() < 0.5:
                    d.ellipse([x, y, x + s_, y + s_], fill=col)
                else:
                    d.rectangle([x, y, x + s_ + 2, y + 2], fill=col)
        paint(confetti)
    elif sid == "rainbow-light":
        hues = (0.0, 0.08, 0.16, 0.33, 0.55, 0.72, 0.84)

        def arches(d):
            for i, hue in enumerate(hues):
                r = 520 - i * 34
                d.pieslice([w - r + 60, h - r + 120, w + r + 60, h + r + 120], 180, 270, fill=hsv(hue, 0.28, 1.0) + (200,))
            for i, hue in enumerate(hues):
                r = 360 - i * 24
                d.pieslice([-r - 40, -r - 90, r - 40, r - 90], 0, 90, fill=hsv(hue, 0.25, 1.0) + (180,))
            for _ in range(60):
                x, y = rnd.randint(0, w), rnd.randint(0, h)
                d.ellipse([x, y, x + 5, y + 5], fill=hsv(rnd.random(), 0.35, 1.0) + (200,))
        paint(arches)
    elif sid == "neon":
        def grid(d):
            for x in range(0, w, 64):
                d.line([x, 0, x, h], fill=(0, 240, 255, 16), width=1)
            for y in range(0, h, 64):
                d.line([0, y, w, y], fill=(255, 43, 214, 16), width=1)
        paint(grid)
        paint(lambda d: (d.ellipse([-200, h - 150, 420, h + 250], fill=(255, 43, 214, 70)),
                         d.ellipse([w - 460, -250, w + 160, 150], fill=(0, 240, 255, 60))), 90)
    elif sid == "amber":
        def brushed(d):
            for y in range(h):
                v = 20 + int(5 * math.sin(y * 0.9)) + rnd.randint(-2, 2)
                d.line([0, y, w, y], fill=(v + 4, v, v - 4, 255))
            for _ in range(900):
                x, y = rnd.randint(0, w), rnd.randint(0, h)
                v = rnd.randint(30, 52)
                d.line([x, y, x + rnd.randint(30, 160), y], fill=(v + 6, v, v - 6, 70))
        paint(brushed)
        paint(lambda d: d.ellipse([w // 2 - 500, h - 80, w // 2 + 500, h + 220], fill=(255, 140, 20, 60)), 70)
    elif sid == "candy":
        cols = [(255, 217, 61), (255, 110, 180), (61, 219, 255), (168, 255, 61), (255, 159, 61)]

        def shapes(d):
            for _ in range(46):
                x, y = rnd.randint(0, w), rnd.randint(0, h)
                s_ = rnd.randint(22, 56)
                c = rnd.choice(cols) + (120,)
                k = rnd.random()
                if k < 0.34:
                    d.ellipse([x, y, x + s_, y + s_], outline=c, width=5)
                elif k < 0.67:
                    d.polygon([(x, y + s_), (x + s_ // 2, y), (x + s_, y + s_)], outline=c, width=5)
                else:
                    d.line([(x + i * 6, y + (8 if (i % 2) else 0)) for i in range(8)], fill=c, width=5)
        paint(shapes)
    elif sid == "crt":
        paint(lambda d: d.ellipse([-120, -120, w + 120, h + 120], fill=(30, 140, 70, 60)), 120)
        paint(lambda d: [d.line([0, y, w, y], fill=(0, 0, 0, 90), width=1) for y in range(0, h, 4)])
        vig = Image.new("L", (w, h), 0)
        ImageDraw.Draw(vig).ellipse([-w * 0.2, -h * 0.5, w * 1.2, h * 1.5], fill=255)
        vig = vig.filter(ImageFilter.GaussianBlur(110))
        state["im"] = Image.composite(state["im"], Image.new("RGBA", (w, h), (0, 0, 0, 255)), vig)
    elif sid == "synthwave":
        def sky(d):
            for y in range(h):
                d.line([0, y, w, y], fill=mix((22, 8, 58), (120, 24, 120), min(1, y / h * 1.25)) + (255,))
        paint(sky)
        cx, cy = w // 2, int(h * 0.50)

        def sun(d):
            for y in range(cy - 150, cy + 150):
                f = (y - (cy - 150)) / 300.0
                half = math.sqrt(max(0, 150 ** 2 - (y - cy) ** 2))
                if not (f > 0.42 and ((y - cy) % 22) < (f - 0.35) * 22):
                    d.line([cx - half, y, cx + half, y], fill=mix((255, 226, 90), (255, 60, 150), f) + (200,))
        paint(sun)
        horizon = int(h * 0.78)

        def floor(d):
            d.rectangle([0, horizon, w, h], fill=(26, 8, 56, 255))
            for i in range(-14, 15):
                d.line([cx + i * 20, horizon, cx + i * 150, h], fill=(255, 90, 200, 120), width=2)
            for k in range(1, 8):
                y = horizon + int((k / 8.0) ** 2 * (h - horizon))
                d.line([0, y, w, y], fill=(255, 90, 200, 120), width=2)
        paint(floor)
    elif sid == "blueprint":
        def grid(d):
            for x in range(0, w, 32):
                d.line([x, 0, x, h], fill=(255, 255, 255, 28 if x % 128 else 62), width=1)
            for y in range(0, h, 32):
                d.line([0, y, w, y], fill=(255, 255, 255, 28 if y % 128 else 62), width=1)
        paint(grid)
        paint(lambda d: d.ellipse([w // 2 - 700, -300, w // 2 + 700, 520], fill=(40, 120, 220, 90)), 100)
    return state["im"].convert("RGB")


# ============================================================================================ the styles
def make_styles():
    S = {}

    def add(**kw):
        S[kw["id"]] = kw

    add(id="rainbow-dark", tab="RAINDRK", title="Rainbow Dark",
        bg="0d0b16", card="1c1930", name="d9d4f5", value="ffffff", head="ffffff", focus="ffffff",
        font="Titillium Web", weight_name="Regular", weight_value="SemiBold", knob_side="L", fader="H",
        kind_colour={k: (0, 0, 0) for k in ("knob", "knobbi", "fader", "toggle", "radio")},
        knob=lambda t, bi, k: knob_rainbow(t, bi), fader_fn=lambda t, w, h, k: fader_rainbow(t, w, h),
        toggle="pill", toggle_col="rainbow", seg="rainbow-glow", seg_col=None)
    add(id="rainbow-light", tab="RAINLT", title="Rainbow Light",
        bg="f7f2ea", card="ffffff", name="4a4565", value="1c1830", head="1c1830", focus="1c1830",
        font="Titillium Web", weight_name="Regular", weight_value="Bold", knob_side="R", fader="H",
        kind_colour={k: (0, 0, 0) for k in ("knob", "knobbi", "fader", "toggle", "radio")},
        knob=lambda t, bi, k: knob_rainbow(t, bi, light=True), fader_fn=lambda t, w, h, k: fader_rainbow(t, w, h, light=True),
        toggle="pill-light", toggle_col="light", seg="pastel", seg_col=None)
    neon_cols = {"knob": (0, 240, 255), "knobbi": (255, 43, 214), "fader": (124, 255, 58), "toggle": (255, 154, 31), "radio": (180, 120, 255)}
    add(id="neon", tab="NEON", title="Neon Tube",
        bg="05060a", card="05060c", name="c9f7ff", value="ffffff", head="ffffff", focus="00f0ff",
        font="Titillium Web", weight_name="Regular", weight_value="SemiBold", knob_side="L", fader="H",
        kind_colour=neon_cols,
        knob=lambda t, bi, k: knob_neon(t, bi, neon_cols["knobbi" if bi else "knob"]),
        fader_fn=lambda t, w, h, k: fader_neon(t, w, h, neon_cols["fader"]),
        toggle="neon", toggle_col=neon_cols["toggle"], seg="neon", seg_col=neon_cols["radio"])
    add(id="amber", tab="AMBER", title="Analog Amber",
        bg="15110d", card="2a241e", name="f0cf91", value="ffe3a8", head="ffe3a8", focus="ffb028",
        font="Titillium Web", weight_name="SemiBold", weight_value="Bold", knob_side="R", fader="V",
        kind_colour={k: (0, 0, 0) for k in ("knob", "knobbi", "fader", "toggle", "radio")},
        knob=lambda t, bi, k: knob_hardware(t, bi), fader_fn=lambda t, w, h, k: fader_hardware(t, w, h),
        toggle="rocker", toggle_col=None, seg="pushbutton", seg_col=None)
    candy_cols = {"knob": (255, 217, 61), "knobbi": (61, 219, 255), "fader": (255, 110, 180), "toggle": (168, 255, 61), "radio": (255, 159, 61)}
    add(id="candy", tab="CANDY", title="Candy Pop",
        bg="2b1b75", card="ffd93d", name="111111", value="111111", head="ffffff", focus="ffffff",
        font="Titillium Web", weight_name="SemiBold", weight_value="Bold", knob_side="L", fader="V",
        kind_colour=candy_cols,
        knob=lambda t, bi, k: knob_candy(t, bi, (255, 110, 180) if not bi else (255, 110, 180)),
        fader_fn=lambda t, w, h, k: fader_candy(t, w, h, (61, 219, 255)),
        toggle="key", toggle_col=(255, 110, 180), seg="flat", seg_col=(255, 110, 180))
    add(id="crt", tab="CRT", title="Phosphor CRT",
        bg="020a04", card="031209", name="7dffa0", value="d6ffe0", head="d6ffe0", focus="6cff8f",
        font="Roboto", weight_name="Regular", weight_value="Bold", knob_side="L", fader="H",
        kind_colour={k: (0, 0, 0) for k in ("knob", "knobbi", "fader", "toggle", "radio")},
        knob=lambda t, bi, k: knob_led(t, bi), fader_fn=lambda t, w, h, k: fader_led(t, w, h),
        toggle="bracket", toggle_col=None, seg="bracket", seg_col=None)
    add(id="synthwave", tab="SYNTH", title="Synthwave Sunset",
        bg="1a0a3d", card="321466", name="ffc9e9", value="ffffff", head="ffe27a", focus="ffe27a",
        font="Titillium Web", weight_name="Regular", weight_value="Bold", knob_side="R", fader="H",
        kind_colour={k: (0, 0, 0) for k in ("knob", "knobbi", "fader", "toggle", "radio")},
        knob=lambda t, bi, k: knob_synth(t, bi), fader_fn=lambda t, w, h, k: fader_synth(t, w, h),
        toggle="gradient", toggle_col=None, seg="gradient", seg_col=None)
    add(id="blueprint", tab="BLUEPRNT", title="Blueprint",
        bg="0b3a7a", card="0e4288", name="b9e6ff", value="ffffff", head="ffffff", focus="ffffff",
        font="Roboto", weight_name="Regular", weight_value="Bold", knob_side="L", fader="V",
        kind_colour={k: (0, 0, 0) for k in ("knob", "knobbi", "fader", "toggle", "radio")},
        knob=lambda t, bi, k: knob_blueprint(t, bi), fader_fn=lambda t, w, h, k: fader_blueprint(t, w, h),
        toggle="schematic", toggle_col=None, seg="hatch", seg_col=None)
    import styles_extra
    styles_extra.register(S, sys.modules[__name__])
    return S


# ============================================================================================ film strips and files
def strip(frames):
    w, h = frames[0].size
    out = Image.new("RGBA", (w, h * len(frames)))
    for i, f in enumerate(frames):
        out.paste(f, (0, i * h))
    return out


def vertical(img):
    """Rotate a horizontal fader frame so that its value grows upwards (frame 0 = bottom)."""
    return img.rotate(90, expand=True)


def write_assets(style, out, only=None):
    """All pictures of one style into out/. Returns a dict role -> file name."""
    sid = style["id"]
    files = {}

    def save(name, img, opaque=False):
        path = out / name
        (img.convert("RGB") if opaque else img).save(path, optimize=True)
        files[name] = img.size
        return name

    ts = [i / (FRAMES - 1) for i in range(FRAMES)]
    save("%s-knob_uni.png" % sid, strip([style["knob"](t, False, "knob") for t in ts]))
    save("%s-knob_bi.png" % sid, strip([style["knob"](t, True, "knobbi") for t in ts]))
    if style["fader"] == "H":
        save("%s-fader.png" % sid, strip([style["fader_fn"](t, *FADER_H, "fader") for t in ts]))
    else:   # vertical: drawn along its length, then turned upright
        save("%s-fader.png" % sid, strip([vertical(style["fader_fn"](t, FADER_V[1], FADER_V[0], "fader")) for t in ts]))
    for on in (0, 1):
        img = style["toggle_fn"](bool(on)) if style.get("toggle_fn") else toggle_img(style["toggle"], bool(on), style["toggle_col"])
        save("%s-toggle_%s.png" % (sid, "on" if on else "off"), img)
    import gen_ui as G
    for n in (2, 3, 4):
        width = G.SEGMENTS[n][0]
        for on in (0, 1):
            img = style["seg_fn"](bool(on), n, width) if style.get("seg_fn") else seg_img(style["seg"], bool(on), n, width, style["seg_col"])
            save("%s-seg%d_%s.png" % (sid, n, "on" if on else "off"), img)
    for kind in ("knob", "knobbi", "fader", "toggle", "radio"):
        save("%s-card_%s.png" % (sid, kind), card_img(style, kind))
    save("%s-bg.png" % sid, background_img(style), opaque=True)
    return files


# ============================================================================================ text fitting
class Fonts:
    def __init__(self, tools):
        self.dir = tools / "fonts"
        self.cache = {}

    def get(self, name, weight, size):
        key = (name, weight, size)
        if key not in self.cache:
            try:
                if name == "Roboto":
                    f = ImageFont.truetype(str(self.dir / "Roboto.ttf"), size)
                    try:
                        f.set_variation_by_name(weight if weight != "Regular" else "Regular")
                    except Exception:
                        pass
                else:
                    cand = self.dir / ("TitilliumWeb-%s.ttf" % weight)
                    f = ImageFont.truetype(str(cand if cand.exists() else self.dir / "TitilliumWeb-Regular.ttf"), size)
            except Exception:
                f = ImageFont.load_default()
            self.cache[key] = f
        return self.cache[key]

    def width(self, text, name, weight, size):
        return self.get(name, weight, size).getlength(text)


# ============================================================================================ the skin builder
class Builder:
    def __init__(self, G, tools, params, styles, out):
        self.G, self.params, self.styles, self.out = G, params, styles, out
        self.fonts = Fonts(tools)
        self.problems = []
        self.defs = []          # (key, definition)
        self.used = {}          # style id -> set of component kinds
        self.byindex = {p.index: p for p in params}

    # ---- text -------------------------------------------------------------------------------------
    def lbl(self, style, label_type, role, height, just, text=None):
        """A Label. The font object always has its four keys; nothing under TEXT_MIN px."""
        G = self.G
        assert height >= TEXT_MIN, "text below %d px" % TEXT_MIN
        colour = {"name": style["name"], "value": style["value"], "head": style["head"], "caption": style["value"]}[role]
        weight = style["weight_name"] if role in ("name", "caption") else style["weight_value"]
        font = G.obj(("version", 1), ("name", style["font"]), ("style", weight), ("height", float(height)))
        pairs = [("version", 1),
                 ("textStyle", G.obj(("version", 1), ("font", font), ("colour", argb(colour)), ("justification", just),
                                     ("case", "Original"))),
                 ("type", label_type), ("handleName", "Data")]
        if text is not None:
            pairs.append(("text", text))
        return G.Obj(pairs)

    def fit(self, where, text, style, role, height, width):
        weight = style["weight_name"] if role == "name" else style["weight_value"]
        need = self.fonts.width(text, style["font"], weight, height)
        if need > width - 2:
            self.problems.append("%s: '%s' is %.0f px wide at %d px, the box is %d px" % (where, text, need, height, width))

    def check_contrast(self, style, kind):
        G = self.G
        card = style["card"] if style["id"] != "candy" else argb(style["kind_colour"][kind])[2:]
        for role in ("name", "value"):
            ratio = G.contrast_ratio("ff" + style[role], "ff" + card)
            if ratio < 4.5:
                self.problems.append("%s: %s text on the %s card has contrast %.1f:1 (needs 4.5)" % (style["id"], role, kind, ratio))

    # ---- components ----------------------------------------------------------------------------
    def comp_name(self, style, comp):
        self.used.setdefault(style["id"], set()).add(comp)
        return "%s %s" % (style["id"], comp)

    def card_entry(self, style, kind):
        G = self.G
        data = G.obj(("version", 2), ("imageType", "Regular"), ("colour", "0"), ("image", "%s-card_%s.png" % (style["id"], kind)))
        return G.entry("card", "Image", data, "0 0 %d %d" % (SLOT_W, SLOT_H), "No", "Show", "Always")

    def focus_entry(self, style):
        G = self.G
        return G.entry("focus", "Focus", G.focus_data(argb(style["focus"])), "0 0 %d %d" % (SLOT_W, SLOT_H), "No", "Show", "WhenFocussed")

    def text_boxes(self, style, left):
        """Name and value boxes beside a knob or toggle: (x, w) for the side the text is on."""
        return (96, 172) if left else (14, 172)

    def build_defs(self):
        G = self.G
        for sid, kinds in self.used.items():
            style = self.styles[sid]
            for comp in sorted(kinds):
                self.defs.append(("%s %s" % (sid, comp), self.make_component(style, comp)))
            for name, node in (("knob overlay", G.overlay_component("KnobOverlay", G.knob_overlay_data(False), argb(style["bg"]))),
                               ("knob overlay bipolar", G.overlay_component("KnobOverlay", G.knob_overlay_data(True), argb(style["bg"]))),
                               ("menu overlay", G.overlay_component("MenuOverlay", G.menu_overlay_data(), argb(style["bg"])))):
                self.defs.append(("%s %s" % (sid, name), node))

    def make_component(self, style, comp):
        G = self.G
        sid = style["id"]
        menu = comp.endswith("Menu")
        base = comp[:-4] if menu else comp
        overlay = "%s %s" % (sid, "menu overlay" if menu else ("knob overlay bipolar" if base == "knobBi" else "knob overlay"))
        L = style["knob_side"] == "L"
        children = []
        if base in ("knobUni", "knobBi"):
            kind = "knobbi" if base == "knobBi" else "knob"
            self.check_contrast(style, kind)
            children = [self.card_entry(style, kind), self.focus_entry(style)]
            kx = 10 if L else SLOT_W - 10 - KNOB
            tx, tw = (96, 172) if L else (14, 172)
            if not L:
                tw = SLOT_W - 10 - KNOB - 8 - 14
            file = "%s-knob_%s.png" % (sid, "bi" if base == "knobBi" else "uni")
            children += [
                G.entry("knob", "Knob", G.knob_filmstrip_data(file, FRAMES), "%d %d %d %d" % (kx, (SLOT_H - KNOB) // 2, KNOB, KNOB), "No", "Show", "Always"),
                G.entry("name", "Label", self.lbl(style, "Name", "name", 30, "left verticallyCentred"), "%d 8 %d 38" % (tx, tw), "No", "Show", "Always"),
                G.entry("value", "Label", self.lbl(style, "Value", "value", 32, "left verticallyCentred"), "%d 52 %d 44" % (tx, tw), "No", "Show", "Always")]
            return G.component_definition(G.control_actions(overlay), children, "00000000")
        if base == "faderUni":
            self.check_contrast(style, "fader")
            children = [self.card_entry(style, "fader"), self.focus_entry(style)]
            file = "%s-fader.png" % sid
            if style["fader"] == "H":
                children += [
                    G.entry("name", "Label", self.lbl(style, "Name", "name", 30, "left verticallyCentred"), "14 2 138 40", "No", "Show", "Always"),
                    G.entry("value", "Label", self.lbl(style, "Value", "value", 30, "right verticallyCentred"), "152 2 112 40", "No", "Show", "Always"),
                    G.entry("fader", "Knob", G.knob_filmstrip_data(file, FRAMES, "Horizontal"), "15 52 %d %d" % FADER_H, "No", "Show", "Always")]
            else:
                children += [
                    G.entry("fader", "Knob", G.knob_filmstrip_data(file, FRAMES, "Vertical"), "12 4 %d %d" % FADER_V, "No", "Show", "Always"),
                    G.entry("name", "Label", self.lbl(style, "Name", "name", 30, "left verticallyCentred"), "78 8 190 38", "No", "Show", "Always"),
                    G.entry("value", "Label", self.lbl(style, "Value", "value", 32, "left verticallyCentred"), "78 52 190 44", "No", "Show", "Always")]
            return G.component_definition(G.control_actions(overlay), children, "00000000")
        if base == "toggle":
            self.check_contrast(style, "toggle")
            children = [self.card_entry(style, "toggle"), self.focus_entry(style)]
            bx = SLOT_W - 4 - TOGGLE[0] if L else 4
            tx = 14 if L else 96
            children += [
                G.entry("name", "Label", self.lbl(style, "Name", "name", 30, "left verticallyCentred"), "%d 8 170 38" % tx, "No", "Show", "Always"),
                G.entry("value", "Label", self.lbl(style, "Value", "value", 32, "left verticallyCentred"), "%d 52 170 44" % tx, "No", "Show", "Always"),
                G.entry("toggle", "Button", G.button_data("%s-toggle_on.png" % sid, "%s-toggle_off.png" % sid, 1, 1),
                        "%d %d %d %d" % (bx, (SLOT_H - TOGGLE[1]) // 2, TOGGLE[0], TOGGLE[1]), "No", "Show", "Always")]
            return G.component_definition(G.control_actions(overlay, double_click=False), children, "00000000")
        if base.startswith("radio"):
            n = int(base[5:])
            self.check_contrast(style, "radio")
            width, xs = G.SEGMENTS[n]
            children = [self.card_entry(style, "radio"), self.focus_entry(style),
                        G.entry("name", "Label", self.lbl(style, "Name", "name", 30, "left verticallyCentred"), "14 2 250 38", "No", "Show", "Always")]
            for i, x in enumerate(xs):
                children.append(G.entry("seg %d" % i, "Button", G.button_data("%s-seg%d_on.png" % (sid, n), "%s-seg%d_off.png" % (sid, n), i, n),
                                        "%d %d %d %d" % (x, G.SEGMENT_Y, width, SEG_H), "No", "Show", "Always"))
            return G.component_definition(G.control_actions(overlay, double_click=False), children, "00000000")
        raise ValueError(comp)

    # ---- tabs -------------------------------------------------------------------------------------
    def slot_rect(self, i):
        G = self.G
        row, col = divmod(i, 4)
        return "%d %d %d %d" % (G.SLOT_X[col], G.SLOT_Y[row], SLOT_W, SLOT_H)

    def tab(self, page, index):
        """page: {name, style, slots:[...16 max]} -> (tab object, qlink map). Slots: dicts with kind param/text/empty."""
        G = self.G
        style = self.styles[page["style"]]
        children = []
        q = {}
        rects = []
        for i, slot in enumerate(page["slots"]):
            row, col = divmod(i, 4)
            sstyle = self.styles[slot.get("style", page["style"])]
            kind = slot["kind"]
            if kind == "empty":
                continue
            if kind == "text":
                children.append(G.entry("text %d" % i, "Label", self.lbl(sstyle, "Text", "head", 30, "left verticallyCentred", slot["text"]),
                                        self.slot_rect(i), "No", "Show", "Always", remap=[("Data", "Parameter 0")],
                                        invalidating=self.invalidating(slot)))
                self.fit("%s text" % page["name"], slot["text"], sstyle, "value", 30, SLOT_W - 20)
                continue
            p = self.byindex[slot["param"]]
            comp = slot["comp"]
            self.validate_slot(page, i, p, comp)
            name = self.comp_name(sstyle, comp)
            inv = self.invalidating(slot)
            children.append(G.entry(p.name, name, G.obj(("version", 1), ("handleName", "Data")), self.slot_rect(i), "Yes", "Hide", "Always",
                                    remap=[("Data", p.handle)], invalidating=inv))
            q[G.slot_qlink(row, col)] = p.index
            self.fit_param(page, sstyle, p, comp)
            if comp.startswith("radio"):
                n = len(p.choices)
                width, xs = G.SEGMENTS[n]
                segs = ["%d %d %d %d" % (G.SLOT_X[col] + x, G.SLOT_Y[row] + G.SEGMENT_Y, width, SEG_H) for x in xs]
                for ci, choice in enumerate(p.choices):
                    self.fit("%s %s" % (page["name"], p.name), choice, sstyle, "name", 30, width + 2)
                    children.append(G.entry("%s seg %d" % (p.name, ci), "Label",
                                            self.lbl(sstyle, "Text", "caption", 30, "horizontallyCentred verticallyCentred", choice),
                                            segs[ci], "No", "Hide", "Always", remap=[("Data", p.handle)], invalidating=inv))
                for ci in range(n):
                    children.append(G.hit_button("%s seg %d tap" % (p.name, ci), ci, n, segs[ci], remap=[("Data", p.handle)],
                                                 invalidating=inv, show_invalid="Hide"))
        # Q-Link rectangles: one per row of four that has a parameter (qlinkGroups "rows")
        pad = G.QLINK_PAD
        for r in range(4):
            cols = [c for c in range(4) if r * 4 + c < len(page["slots"]) and page["slots"][r * 4 + c]["kind"] == "param"]
            if cols:
                left, right = G.SLOT_X[min(cols)] - pad, G.SLOT_X[max(cols)] + SLOT_W + pad
                x, y = max(left, 2), max(G.SLOT_Y[r] - pad, 2)
                rects.append("%d %d %d %d" % (x, y, min(right, G.SCREEN_W - 2) - x, min(G.SLOT_Y[r] + SLOT_H + pad, G.SCREEN_H - 2) - y))
        bg = "%s-bg.png" % style["id"]
        tab = G.obj(("version", 1), ("tabName", page["name"]), ("fnKeyIndex", index), ("fnKeySubIndex", 0),
                    ("componentDefinition", G.component_definition([], children, argb(style["bg"]), bg_image=bg)),
                    ("qlinkBoundsData", rects))
        return tab, q

    def invalidating(self, slot):
        v = slot.get("visible")
        if not v:
            return None
        vp = self.byindex[v[0]]
        return ["IndexedEnabling/%d/%d/%s" % (v[1], len(vp.choices), vp.handle)]

    def validate_slot(self, page, i, p, comp):
        where = "%s slot %d (%s)" % (page["name"], i, p.name)
        if comp.startswith("radio"):
            n = int(comp[5:])
            if not p.choices or len(p.choices) != n:
                self.problems.append("%s: %s needs a parameter with exactly %d choices" % (where, comp, n))
            else:
                limit = 4 if n == 2 else 3
                for c in p.choices:
                    if len(c) > limit:
                        self.problems.append("%s: choice '%s' has more than %d characters (house rule for %d-way switches)" % (where, c, limit, n))
        elif comp == "toggle":
            if p.kind != "bool":
                self.problems.append("%s: toggle needs a bool parameter" % where)
        elif comp.endswith("Menu"):
            if not p.choices:
                self.problems.append("%s: a menu knob needs a choice parameter" % where)
        elif p.kind not in ("float", "int"):
            self.problems.append("%s: %s needs a numeric parameter (is %s)" % (where, comp, p.kind))

    def fit_param(self, page, style, p, comp):
        where = "%s %s" % (page["name"], p.name)
        if comp.startswith("knob"):
            self.fit(where, p.name, style, "name", 30, 172 if style["knob_side"] == "L" else SLOT_W - 10 - KNOB - 8 - 14)
        elif comp == "faderUni":
            self.fit(where, p.name, style, "name", 30, 138 if style["fader"] == "H" else 190)
        elif comp == "toggle":
            self.fit(where, p.name, style, "name", 30, 170)
        else:
            self.fit(where, p.name, style, "name", 30, 250)


# ============================================================================================ the pages
CLASSIC = ["rainbow-dark", "rainbow-light", "neon", "amber", "candy", "crt", "synthwave", "blueprint"]
DYNAMIC = ["aurora", "sunburst", "circuit", "liquid"]
VINTAGE = ["walnut", "tweed", "pedal", "tr808"]
PRESETS = {   # name -> (styles of FILTER, OSC, AMPLFO, FX; the 8 styles shown on the two gallery pages)
    "classic": (["rainbow-dark", "neon", "amber", "candy"], CLASSIC),
    "dynamic": (DYNAMIC, DYNAMIC + VINTAGE),
    "vintage": (VINTAGE, DYNAMIC + VINTAGE),
}


def page_plan(byname, mix, theme, which, gallery):
    """The synth pages (4) and the gallery pages (2). mix: the style of each synth page. gallery: 8 style ids."""
    def st(i):
        return theme if theme else mix[i]

    def K(name, comp="knobUni", **kw):
        return dict(kind="param", param=byname[name].index, comp=comp, **kw)

    E = dict(kind="empty")
    pages = []
    if which in ("main", "all"):
        pages.append(dict(name="FILTER", style=st(0), slots=[
            K("Cutoff"), K("Reso"), K("Mode", "knobUniMenu"), K("Drive"),
            K("KeyTrk"), K("Env Amt", "knobBi"), K("Vel>Filt"), K("Filt On", "toggle"),
            K("F Attack", "faderUni"), K("F Decay", "faderUni"), K("F Sustain", "faderUni"), K("F Release", "faderUni"),
            K("A Attack", "faderUni"), K("A Decay", "faderUni"), K("A Sustain", "faderUni"), K("A Release", "faderUni")]))
        pages.append(dict(name="OSC", style=st(1), slots=[
            K("Osc1 Wave", "radio4"), K("Osc1 Oct", "knobBi"), K("Osc1 Lvl", "faderUni"), K("PW"),
            K("Osc2 Wave", "radio4"), K("Osc2 Oct", "knobBi"), K("Osc2 Lvl", "faderUni"), K("Detune", "knobBi"),
            K("Semi", "knobBi"), K("Sub Lvl", "faderUni"), K("Noise", "faderUni"), K("Glide"),
            K("Sync", "toggle"), K("Bend"), K("Tune", "knobBi"), K("Voices", "radio2")]))
        pages.append(dict(name="AMPLFO", style=st(2), slots=[
            K("Volume", "faderUni"), K("Pan", "knobBi"), K("Velocity"), K("Dist Type", "radio3"),
            K("LFO Wave", "knobUniMenu"), K("LFO Sync", "toggle"), K("LFO Rate", visible=(byname["LFO Sync"].index, 0)),
            K("LFO Div", "knobUniMenu", visible=(byname["LFO Sync"].index, 1)),
            K("LFO>Pit"), K("LFO>Filt", "knobBi"), K("LFO>Amp"), K("LFO>Pan", "knobBi"),
            K("Wheel Vib"), K("Wheel>Flt"), K("Press>Flt"), E]))
        pages.append(dict(name="FX", style=st(3), slots=[
            K("Dly Sync", "toggle"), K("Dly Time", visible=(byname["Dly Sync"].index, 0)),
            K("Dly Div", "knobUniMenu", visible=(byname["Dly Sync"].index, 1)), K("Dly Fbk"),
            K("Dly Mix", "faderUni"), K("Dly Tone"), K("Ping", "toggle"), E,
            K("Dist Amt"), K("Dist Mix", "faderUni"), E, E,
            E, E, E, E]))
    if which in ("gallery", "all"):
        def row(sid):
            return [K("Cutoff", style=sid), K("Env Amt", "knobBi", style=sid), K("Volume", "faderUni", style=sid), K("Filt On", "toggle", style=sid)]
        order = [theme] * 8 if theme else gallery
        pages.append(dict(name="GALLERY1", style=order[0], slots=sum((row(s) for s in order[0:4]), [])))
        pages.append(dict(name="GALLERY2", style=order[4], slots=sum((row(s) for s in order[4:8]), [])))
    return pages


# ============================================================================================ outputs
def write_qlinks(G, tabs_q, params):
    entries = []
    for i, q in enumerate(tabs_q):
        qmap = G.Obj(("Q-Link %d" % n, q.get(n, -1)) for n in range(1, 17))
        entries.append(G.obj(("Tab", i + 1), ("SubTab", 1), ("Bank Direction", "RowTopDown"), ("Q-Links", qmap)))
    first16 = sorted(p.index for p in params)[:16]
    program = G.Obj(("Q-Link %d" % (n + 1), first16[n] if n < len(first16) else -1) for n in range(16))
    return G.obj(("version", 4), ("info", G.obj(("version", 1), ("type", "CompleteDescription"))),
                 ("Screen Mode Q-Links", G.obj(("version", 4), ("map", entries))), ("Program Mode Q-Links", program))


def contact_sheet(styles, sheet_path, tmp):
    """One picture of every style and every control type, so the styles can be compared at a glance."""
    ids = list(styles)
    cw, rh = 300, 120
    cols = ["card", "knob", "knobbi", "fader", "toggle", "seg2", "seg4"]
    W, H = 220 + len(cols) * 330, 40 + len(ids) * 150
    sheet = Image.new("RGB", (W, H), (60, 60, 64))
    for r, sid in enumerate(ids):
        st = styles[sid]
        y = 20 + r * 150
        bg = Image.open(tmp / ("%s-bg.png" % sid)).convert("RGB").crop((0, 0, W, 140)).resize((W, 140))
        sheet.paste(bg, (0, y - 10))
        d = ImageDraw.Draw(sheet)
        d.text((10, y + 50), st["title"], fill=(255, 255, 255), font=ImageFont.load_default(size=22))
        x = 210
        for c in cols:
            if c == "card":
                im = Image.open(tmp / ("%s-card_knob.png" % sid)).convert("RGBA")
            elif c in ("knob", "knobbi"):
                f = Image.open(tmp / ("%s-knob_%s.png" % (sid, "uni" if c == "knob" else "bi")))
                im = Image.new("RGBA", (278, 107), (0, 0, 0, 0))
                im.alpha_composite(Image.open(tmp / ("%s-card_%s.png" % (sid, c))).convert("RGBA"))
                im.alpha_composite(f.crop((0, KNOB * 68, KNOB, KNOB * 69)), (10, 14))
            elif c == "fader":
                f = Image.open(tmp / ("%s-fader.png" % sid))
                fw, fh = (FADER_H if st["fader"] == "H" else FADER_V)
                im = Image.new("RGBA", (278, 107), (0, 0, 0, 0))
                im.alpha_composite(Image.open(tmp / ("%s-card_fader.png" % sid)).convert("RGBA"))
                im.alpha_composite(f.crop((0, fh * 60, fw, fh * 61)), (15, 52) if st["fader"] == "H" else (12, 4))
            elif c == "toggle":
                im = Image.new("RGBA", (278, 107), (0, 0, 0, 0))
                im.alpha_composite(Image.open(tmp / ("%s-card_toggle.png" % sid)).convert("RGBA"))
                im.alpha_composite(Image.open(tmp / ("%s-toggle_on.png" % sid)).convert("RGBA"), (186, 20))
            else:
                n = int(c[3])
                im = Image.new("RGBA", (278, 107), (0, 0, 0, 0))
                im.alpha_composite(Image.open(tmp / ("%s-card_radio.png" % sid)).convert("RGBA"))
                xs = [15, 143] if n == 2 else [15, 79, 143, 207]
                for i, xx in enumerate(xs):
                    im.alpha_composite(Image.open(tmp / ("%s-seg%d_%s.png" % (sid, n, "on" if i == 1 else "off"))).convert("RGBA"), (xx, 44))
            sheet.paste(im, (x, y), im)
            x += 330
    sheet.save(sheet_path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sdk", help="Plugin Builder SDK folder (default: $MPC_PLUGIN_SDK or ~/Development/sdks/mpc-plugin-builder-sdk)")
    ap.add_argument("--params", default=str(PROJECT / "build" / "params.json"))
    ap.add_argument("--out", default=str(PROJECT / "skins"))
    ap.add_argument("--theme", help="use one style on every synth page (see --list)")
    ap.add_argument("--preset", choices=sorted(PRESETS), default="classic",
                    help="classic (default), dynamic or vintage: which styles the four synth pages and the two gallery pages use")
    ap.add_argument("--mix", help="four style ids for FILTER, OSC, AMPLFO, FX (overrides the preset)")
    ap.add_argument("--gallery", help="eight style ids for the two gallery pages, four per page (overrides the preset)")
    ap.add_argument("--pages", choices=["main", "gallery", "all"], default="all")
    ap.add_argument("--sheet", action="store_true", help="also write build/skin-preview/contact-sheet.png")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args(argv)

    G, tools = load_sdk(args.sdk)
    styles = make_styles()
    if args.list:
        for s in styles.values():
            print("%-14s %-9s %s" % (s["id"], s["tab"], s["title"]))
        return 0
    if args.theme and args.theme not in styles:
        sys.exit("unknown theme %r; styles: %s" % (args.theme, ", ".join(styles)))
    if not os.path.exists(args.params):
        sys.exit("%s not found. Build the plugin once first (python3 <sdk>/tools/build.py <project>)." % args.params)
    params = G.load_params(args.params)
    byname = {p.name: p for p in params}

    out = Path(args.out)
    if out.exists() and not (out / ".make_skin").exists():
        sys.exit("%s exists and was not made by make_skin.py; it is left alone. Move it away first." % out)
    mix, gallery = PRESETS[args.preset]
    if args.mix:
        mix = args.mix.split(",")
    if args.gallery:
        gallery = args.gallery.split(",")
    for sid in list(mix) + list(gallery):
        if sid not in styles:
            sys.exit("unknown style %r; styles: %s" % (sid, ", ".join(styles)))
    if len(mix) != 4 or len(gallery) != 8:
        sys.exit("--mix needs 4 style ids and --gallery needs 8")
    pages = page_plan(byname, mix, args.theme, args.pages, gallery)
    if len(pages) > MAX_TABS:
        sys.exit("%d tabs: the MPC has six function keys; tabs beyond the sixth are untested." % len(pages))
    for pg in pages:
        if len(pg["name"]) > 8 or len(pg["slots"]) > 16:
            sys.exit("page %s: name over 8 characters or more than 16 slots" % pg["name"])

    # build everything in a temporary folder first, and replace skins/ only when it is all fine
    tmp = Path(str(out) + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    b = Builder(G, tools, params, styles, tmp)
    tabs, qs = [], []
    for i, pg in enumerate(pages):
        t, q = b.tab(pg, i)
        tabs.append(t)
        qs.append(q)
    b.build_defs()
    used_styles = {sid for sid in b.used} | {pg["style"] for pg in pages}
    for sid in sorted(used_styles):
        write_assets(styles[sid], tmp)
    Image.new("RGBA", (8, 8), (0, 0, 0, 0)).save(tmp / "hit_area.png")

    referenced = {}
    for pg in pages:
        for s in pg["slots"]:
            if s["kind"] == "param":
                referenced[s["param"]] = b.byindex[s["param"]]
                if s.get("visible"):
                    referenced[s["visible"][0]] = b.byindex[s["visible"][0]]
    strings = {i: list(p.choices) for i, p in referenced.items() if p.is_discrete}
    repl = [G.obj(("key", "Parameter %d" % i), ("value", v)) for i, v in sorted(strings.items())]
    page_data = G.obj(("version", 1),
                      ("componentDefinitions", G.obj(("version", 2), ("importFiles", []),
                                                     ("localComponentDefinitions", [G.obj(("key", k), ("value", v)) for k, v in b.defs]))),
                      ("replacementStrings", repl), ("info", G.obj(("version", 1), ("type", "CompleteDescription"))), ("tabs", tabs))
    (tmp / "TUI.json").write_text(G.dump_json(G.obj(("pageData", page_data))) + "\n", encoding="utf-8")
    (tmp / "Q-Links.json").write_text(G.dump_json(write_qlinks(G, qs, params)) + "\n", encoding="utf-8")
    (tmp / ".make_skin").write_text("made by tools/make_skin.py\n", encoding="utf-8")

    if args.sheet:
        sheet_dir = PROJECT / "build" / "skin-preview"
        sheet_dir.mkdir(parents=True, exist_ok=True)
        allstyles = {}
        for sid in styles:
            if not (tmp / ("%s-bg.png" % sid)).exists():
                write_assets(styles[sid], tmp)
            allstyles[sid] = styles[sid]
        contact_sheet(allstyles, sheet_dir / "contact-sheet.png", tmp)
        print("wrote", sheet_dir / "contact-sheet.png")
        # the sheet needs pictures of styles the pages do not use; keep only what the pages use in the skin
        for sid in styles:
            if sid not in used_styles:
                for f in tmp.glob(sid + "-*.png"):
                    f.unlink()

    if b.problems:
        print("make_skin: %d problem(s); skins/ was NOT replaced:" % len(b.problems))
        for p in b.problems:
            print("  -", p)
        shutil.rmtree(tmp, ignore_errors=True)
        return 1
    if out.exists():
        shutil.rmtree(out)
    tmp.rename(out)
    total = sum(f.stat().st_size for f in out.iterdir())
    print("make_skin: %d tabs (%s), %d styles, %d files, %.1f MB in %s" % (
        len(tabs), ", ".join(t[1][1] for t in tabs), len(used_styles), len(list(out.iterdir())), total / 1e6, out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
