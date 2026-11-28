"""Écran de résumé final : courbes, traits, champions, faits marquants."""
from __future__ import annotations

import pygame

import config
from algogen.genome import INPUT_NAMES, OUTPUT_NAMES
from algogen.stats import SHOWN_TRAITS
from . import widgets as W

PAGES = ["Courbes", "Traits", "Champions", "Faits marquants"]


class SummaryScreen:
    def __init__(self):
        self.page = 0

    def key(self, k):
        if k in (pygame.K_RIGHT, pygame.K_d):
            self.page = (self.page + 1) % len(PAGES)
        elif k in (pygame.K_LEFT, pygame.K_q, pygame.K_a):
            self.page = (self.page - 1) % len(PAGES)
        elif pygame.K_1 <= k <= pygame.K_4:
            self.page = k - pygame.K_1

    def draw(self, screen, history, champions, facts, message=""):
        screen.fill(W.BG)
        sw, sh = screen.get_size()
        W.text(screen, "Résumé de l'évolution", (28, 18), 26, W.TEXT, bold=True)
        if history:
            W.text(screen, f"{len(history)} générations · {history[0]['prey']['count']} proies · "
                           f"{history[0]['pred']['count']} prédateurs", (30, 54), 14, W.DIM)
        # Onglets.
        x = sw - 28
        for i in reversed(range(len(PAGES))):
            label = f"{i + 1}. {PAGES[i]}"
            tw = W.font(15, True).size(label)[0] + 24
            r = pygame.Rect(x - tw, 22, tw, 32)
            pygame.draw.rect(screen, W.PANEL_2 if i == self.page else W.PANEL, r, border_radius=6)
            if i == self.page:
                pygame.draw.rect(screen, W.ACCENT, r, 1, border_radius=6)
            W.text(screen, label, r.center, 15, W.ACCENT if i == self.page else W.DIM, bold=i == self.page,
                   anchor="center")
            x = r.left - 8

        area = pygame.Rect(28, 84, sw - 56, sh - 84 - 44)
        [self._curves, self._traits, self._champions, self._facts][self.page](screen, area, history, champions, facts)

        W.text(screen, "<- / -> ou 1-4 : pages   ·   R : rejouer les champions   ·   S : sauvegarder   ·   Échap : quitter",
               (sw // 2, sh - 22), 13, W.DIM, anchor="center")
        if message:
            W.text(screen, message, (28, sh - 22), 13, W.ACCENT, anchor="midleft")

    # ------------------------------------------------------------------ pages
    def _curves(self, screen, a, history, champions, facts):
        xs = [h["gen"] for h in history]
        hw = (a.width - 16) // 2
        hh = (a.height - 16) // 2
        for j, (key, c, cd, label) in enumerate((("prey", W.PREY, W.PREY_DIM, "Fitness des proies"),
                                                ("pred", W.PRED, W.PRED_DIM, "Fitness des prédateurs"))):
            W.line_chart(screen, (a.x + j * (hw + 16), a.y, hw, hh),
                         [([h[key]["fit_max"] for h in history], c, "max"),
                          ([h[key]["fit_mean"] for h in history], cd, "moyenne")],
                         title=label, xs=xs)
        pct = lambda h, k: 100 * h[k]["survivors"] / max(1, h[k]["count"])
        W.line_chart(screen, (a.x, a.y + hh + 16, hw, hh),
                     [([pct(h, "prey") for h in history], W.PREY, "proies"),
                      ([pct(h, "pred") for h in history], W.PRED, "prédateurs")],
                     title="Survivants en fin de génération (%)", xs=xs, y_min=0, y_max=100)
        W.line_chart(screen, (a.x + hw + 16, a.y + hh + 16, hw, hh),
                     [([h["prey"]["eaten"] for h in history], W.PREY, "nourriture (proies)"),
                      ([h["pred"]["eaten"] for h in history], W.PRED, "proies (prédateurs)")],
                     title="Repas par génération", xs=xs, y_min=0)

    def _traits(self, screen, a, history, champions, facts):
        xs = [h["gen"] for h in history]
        items = SHOWN_TRAITS + ["morts"]
        cols, rows = 3, 2
        cw, ch = (a.width - 16 * (cols - 1)) // cols, (a.height - 16 * (rows - 1)) // rows
        for k, t in enumerate(items):
            r = pygame.Rect(a.x + (k % cols) * (cw + 16), a.y + (k // cols) * (ch + 16), cw, ch)
            if t == "morts":
                W.line_chart(screen, r, [([h["prey"]["deaths"]["faim"] for h in history], W.EXTRA, "faim"),
                                         ([h["prey"]["deaths"]["mangé"] for h in history], W.PRED, "mangé"),
                                         ([h["prey"]["deaths"]["climat"] for h in history], W.ACCENT, "climat")],
                             title="Causes de mort des proies", xs=xs, y_min=0, small=True)
                continue
            lo, hi = config.TRAITS[t]
            p = [h["prey"]["traits"][t] for h in history]
            d = [h["pred"]["traits"][t] for h in history]
            title = f"{t} : proies {p[0]:.2f} -> {p[-1]:.2f} · préd. {d[0]:.2f} -> {d[-1]:.2f}" if p else t
            W.line_chart(screen, r, [(p, W.PREY, ""), (d, W.PRED, "")], title=title, xs=xs,
                         y_min=lo, y_max=hi, legend=False, small=True)

    def _champions(self, screen, a, history, champions, facts):
        hw = (a.width - 16) // 2
        for j, (key, col, label) in enumerate((("prey", W.PREY, "Champion des proies"),
                                              ("pred", W.PRED, "Champion des prédateurs"))):
            r = pygame.Rect(a.x + j * (hw + 16), a.y, hw, a.height)
            pygame.draw.rect(screen, W.PANEL, r, border_radius=8)
            pygame.draw.rect(screen, W.BORDER, r, 1, border_radius=8)
            x, y = r.x + 18, r.y + 14
            W.text(screen, label, (x, y), 20, col, bold=True)
            c = champions.get(key)
            if not c:
                W.text(screen, "aucun", (x, y + 34), 14, W.DIM)
                continue
            y += 32
            what = "proies mangées" if key == "pred" else "nourritures mangées"
            fin = "vivant à la fin" if c["survived"] else f"mort après {c['age']} ticks"
            W.text(screen, f"Génération {c['gen']}  ·  fitness {c['fitness']:.0f}", (x, y), 15, W.TEXT)
            W.text(screen, f"{c['eaten']} {what}  ·  {fin}", (x, y + 20), 14, W.DIM)
            y += 50
            for t in SHOWN_TRAITS:
                lo, hi = config.TRAITS[t]
                v = c["traits"][t]
                W.text(screen, t, (x, y), 13, W.DIM)
                W.bar(screen, (x + 90, y + 5, r.width - 200, 7), (v - lo) / (hi - lo), col)
                W.text(screen, f"{v:.2f}", (r.right - 18, y), 13, W.TEXT, anchor="topright")
                y += 21
            y += 8
            W.text(screen, "Cerveau (vert = poids positif, rouge = négatif)", (x, y), 13, W.DIM)
            g = c["genome"]
            W.draw_network(screen, (r.x + 8, y + 18, r.width - 16, r.bottom - y - 26), g.w1, g.w2,
                           in_labels=INPUT_NAMES, out_labels=OUTPUT_NAMES)

    def _facts(self, screen, a, history, champions, facts):
        pygame.draw.rect(screen, W.PANEL, a, border_radius=8)
        pygame.draw.rect(screen, W.BORDER, a, 1, border_radius=8)
        x, y = a.x + 24, a.y + 18
        for f in facts:
            lines = W.wrap(f, 16, a.width - 70)
            if y + 22 * len(lines) > a.bottom - 10:
                break
            pygame.draw.circle(screen, W.ACCENT, (x + 4, y + 10), 3)
            for line in lines:
                W.text(screen, line, (x + 18, y), 16, W.TEXT)
                y += 22
            y += 8
