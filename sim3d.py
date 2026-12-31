"""ZETICUZ AI RGB SYNC - realistic 3D laptop simulator renderer (pure PIL + numpy).

Used by the in-app 3D Zone map, the live stage and the Desktop Wallpaper widget.
Renders an Alienware 17 R3 with a true perspective camera, keycaps, bloom lighting,
a lit monitor showing the ZETICUZ logo + live audio bars, and a floor reflection.
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

BRAND = "ZETICUZ"
BRAND_SUB = "AI RGB SYNC"

W_, D_, T_ = 8.6, 11.6, 0.55          # half-width, depth, thickness of the deck
LID_H, LID_LEAN = 10.4, math.radians(16.0)
CAM_R, CAM_H = 17.0, 8.4

PROFILE_ORDER = [
    ("L-Strip", 0.00), ("Macro", 0.12), ("KB Left", 0.26), ("KB Mid", 0.44), ("Pad", 0.48),
    ("Power", 0.50), ("Logo", 0.51), ("Lid", 0.53), ("KB Right", 0.68), ("Numpad", 0.86), ("R-Strip", 1.00),
]

# (x0, x1, z0, z1, cols, rows)
KEY_ZONES = {
    "Macro":    (-7.55, -5.95, 4.85, 9.55, 2, 5),
    "KB Left":  (-5.75, -1.95, 4.85, 9.55, 7, 5),
    "KB Mid":   (-1.75, 1.95, 4.85, 9.55, 7, 5),
    "KB Right": (2.15, 5.05, 4.85, 9.55, 5, 5),
    "Numpad":   (5.25, 7.55, 4.85, 9.55, 4, 5),
}


def resource_path(rel: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def _font(size: int):
    wd = os.environ.get("WINDIR", r"C:\Windows")
    for n in ("bahnschrift.ttf", "arialbd.ttf", "segoeuib.ttf"):
        try:
            return ImageFont.truetype(os.path.join(wd, "Fonts", n), size)
        except Exception:
            continue
    return ImageFont.load_default()


def _lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _scale(c, s):
    return (min(255, int(c[0] * s)), min(255, int(c[1] * s)), min(255, int(c[2] * s)))


def _add(a, b):
    return (min(255, a[0] + b[0]), min(255, a[1] + b[1]), min(255, a[2] + b[2]))


def _lum(c):
    return max(c) / 255.0


def _coeffs(dst, src_size):
    sw, sh = src_size
    src = [(0, 0), (sw, 0), (sw, sh), (0, sh)]
    A, B = [], []
    for (X, Y), (x, y) in zip(dst, src):
        A.append([X, Y, 1, 0, 0, 0, -x * X, -x * Y])
        B.append(x)
        A.append([0, 0, 0, X, Y, 1, -y * X, -y * Y])
        B.append(y)
    return np.linalg.solve(np.array(A, float), np.array(B, float))


def _bloom(glow: Image.Image, strength_small=1.0, strength_big=1.0) -> Image.Image:
    w, h = glow.size
    q = glow.resize((max(2, w // 4), max(2, h // 4)), Image.BILINEAR)
    s = q.filter(ImageFilter.GaussianBlur(max(1.0, w * 0.0045 / 4 * 4)))
    b = q.filter(ImageFilter.GaussianBlur(max(2.0, w * 0.026 / 4)))
    s = s.resize((w, h), Image.BILINEAR)
    b = b.resize((w, h), Image.BILINEAR)
    if strength_small != 1.0:
        s = s.point(lambda v: min(255, int(v * strength_small)))
    if strength_big != 1.0:
        b = b.point(lambda v: min(255, int(v * strength_big)))
    return ImageChops.add(s, b)


class Sim3D:
    def __init__(self, logo_path: str | None = None):
        self.logo = None
        if logo_path and os.path.exists(logo_path):
            try:
                self.logo = Image.open(logo_path).convert("RGBA")
            except Exception:
                self.logo = None
        self.polys: dict[str, list[tuple[float, float]]] = {}
        self._fit: dict = {}
        self._bg: dict = {}
        self._brand: dict = {}
        self._radial: dict = {}
        rng = random.Random(11)
        self._bokeh = [(rng.random(), rng.random(), rng.uniform(0.006, 0.028), rng.uniform(0.02, 0.07), rng.random()) for _ in range(28)]

    # ---------------------------------------------------------------- camera
    def _basis(self, yaw):
        eye = np.array([math.sin(yaw) * CAM_R, CAM_H, D_ * 0.5 - math.cos(yaw) * CAM_R])
        tgt = np.array([0.0, 3.2, D_ * 0.52])
        f = tgt - eye
        f /= np.linalg.norm(f)
        r = np.cross([0, 1, 0], f)
        r /= np.linalg.norm(r)
        u = np.cross(f, r)
        return eye, f, r, u

    def _norm_proj(self, p, basis):
        eye, f, r, u = basis
        v = np.asarray(p, float) - eye
        z = float(v @ f)
        return float(v @ r) / z, -float(v @ u) / z

    def _lid_pts(self):
        hc, hs = LID_H * math.cos(LID_LEAN), LID_H * math.sin(LID_LEAN)
        return hc, hs

    def _make_pt(self, w, h, yaw, wall):
        key = (w, h, wall)
        if key not in self._fit:
            b0 = self._basis(0.0)
            hc, hs = self._lid_pts()
            corners = [(-W_, -T_, 0), (W_, -T_, 0), (-W_, 0, D_), (W_, 0, D_), (-W_, hc, D_ + hs), (W_, hc, D_ + hs)]
            xs, ys = zip(*[self._norm_proj(c, b0) for c in corners])
            fw, fh, cy = (0.60, 0.62, 0.47) if wall else (0.92, 0.86, 0.47)
            s = min(w * fw / (max(xs) - min(xs)), h * fh / (max(ys) - min(ys)))
            ox = w / 2 - s * (max(xs) + min(xs)) / 2
            oy = h * cy - s * (max(ys) + min(ys)) / 2
            self._fit[key] = (s, ox, oy)
        s, ox, oy = self._fit[key]
        basis = self._basis(yaw)

        def pt(p):
            x, y = self._norm_proj(p, basis)
            return (s * x + ox, s * y + oy)
        return pt

    # ------------------------------------------------------------ cached bits
    def _background(self, w, h, wall):
        key = (w, h, wall)
        if key not in self._bg:
            yy = np.linspace(0, 1, h)[:, None]
            xx = np.linspace(-1, 1, w)[None, :]
            vig = 1.0 - 0.55 * np.clip((xx ** 2) * 0.55 + ((yy - 0.45) ** 2) * 1.6, 0, 1)
            base = np.zeros((h, w, 3), np.float32)
            top = np.array([5, 6, 10], np.float32)
            bot = np.array([12, 14, 22] if wall else [9, 11, 16], np.float32)
            base[:] = top + (bot - top) * yy[..., None]
            base *= vig[..., None]
            self._bg[key] = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")
        return self._bg[key]

    def _radial_mask(self, w, h):
        key = (w, h)
        if key not in self._radial:
            yy = np.linspace(-1, 1, h)[:, None]
            xx = np.linspace(-1, 1, w)[None, :]
            m = np.clip(1.0 - np.sqrt((xx / 0.95) ** 2 + ((yy + 0.05) / 0.75) ** 2), 0, 1) ** 1.6
            self._radial[key] = m.astype(np.float32)
        return self._radial[key]

    def _brand_layer(self, sw, sh):
        key = (sw, sh)
        if key in self._brand:
            return self._brand[key]
        layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        if self.logo is not None:
            lh = int(sh * 0.44)
            lw = int(self.logo.width * lh / self.logo.height)
            lg = self.logo.resize((lw, lh), Image.LANCZOS)
            layer.alpha_composite(lg, ((sw - lw) // 2, int(sh * 0.10)))
        d = ImageDraw.Draw(layer)
        f1, f2 = _font(int(sh * 0.115)), _font(int(sh * 0.055))
        tw = d.textlength(BRAND, font=f1)
        d.text(((sw - tw) / 2 + 2, sh * 0.575 + 2), BRAND, font=f1, fill=(0, 0, 0, 160))
        d.text(((sw - tw) / 2, sh * 0.575), BRAND, font=f1, fill=(244, 246, 250, 255))
        sub = "  ".join(BRAND_SUB)
        sw2 = d.textlength(sub, font=f2)
        d.text(((sw - sw2) / 2, sh * 0.735), sub, font=f2, fill=(255, 70, 100, 255))
        glow = layer.split()[3].filter(ImageFilter.GaussianBlur(sh * 0.035))
        self._brand[key] = (layer, glow)
        return self._brand[key]

    # ---------------------------------------------------------------- screen
    def _screen_tex(self, colors, t, bars, bass, size):
        sw, sh = size
        xs = np.linspace(0, 1, sw)
        prof = np.zeros((sw, 3), np.float32)
        for ch in range(3):
            prof[:, ch] = np.interp(xs, [p for _, p in PROFILE_ORDER], [colors.get(n, (0, 0, 0))[ch] for n, _ in PROFILE_ORDER])
        prof = np.maximum(prof, 20.0)
        yv = np.linspace(0, 1, sh)[:, None]
        xv = xs[None, :]
        wave = 0.5 + 0.5 * np.sin(xv * 7.0 + t * 1.7 + yv * 3.2) * np.cos(xv * 3.1 - t * 0.9)
        inten = np.clip((yv ** 1.5) * 0.95 * wave + 0.10 + 0.30 * bass * yv, 0, 1)
        img = np.zeros((sh, sw, 3), np.float32)
        img[:] = np.array([7, 8, 13], np.float32)
        img += prof[None, :, :] * inten[..., None] * (0.42 + 0.42 * bass)
        # ceiling light from the bass
        img += prof[None, :, :] * (np.clip(1.0 - yv * 3.0, 0, 1) ** 2)[..., None] * 0.35 * (0.4 + bass)
        img[::3] *= 0.90
        tex = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        layer, glow = self._brand_layer(sw, sh)
        avg = tuple(int(np.mean([c[i] for c in colors.values()]) if colors else 120) for i in range(3))
        gl = Image.new("RGBA", (sw, sh), (*_scale(_add(avg, (40, 40, 40)), 0.9 + bass), 0))
        gl.putalpha(glow.point(lambda v: int(v * (0.55 + 0.45 * bass))))
        tex.alpha_composite(gl)
        tex.alpha_composite(layer)
        if bars:
            d = ImageDraw.Draw(tex)
            n = len(bars)
            bw = sw / (n * 1.45)
            gap = (sw - bw * n) / (n + 1)
            for i, v in enumerate(bars):
                v = max(0.04, min(1.0, v))
                x0 = gap + i * (bw + gap)
                col = tuple(int(c) for c in prof[min(sw - 1, int((x0 + bw / 2)))])
                bh = v * sh * 0.17
                d.rectangle((x0, sh - 6 - bh, x0 + bw, sh - 6), fill=(*_add(_scale(col, 0.9), (35, 35, 35)), 255))
        return tex.convert("RGB")

    # ----------------------------------------------------------------- render
    def render(self, w, h, colors: dict, t=0.0, bars=None, bass=0.0, wall=False, selected=None,
               overrides=None, caption=None, sway=True, ss=1):
        W, H = int(w * ss), int(h * ss)
        yaw = math.radians(6.5) * math.sin(t * 0.33) if sway else 0.0
        pt = self._make_pt(W, H, yaw, wall)
        hc, hs = self._lid_pts()
        C = {k: tuple(colors.get(k, (0, 0, 0))) for k, _ in PROFILE_ORDER}
        lit = {k: _lum(v) for k, v in C.items()}
        allc = list(C.values())
        avg = tuple(int(sum(c[i] for c in allc) / len(allc)) for i in range(3))
        avg_l = _lum(avg)

        img = self._background(W, H, wall).copy()
        # ambient room light
        aw, ah = max(8, W // 6), max(8, H // 6)
        rad = self._radial_mask(aw, ah)
        boost = 0.12 + 0.38 * bass + 0.34 * avg_l
        amb = (rad[..., None] * np.array(_scale(avg, boost), np.float32)[None, None, :])
        amb_img = Image.fromarray(np.clip(amb, 0, 255).astype(np.uint8), "RGB").resize((W, H), Image.BILINEAR)
        img = ImageChops.add(img, amb_img)
        if wall:
            bd = ImageDraw.Draw(img)
            for (bx, by, br, sp, ph) in self._bokeh:
                x = ((bx + t * sp * 0.15) % 1.0) * W
                y = ((by - t * sp * 0.10) % 1.0) * H
                cc = C[PROFILE_ORDER[int(ph * 11) % 11][0]]
                a = 0.10 + 0.12 * (0.5 + 0.5 * math.sin(t * 0.9 + ph * 9))
                r = br * W
                bd.ellipse((x - r, y - r, x + r, y + r), fill=_scale(_add(cc, (30, 30, 30)), a))

        lap = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lap)
        glow = Image.new("RGB", (W, H), (0, 0, 0))
        g = ImageDraw.Draw(glow)
        s1 = max(1, ss)

        def P(*pts3):
            return [pt(p) for p in pts3]

        def poly(draw, pts3, fill=None, outline=None, width=1):
            draw.polygon(P(*pts3), fill=fill, outline=outline, width=width) if outline else draw.polygon(P(*pts3), fill=fill)

        # floor bass halo (below the laptop)
        pc = C["Pad"]
        fx, fy = pt((0, -T_, 0.6))
        sx = abs(pt((W_ * 1.15, -T_, 0.6))[0] - fx)
        hr = sx * 0.28
        g.ellipse((fx - sx, fy - hr * 0.6, fx + sx, fy + hr * 1.5), fill=_scale(pc, 0.14 + 0.34 * bass))

        # ------------------------------------------------------------- lid
        lb = [(-W_, 0, D_), (W_, 0, D_), (W_, hc, D_ + hs), (-W_, hc, D_ + hs)]
        poly(g, lb, fill=_scale(C["Lid"], 0.55))
        poly(d, lb, fill=(13, 15, 20, 255), outline=(52, 58, 72, 255), width=2 * s1)

        def lidp(u, v):
            return (-W_ + 2 * W_ * u, hc * v, D_ + hs * v)
        sq = [lidp(0.028, 0.955), lidp(0.972, 0.955), lidp(0.972, 0.075), lidp(0.028, 0.075)]
        dst = P(*sq)
        xs_, ys_ = zip(*dst)
        bx0, by0 = int(max(0, min(xs_) - 2)), int(max(0, min(ys_) - 2))
        bx1, by1 = int(min(W, max(xs_) + 3)), int(min(H, max(ys_) + 3))
        if bx1 > bx0 + 4 and by1 > by0 + 4:
            stex = self._screen_tex(C, t, bars, bass, (int(680), int(400)))
            local = [(x - bx0, y - by0) for x, y in dst]
            try:
                co = _coeffs(local, stex.size)
                warped = stex.transform((bx1 - bx0, by1 - by0), Image.PERSPECTIVE, tuple(co), Image.BILINEAR)
                mask = Image.new("L", (bx1 - bx0, by1 - by0), 0)
                ImageDraw.Draw(mask).polygon(local, fill=255)
                lap.paste(warped, (bx0, by0), mask)
                # screen glass glare
                d.line([pt(lidp(0.06, 0.93)), pt(lidp(0.30, 0.93))], fill=(255, 255, 255, 40), width=1 * s1)
            except Exception:
                pass
        # lid rim light (alienhead light leaking around the lid)
        rim = C["Lid"]
        rimc = _add(_scale(rim, 0.9), (8, 8, 8))
        for a_, b_ in ((lb[3], lb[2]), (lb[0], lb[3]), (lb[1], lb[2])):
            d.line([pt(a_), pt(b_)], fill=(*rimc, 255), width=2 * s1)
            g.line([pt(a_), pt(b_)], fill=rimc, width=5 * s1)
        # Alienhead emblem glowing above the screen
        ex, ey = pt(lidp(0.5, 0.995))
        er = max(3, 0.011 * W)
        em = [(ex, ey - er * 1.4), (ex + er, ey - er * 0.2), (ex + er * 0.6, ey + er), (ex, ey + er * 1.3), (ex - er * 0.6, ey + er), (ex - er, ey - er * 0.2)]
        d.polygon(em, fill=(*_add(rim, (30, 30, 30)), 255))
        g.polygon(em, fill=_scale(rim, 1.0))

        # ------------------------------------------------------------ deck
        left = [(-W_, 0, 0), (-W_, -T_, 0), (-W_, -T_, D_), (-W_, 0, D_)]
        right = [(W_, 0, 0), (W_, -T_, 0), (W_, -T_, D_), (W_, 0, D_)]
        front = [(-W_, 0, 0), (W_, 0, 0), (W_, -T_, 0), (-W_, -T_, 0)]
        poly(d, left, fill=(14, 16, 21, 255))
        poly(d, right, fill=(14, 16, 21, 255))
        poly(d, front, fill=(30, 34, 43, 255), outline=(70, 78, 95, 255), width=1 * s1)
        top = [(-W_, 0, 0), (W_, 0, 0), (W_, 0, D_), (-W_, 0, D_)]
        poly(d, top, fill=(21, 24, 31, 255), outline=(48, 54, 68, 255), width=2 * s1)
        # chrome front lip
        d.line([pt((-W_, 0, 0)), pt((W_, 0, 0))], fill=(120, 130, 150, 255), width=1 * s1)
        # keyboard well
        well = [(-7.75, 0.02, 4.55), (7.75, 0.02, 4.55), (7.75, 0.02, 9.9), (-7.75, 0.02, 9.9)]
        poly(d, well, fill=(8, 9, 13, 255), outline=(36, 41, 53, 255), width=1 * s1)

        polys = {}

        def rect3(x0, x1, z0, z1, y=0.03):
            return [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]

        base_key = (24, 27, 35)
        for name, (x0, x1, z0, z1, cols, rows) in KEY_ZONES.items():
            col = C[name]
            k = lit[name]
            cw, rh = (x1 - x0) / cols, (z1 - z0) / rows
            for r_ in range(rows):
                for c_ in range(cols):
                    shim = 0.80 + 0.20 * math.sin(t * 2.4 + c_ * 0.7 + r_ * 1.3)
                    kx0, kx1 = x0 + c_ * cw + cw * 0.08, x0 + (c_ + 1) * cw - cw * 0.08
                    kz0, kz1 = z0 + r_ * rh + rh * 0.10, z0 + (r_ + 1) * rh - rh * 0.10
                    fill = _add(base_key, _scale(col, 0.95 * shim))
                    poly(d, rect3(kx0, kx1, kz0, kz1, 0.08), fill=(*fill, 255))
                    # lit top edge = 3D keycap bevel
                    d.line([pt((kx0, 0.08, kz0)), pt((kx1, 0.08, kz0))], fill=(*_add(fill, (38, 38, 42)), 255), width=1)
            poly(g, rect3(x0, x1, z0, z1, 0.08), fill=_scale(col, 0.85))
            polys[name] = P(*rect3(x0, x1, z0, z1, 0.08))
        # space-bar style row hint under the keys is omitted; touchpad = BASS
        padr = rect3(-3.3, 3.3, 0.85, 3.75)
        pk = lit["Pad"]
        poly(d, padr, fill=(*_add((11, 13, 18), _scale(C["Pad"], 0.22 + 0.42 * pk)), 255), outline=(*_add(_scale(C["Pad"], 0.9), (20, 20, 20)), 255), width=2 * s1)
        inner = rect3(-2.7, 2.7, 1.25, 3.35, 0.05)
        poly(d, inner, fill=(*_add((11, 13, 18), _scale(C["Pad"], 0.12 + 0.46 * pk)), 255))
        poly(g, padr, fill=_scale(C["Pad"], 1.0))
        polys["Pad"] = P(*padr)
        # power button (alienhead)
        pw = C["Power"]
        pcx, pcz, pr = 0.0, 10.4, 0.62
        oct_ = [(pcx + pr * math.cos(a), 0.06, pcz + pr * math.sin(a) * 0.8) for a in [i * math.pi / 4 + math.pi / 8 for i in range(8)]]
        poly(d, oct_, fill=(*_add((20, 22, 28), _scale(pw, 0.95)), 255), outline=(60, 66, 80, 255), width=1 * s1)
        poly(g, oct_, fill=_scale(pw, 1.0))
        polys["Power"] = P(*oct_)
        # hinge logo bar
        lg = rect3(-2.7, 2.7, 10.95, 11.3, 0.05)
        poly(d, lg, fill=(*_add((16, 18, 24), _scale(C["Logo"], 0.95)), 255))
        poly(g, lg, fill=_scale(C["Logo"], 0.9))
        polys["Logo"] = P(*lg)
        # side strips
        for nm, x0, x1 in (("L-Strip", -8.5, -8.12), ("R-Strip", 8.12, 8.5)):
            r3 = rect3(x0, x1, 0.4, 11.0, 0.04)
            poly(d, r3, fill=(*_add((18, 20, 26), _scale(C[nm], 0.95)), 255))
            poly(g, r3, fill=_scale(C[nm], 0.95))
            polys[nm] = P(*r3)
        polys["Lid"] = P(*sq)

        if selected and selected in polys:
            d.line(polys[selected] + [polys[selected][0]], fill=(255, 255, 255, 255), width=3 * s1)
        if overrides:
            for nm in overrides:
                if nm in polys and nm != selected:
                    d.line(polys[nm] + [polys[nm][0]], fill=(255, 51, 85, 255), width=2 * s1)

        self.polys = {k: [(x / ss, y / ss) for x, y in v] for k, v in polys.items()}

        # ------------------------------------------------------- composite
        if wall:
            fl = pt((0, -T_, 0))[1]
            refl = lap.transpose(Image.FLIP_TOP_BOTTOM)
            off = int(2 * fl - H)
            fade = Image.linear_gradient("L").resize((W, H)).transpose(Image.FLIP_TOP_BOTTOM)
            rm = refl.split()[3].point(lambda v: int(v * 0.30))
            sh_ = Image.new("L", (W, H), 0)
            sh_.paste(rm, (0, 0))
            refl_l = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            refl_l.paste(refl, (0, off), None)
            ra = refl_l.split()[3]
            # fade reflection with distance below floor line
            grad = Image.new("L", (W, H), 0)
            gp = np.zeros((H, 1), np.float32)
            ys = np.arange(H)
            gp[:, 0] = np.clip(1.0 - (ys - fl) / (H * 0.30), 0, 1) * (ys > fl) * 0.30
            grad = Image.fromarray((np.repeat(gp, W, axis=1) * 255).astype(np.uint8), "L")
            refl_l.putalpha(ImageChops.multiply(ra, grad))
            img = img.convert("RGBA")
            img.alpha_composite(refl_l)
            img = img.convert("RGB")
        img = img.convert("RGBA")
        img.alpha_composite(lap)
        img = img.convert("RGB")
        bl = _bloom(glow, 0.55, 0.60)
        img = ImageChops.add(img, bl)
        if wall:
            dd = ImageDraw.Draw(img)
            f1, f2 = _font(int(H * 0.028)), _font(int(H * 0.017))
            cap = caption or "ALIENWARE 17 R3  ·  LIVE LIGHT SYNC"
            tw = dd.textlength(cap, font=f2)
            dd.text(((W - tw) / 2, H * 0.915), cap, font=f2, fill=(150, 160, 180))
            title = "ZETICUZ  AI RGB SYNC"
            tw = dd.textlength(title, font=f1)
            dd.text(((W - tw) / 2, H * 0.935 - 0.0), title, font=f1, fill=(255, 255, 255))
        if ss != 1:
            img = img.resize((w, h), Image.LANCZOS)
        return img
