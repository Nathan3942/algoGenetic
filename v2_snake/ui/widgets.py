"""Couleurs, polices et petits composants de dessin (texte, barres, graphiques, réseau)."""
from __future__ import annotations

import colorsys
from functools import lru_cache

import numpy as np
import pygame

BG = (20, 22, 27)
PANEL = (28, 31, 38)
PANEL_2 = (36, 40, 49)
BORDER = (58, 63, 75)
TEXT = (228, 230, 235)
DIM = (150, 156, 168)
ACCENT = (240, 200, 90)
GOOD = (110, 210, 130)
BAD = (235, 100, 90)
PREY = (95, 205, 125)
PREY_DIM = (60, 130, 85)
PRED = (235, 95, 85)
PRED_DIM = (150, 65, 60)
EXTRA = (110, 160, 240)

TERRAIN_COLORS = [(62, 78, 52), (36, 64, 40), (50, 60, 72)]      # plaine, forêt, marais
ROCK = (112, 106, 100)
ROCK_EDGE = (80, 76, 72)
FOOD = (175, 235, 95)


@lru_cache(maxsize=None)
def font(size: int, bold: bool = False) -> pygame.font.Font:
    f = pygame.font.SysFont("dejavusans,liberationsans,arial,freesans", size, bold=bold)
    return f


def text(surf, s: str, pos, size=15, color=TEXT, bold=False, anchor="topleft") -> pygame.Rect:
    img = font(size, bold).render(str(s), True, color)
    r = img.get_rect(**{anchor: pos})
    surf.blit(img, r)
    return r


def wrap(s: str, size: int, width: int, bold=False) -> list[str]:
    f = font(size, bold)
    lines, cur = [], ""
    for word in s.split(" "):
        test = f"{cur} {word}".strip()
        if f.size(test)[0] <= width or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def bar(surf, rect, frac, color, bg=PANEL_2):
    rect = pygame.Rect(rect)
    pygame.draw.rect(surf, bg, rect, border_radius=3)
    fr = rect.copy()
    fr.width = int(rect.width * max(0.0, min(1.0, frac)))
    if fr.width:
        pygame.draw.rect(surf, color, fr, border_radius=3)


