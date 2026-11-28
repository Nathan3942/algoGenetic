"""Stats affichées à la fin de chaque génération."""
from __future__ import annotations

import pygame

import config
from . import widgets as W
from .renderer import hue_color


def draw_generation_overlay(screen, view: pygame.Rect, st: dict, prev: dict | None,
                            remaining: float, hold: bool, is_last: bool):
    shade = pygame.Surface(view.size, pygame.SRCALPHA)
    shade.fill((10, 12, 16, 175))
    screen.blit(shade, view.topleft)

    w, h = min(840, view.width - 40), min(560, view.height - 40)
    box = pygame.Rect(0, 0, w, h)
    box.center = view.center
    pygame.draw.rect(screen, W.PANEL, box, border_radius=10)
    pygame.draw.rect(screen, W.BORDER, box, 1, border_radius=10)
    x, y = box.x + 24, box.y + 18
    W.text(screen, f"Génération {st['gen']} terminée", (x, y), 24, W.TEXT, bold=True)
    W.text(screen, f"{st['ticks']} ticks", (box.right - 24, y + 6), 14, W.DIM, anchor="topright")
    y += 50

    colw = (w - 48 - 30) // 2
    cy = y

    def row(name, value, delta=None, fmt="{:+.0f}", invert=False):
        nonlocal cy
        W.text(screen, name, (x, cy), 14, W.DIM)
        W.text(screen, value, (x + colw - 70, cy), 14, W.TEXT, bold=True, anchor="topright")
        if delta is not None:
            d, c = W.signed(delta, fmt, invert)
            W.text(screen, d, (x + colw, cy), 13, c, anchor="topright")
        cy += 23

    p = prev
    dlt = lambda k: (st[k] - p[k]) if p else None
    row("Survivants", f"{st['survivors']} / {st['count']}", dlt("survivors"))
    row("Fitness max", f"{st['fit_max']:.0f}", dlt("fit_max"))
    row("Fitness moyenne", f"{st['fit_mean']:.1f}", dlt("fit_mean"), "{:+.1f}")
    row("Longueur max", f"{st['len_max']:.0f}", dlt("len_max"))
    row("Longueur moyenne", f"{st['len_mean']:.1f}", dlt("len_mean"), "{:+.1f}")
    row("Durée de vie moy.", f"{st['mean_age']:.0f}", dlt("mean_age"))
    row("Kills", f"{st['kills']}", dlt("kills"))
    row("Boost utilisé", f"{100 * st['boost']:.0f} %",
        (100 * (st["boost"] - p["boost"])) if p else None)
    d = st["deaths"]
    W.text(screen, "Morts", (x, cy), 14, W.DIM)
    W.text(screen, f"mur {d['mur']} · collision {d['collision']} · suicide {d['suicide']} · famine {d['famine']}",
           (x + colw, cy + 1), 13, W.TEXT, anchor="topright")
    cy += 23
    cy += 8
    W.text(screen, "Gènes moyens", (x, cy), 15, W.TEXT, bold=True)
    cy += 24
    for t, (lo, hi) in config.TRAITS.items():
        v = st["traits"][t]
        fmt = "{:.3f}" if hi < 1 else "{:.2f}" if hi < 10 else "{:.0f}"
        W.text(screen, t, (x, cy), 13, W.DIM)
        W.bar(screen, (x + 80, cy + 5, colw - 230, 6), (v - lo) / (hi - lo), W.EXTRA)
        W.text(screen, fmt.format(v), (x + colw - 70, cy), 13, W.TEXT, anchor="topright")
        if p:
            dv = v - p["traits"][t]
            dd, c = W.signed(dv, "{:+" + fmt[2:])
            W.text(screen, dd, (x + colw, cy), 12, c, anchor="topright")
        cy += 20

    tx = x + colw + 30
    ty = y
    W.text(screen, "Top 5 de la génération", (tx, ty), 16, W.TEXT, bold=True)
    ty += 28
    for k, label in ((0, "#"), (40, "serpent"), (140, "fitness"), (215, "long."), (275, "kills")):
        W.text(screen, label, (tx + k, ty), 12, W.DIM)
    ty += 20
    for rank, t in enumerate(st["top"], 1):
        W.text(screen, f"{rank}", (tx, ty), 14, W.ACCENT if rank == 1 else W.TEXT, bold=rank == 1)
        pygame.draw.circle(screen, hue_color(round(t["hue"], 2)), (tx + 46, ty + 9), 6)
        W.text(screen, f"#{t['id']}" + ("" if t["alive"] else " (mort)"), (tx + 58, ty), 14, W.TEXT)
        W.text(screen, f"{t['fit']:.0f}", (tx + 140, ty), 14, W.TEXT)
        W.text(screen, f"{t['len']:.0f}", (tx + 215, ty), 14, W.TEXT)
        W.text(screen, f"{t['kills']}", (tx + 275, ty), 14, W.TEXT)
        ty += 26

    nxt = "résumé final" if is_last else "génération suivante"
    msg = f"Espace : {nxt}" if hold else f"{nxt.capitalize()} dans {max(0, remaining):.0f} s  ·  Espace : continuer  ·  P : garder affiché"
    W.text(screen, msg, (box.centerx, box.bottom - 26), 14, W.ACCENT, anchor="center")
