"""Résumé final : courbes, champion, faits marquants."""
from __future__ import annotations

import pygame

from snakegen.genome import INPUT_NAMES, OUTPUT_NAMES
import config
from . import widgets as W
from .renderer import hue_color

PAGES = ["Courbes", "Gènes", "Champion", "Faits marquants"]


class SummaryScreen:
    def __init__(self):
        self.page = 0

    def key(self, k):
        if k in (pygame.K_RIGHT, pygame.K_d):
            self.page = (self.page + 1) % len(PAGES)
        elif k in (pygame.K_LEFT, pygame.K_q, pygame.K_a):
            self.page = (self.page - 1) % len(PAGES)
        elif pygame.K_1 <= k < pygame.K_1 + len(PAGES):
            self.page = k - pygame.K_1

    def draw(self, screen, history, champion, facts, message=""):
        screen.fill(W.BG)
        sw, sh = screen.get_size()
        W.text(screen, "Résumé de l'évolution", (28, 18), 26, W.TEXT, bold=True)
        if history:
            W.text(screen, f"{len(history)} générations · {history[0]['count']} serpents par partie", (30, 54), 14, W.DIM)
        x = sw - 28
        for i in reversed(range(len(PAGES))):
            label = f"{i + 1}. {PAGES[i]}"
            tw = W.font(15, True).size(label)[0] + 24
            r = pygame.Rect(x - tw, 22, tw, 32)
            pygame.draw.rect(screen, W.PANEL_2 if i == self.page else W.PANEL, r, border_radius=6)
            if i == self.page:
                pygame.draw.rect(screen, W.ACCENT, r, 1, border_radius=6)
            W.text(screen, label, r.center, 15, W.ACCENT if i == self.page else W.DIM, bold=i == self.page, anchor="center")
            x = r.left - 8
        area = pygame.Rect(28, 84, sw - 56, sh - 84 - 44)
        [self._curves, self._genes, self._champion, self._facts][self.page](screen, area, history, champion, facts)
        W.text(screen, "<- / -> ou 1-4 : pages   ·   R : rejouer le champion   ·   S : sauvegarder   ·   Échap : quitter",
               (sw // 2, sh - 22), 13, W.DIM, anchor="center")
        if message:
            W.text(screen, message, (28, sh - 22), 13, W.ACCENT, anchor="midleft")

    def _curves(self, screen, a, history, champion, facts):
        xs = [h["gen"] for h in history]
        hw, hh = (a.width - 16) // 2, (a.height - 16) // 2
        g = lambda k: [h[k] for h in history]
        W.line_chart(screen, (a.x, a.y, hw, hh), [(g("fit_max"), W.PREY, "max"), (g("fit_mean"), W.PREY_DIM, "moyenne")],
                     title="Fitness", xs=xs)
        W.line_chart(screen, (a.x + hw + 16, a.y, hw, hh),
                     [(g("len_max"), W.EXTRA, "max"), (g("len_mean"), (70, 100, 160), "moyenne")],
                     title="Longueur atteinte (segments)", xs=xs)
        W.line_chart(screen, (a.x, a.y + hh + 16, hw, hh),
                     [([h["deaths"]["mur"] for h in history], W.BAD, "mur"),
                      ([h["deaths"]["collision"] for h in history], W.ACCENT, "collision"),
                      ([h["deaths"]["suicide"] for h in history], W.PRED_DIM, "suicide"),
                      ([h["deaths"]["famine"] for h in history], W.EXTRA, "famine"),
                      ([h["survivors"] for h in history], W.GOOD, "survivants")],
                     title="Morts et survivants par partie", xs=xs, y_min=0)
        W.line_chart(screen, (a.x + hw + 16, a.y + hh + 16, hw, hh),
                     [(g("kills"), W.PRED, "kills"),
                      ([100 * h["boost"] for h in history], W.EXTRA, "boost (% du temps)")],
                     title="Kills par partie et usage du boost", xs=xs, y_min=0)

    def _genes(self, screen, a, history, champion, facts):
        xs = [h["gen"] for h in history]
        hw, hh = (a.width - 16) // 2, (a.height - 16) // 2
        names = list(config.TRAITS)
        for k, t in enumerate(names):
            lo, hi = config.TRAITS[t]
            r = (a.x + (k % 2) * (hw + 16), a.y + (k // 2) * (hh + 16), hw, hh)
            m = [h["traits"][t] for h in history]
            b = [h["traits_best"][t] for h in history]
            W.line_chart(screen, r, [(m, W.EXTRA, "moyenne"), (b, W.ACCENT, "meilleur")],
                         title=f"{t} : {m[0]:.3g} -> {m[-1]:.3g}  (plage {lo:g} à {hi:g})", xs=xs, y_min=lo, y_max=hi)
        r = pygame.Rect(a.x + hw + 16, a.y + hh + 16, hw, hh)
        pygame.draw.rect(screen, W.PANEL, r, border_radius=6)
        pygame.draw.rect(screen, W.BORDER, r, 1, border_radius=6)
        lines = ["Chaque gène a un prix : le serpent perd un peu de longueur à chaque tick",
                 "(métabolisme), d'autant plus que sa vision, sa vitesse et son agilité sont élevées.",
                 "Sous " + str(config.MIN_LEN) + " segments, il meurt de famine.", "",
                 "vision : portée des 16 capteurs (nourriture / danger)",
                 "vitesse : déplacement hors boost (le boost la multiplie par " + f"{config.BOOST_MULT:g})",
                 "agilité : virage max par tick ; trop agile = risque de se mordre (suicide)"]
        for i, line in enumerate(lines):
            W.text(screen, line, (r.x + 16, r.y + 16 + i * 22), 14, W.TEXT if i < 3 else W.DIM)

    def _champion(self, screen, a, history, c, facts):
        pygame.draw.rect(screen, W.PANEL, a, border_radius=8)
        pygame.draw.rect(screen, W.BORDER, a, 1, border_radius=8)
        x, y = a.x + 20, a.y + 16
        if not c:
            W.text(screen, "Pas de champion.", (x, y), 16, W.DIM)
            return
        pygame.draw.circle(screen, hue_color(round(c["genome"].hue, 2)), (x + 10, y + 13), 10)
        W.text(screen, f"Champion : génération {c['gen']}  ·  fitness {c['fitness']:.0f}", (x + 30, y), 20, W.TEXT, bold=True)
        fin = "vivant à la fin" if c["survived"] else f"mort ({c['cause']}) au tick {c['age']}"
        W.text(screen, f"Longueur max {c['len']:.0f}  ·  {c['kills']} kill(s)  ·  boost {100 * c['boost']:.0f} % du temps  ·  {fin}",
               (x + 30, y + 30), 14, W.DIM)
        gt = c.get("traits", {})
        W.text(screen, "Gènes : " + "  ·  ".join(f"{k} {v:.3g}" for k, v in gt.items()), (x + 30, y + 50), 14, W.EXTRA)
        y += 22
        W.text(screen, "Cerveau : entrées = 8 secteurs nourriture + 8 secteurs danger (0° = devant), longueur, distance au centre. "
                       "Vert = poids positif, rouge = négatif.", (x, y + 58), 13, W.DIM)
        W.draw_network(screen, (a.x + 60, y + 84, a.width - 140, a.bottom - y - 96), c["genome"].w1, c["genome"].w2,
                       in_labels=INPUT_NAMES, out_labels=OUTPUT_NAMES)

    def _facts(self, screen, a, history, champion, facts):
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