def lerp(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def creature_color(hue: float, is_pred: bool, energy_frac: float = 1.0):
    h = (0.93 + hue * 0.14) % 1.0 if is_pred else 0.22 + hue * 0.33
    v = 0.55 + 0.45 * max(0.0, min(1.0, energy_frac))
    r, g, b = colorsys.hsv_to_rgb(h, 0.75, v)
    return int(r * 255), int(g * 255), int(b * 255)


def signed(v: float, fmt="{:+.0f}", invert=False):
    good = v >= 0 if not invert else v <= 0
    return fmt.format(v), (GOOD if good else BAD) if abs(v) > 1e-9 else DIM


# ---------------------------------------------------------------------- graphique
def nice_num(v):
    if v >= 10000:
        return f"{v / 1000:.0f}k"
    if v >= 1000:
        return f"{v / 1000:.1f}k"
    if abs(v) >= 10:
        return f"{v:.0f}"
    return f"{v:.2f}".rstrip("0").rstrip(".") if v else "0"


def line_chart(surf, rect, series, title="", xs=None, y_min=None, y_max=None, legend=True, small=False):
    """series : liste de (valeurs, couleur, libellé). xs : valeurs de l'axe x (numéros de génération)."""
    rect = pygame.Rect(rect)
    pygame.draw.rect(surf, PANEL, rect, border_radius=6)
    pygame.draw.rect(surf, BORDER, rect, 1, border_radius=6)
    fs = 12 if small else 14
    if title:
        text(surf, title, (rect.x + 10, rect.y + 6), fs + 1, TEXT, bold=True)
    top = rect.y + (24 if title else 8) + (0 if small else 6)
    left = rect.x + (38 if small else 50)
    plot = pygame.Rect(left, top, rect.right - left - 12, rect.bottom - top - (20 if small else 28))
    if plot.width < 20 or plot.height < 20:
        return

    vals = [v for s in series for v in s[0] if v is not None]
    if not vals:
        text(surf, "pas encore de données", plot.center, fs, DIM, anchor="center")
        return
    lo = min(vals) if y_min is None else y_min
    hi = max(vals) if y_max is None else y_max
    if hi - lo < 1e-9:
        hi = lo + 1
    n = max(len(s[0]) for s in series)
    xs = xs or list(range(1, n + 1))

    # Grille + axe y.
    for i in range(4):
        y = plot.bottom - plot.height * i / 3
        pygame.draw.line(surf, PANEL_2, (plot.left, y), (plot.right, y))
        text(surf, nice_num(lo + (hi - lo) * i / 3), (plot.left - 6, y), fs - 2, DIM, anchor="midright")
    # Axe x : quelques graduations.
    ticks = sorted({0, n - 1, *[int(round(k * (n - 1) / 4)) for k in range(1, 4)]}) if n > 1 else [0]
    for i in ticks:
        x = plot.left + (plot.width * i / (n - 1) if n > 1 else plot.width / 2)
        text(surf, str(xs[i]), (x, plot.bottom + 4), fs - 2, DIM, anchor="midtop")

    def to_xy(i, v):
        x = plot.left + (plot.width * i / (n - 1) if n > 1 else plot.width / 2)
        y = plot.bottom - (v - lo) / (hi - lo) * plot.height
        return x, y

    for values, color, _label in series:
        pts = [to_xy(i, v) for i, v in enumerate(values) if v is not None]
        if len(pts) > 1:
            pygame.draw.lines(surf, color, False, pts, 2)
        for p in pts[-1:]:
            pygame.draw.circle(surf, color, p, 3)

    if legend:
        x = rect.right - 10
        for values, color, label in reversed(series):
            r = text(surf, label, (x, rect.y + 7), fs - 1, DIM, anchor="topright")
            pygame.draw.line(surf, color, (r.left - 16, r.centery), (r.left - 4, r.centery), 3)
            x = r.left - 24


# ---------------------------------------------------------------------- réseau
def draw_network(surf, rect, w1, w2, inputs=None, hidden=None, outputs=None,
                 in_labels=None, out_labels=None):
    rect = pygame.Rect(rect)
    lab_w = 92 if in_labels else 0
    out_w = 58 if out_labels else 0
    n_in, n_h, n_out = w1.shape[1] - 1, w1.shape[0], w2.shape[0]
    xs = [rect.x + lab_w + 8, rect.centerx + (lab_w - out_w) // 2, rect.right - out_w - 8]

    def col(n, x):
        step = rect.height / (n + 1)
        return [(x, rect.y + step * (i + 1)) for i in range(n)]

    pin, ph, pout = col(n_in, xs[0]), col(n_h, xs[1]), col(n_out, xs[2])
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    o0 = rect.topleft
    for h in range(n_h):
        for i in range(n_in):
            _edge(layer, o0, pin[i], ph[h], w1[h, i])
    for o in range(n_out):
        for h in range(n_h):
            _edge(layer, o0, ph[h], pout[o], w2[o, h])
    surf.blit(layer, o0)

    r = max(3, min(7, int(rect.height / (2.6 * (max(n_in, n_h) + 1)))))
    for pts, acts in ((pin, inputs), (ph, hidden), (pout, outputs)):
        for i, p in enumerate(pts):
            a = 0.0 if acts is None else float(np.clip(acts[i], -1, 1))
            c = lerp(PANEL_2, GOOD, a) if a >= 0 else lerp(PANEL_2, BAD, -a)
            pygame.draw.circle(surf, c, p, r)
            pygame.draw.circle(surf, DIM, p, r, 1)
    if in_labels:
        for p, s in zip(pin, in_labels):
            text(surf, s, (p[0] - r - 4, p[1]), 11, DIM, anchor="midright")
    if out_labels:
        for p, s in zip(pout, out_labels):
            text(surf, s, (p[0] + r + 4, p[1]), 11, DIM, anchor="midleft")


def _edge(layer, o0, a, b, w):
    a = (a[0] - o0[0], a[1] - o0[1])
    b = (b[0] - o0[0], b[1] - o0[1])
    alpha = int(min(1.0, abs(w) / 3) * 170) + 15
    color = (*GOOD, alpha) if w > 0 else (*BAD, alpha)
    pygame.draw.line(layer, color, a, b, 2 if abs(w) > 2 else 1)
