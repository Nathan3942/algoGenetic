"""Panneau de stats affiché à la fin de chaque génération."""
from __future__ import annotations

import pygame

import config
from algogen.stats import SHOWN_TRAITS
from . import widgets as W

FMT = {"taille": "{:.2f}", "vitesse": "{:.2f}", "vision": "{:.0f}", "champ": "{:.0f}", "temp_pref": "{:.2f}"}
DFMT = {"taille": "{:+.2f}", "vitesse": "{:+.2f}", "vision": "{:+.0f}", "champ": "{:+.0f}", "temp_pref": "{:+.2f}"}


def draw_generation_overlay(screen, view: pygame.Rect, st: dict, prev: dict | None,
                            remaining: float, hold: bool, is_last: bool):
    shade = pygame.Surface(view.size, pygame.SRCALPHA)
    shade.fill((10, 12, 16, 170))
    screen.blit(shade, view.topleft)

    w, h = min(860, view.width - 40), min(560, view.height - 40)
    box = pygame.Rect(0, 0, w, h)
    box.center = view.center
    pygame.draw.rect(screen, W.PANEL, box, border_radius=10)
    pygame.draw.rect(screen, W.BORDER, box, 1, border_radius=10)

    x, y = box.x + 24, box.y + 18
    W.text(screen, f"Génération {st['gen']} terminée", (x, y), 24, W.TEXT, bold=True)
    W.text(screen, f"{st['ticks']} ticks", (box.right - 24, y + 6), 14, W.DIM, anchor="topright")
    y += 46

    colw = (w - 48 - 20) // 2
    for j, (key, col, label, what) in enumerate((("prey", W.PREY, "Proies", "Nourriture mangée"),
                                                ("pred", W.PRED, "Prédateurs", "Proies mangées"))):
        s, p = st[key], prev[key] if prev else None
        cx = x + j * (colw + 20)
        cy = y
        W.text(screen, label, (cx, cy), 18, col, bold=True)
        if s["extinct_tick"] is not None:
            W.text(screen, f"éteints au tick {s['extinct_tick']}", (cx + colw, cy + 3), 13, W.BAD, anchor="topright")
        cy += 30

        def row(name, value, delta=None, fmt="{:+.0f}"):
            nonlocal cy
            W.text(screen, name, (cx, cy), 14, W.DIM)
            r = W.text(screen, value, (cx + colw - 70, cy), 14, W.TEXT, bold=True, anchor="topright")
            if delta is not None:
                d, c = W.signed(delta, fmt)
                W.text(screen, d, (cx + colw, cy), 13, c, anchor="topright")
            cy += 21

        surv = 100 * s["survivors"] / max(1, s["count"])
        row("Survivants", f"{s['survivors']} / {s['count']} ({surv:.0f} %)",
            (s["survivors"] - p["survivors"]) if p else None)
        row("Fitness max", f"{s['fit_max']:.0f}", (s["fit_max"] - p["fit_max"]) if p else None)
        row("Fitness moyenne", f"{s['fit_mean']:.0f}", (s["fit_mean"] - p["fit_mean"]) if p else None)
        row(what, f"{s['eaten']}", (s["eaten"] - p["eaten"]) if p else None)
        row("Âge moyen", f"{s['mean_age']:.0f}", (s["mean_age"] - p["mean_age"]) if p else None)
        d = s["deaths"]
        row("Morts", f"faim {d['faim']} · mangé {d['mangé']} · climat {d['climat']}")
        cy += 10
        W.text(screen, "Traits moyens", (cx, cy), 14, W.TEXT, bold=True)
        cy += 22
        for t in SHOWN_TRAITS:
            lo, hi = config.TRAITS[t]
            v = s["traits"][t]
            W.text(screen, t, (cx, cy), 13, W.DIM)
            W.bar(screen, (cx + 80, cy + 5, colw - 230, 6), (v - lo) / (hi - lo), col)
            W.text(screen, FMT[t].format(v), (cx + colw - 70, cy), 13, W.TEXT, anchor="topright")
            if p:
                dt, c = W.signed(v - p["traits"][t], DFMT[t])
                W.text(screen, dt, (cx + colw, cy), 12, c if abs(v - p["traits"][t]) > 1e-3 else W.DIM, anchor="topright")
            cy += 20

    nxt = "résumé final" if is_last else "génération suivante"
    if hold or remaining <= 0 and config.OVERLAY_SECONDS <= 0:
        msg = f"Espace : {nxt}"
    else:
        msg = f"{nxt.capitalize()} dans {remaining:.0f} s  ·  Espace : continuer  ·  P : garder affiché"
    W.text(screen, msg, (box.centerx, box.bottom - 26), 14, W.ACCENT, anchor="center")
