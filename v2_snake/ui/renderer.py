"""Rendu de l'arène (caméra vue d'ensemble / suivi) + panneau latéral + inspecteur."""
from __future__ import annotations

import colorsys
import math
from functools import lru_cache

import numpy as np
import pygame

import config
from snakegen.arena import Arena, Snake, SECTOR_W
from snakegen.genome import INPUT_NAMES, OUTPUT_NAMES
from . import widgets as W

OUTSIDE = (12, 13, 17)
FLOOR = (24, 27, 34)
GRID_DOT = (40, 45, 56)
EDGE = (200, 70, 70)


@lru_cache(maxsize=256)
def hue_color(h: float, s: float = 0.7, v: float = 0.95):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return int(r * 255), int(g * 255), int(b * 255)


def snake_color(s: Snake, v: float = 0.95):
    return hue_color(round(s.genome.hue, 2), 0.7, v)


class Renderer:
    def __init__(self):
        self.view = pygame.Rect(0, 0, 100, 100)
        self.cam = np.zeros(2)
        self.zoom = 0.3
        self.follow_zoom = 1.0
        self.follow = False
        self.panel_w = config.PANEL_W

    # ------------------------------------------------------------------ caméra
    def layout(self, screen):
        sw, sh = screen.get_size()
        self.view = pygame.Rect(0, 0, max(100, sw - self.panel_w), sh)

    def overview_zoom(self) -> float:
        return min(self.view.width, self.view.height) / (2 * config.ARENA_R + 60)

    def follow_target(self, arena: Arena, selected: int | None):
        if selected is not None and arena.snakes[selected].alive:
            return arena.snakes[selected]
        lb = arena.leaderboard(1)
        return lb[0] if lb else None

    def update_camera(self, arena, selected):
        target = self.follow_target(arena, selected) if self.follow else None
        if target is not None:
            self.cam += (target.head - self.cam) * 0.25
            self.zoom += (self.follow_zoom - self.zoom) * 0.2
        else:
            self.cam *= 0.8
            self.zoom += (self.overview_zoom() - self.zoom) * 0.2

    def wheel(self, dy):
        if self.follow:
            self.follow_zoom = float(np.clip(self.follow_zoom * (1.15 ** dy), 0.25, 3.0))

    def w2s(self, p: np.ndarray) -> np.ndarray:
        return (p - self.cam) * self.zoom + np.array(self.view.center)

    def s2w(self, p) -> np.ndarray:
        return (np.array(p, dtype=float) - np.array(self.view.center)) / self.zoom + self.cam

    # ------------------------------------------------------------------ dessin
    def draw(self, screen, arena: Arena, selected: int | None, show_vision: bool):
        self.layout(screen)
        self.update_camera(arena, selected)
        screen.set_clip(self.view)
        screen.fill(OUTSIDE, self.view)
        c = self.w2s(np.zeros(2))
        rr = config.ARENA_R * self.zoom
        pygame.draw.circle(screen, FLOOR, c, rr)
        self._grid(screen)
        pygame.draw.circle(screen, EDGE, c, rr, max(2, int(4 * self.zoom)))

        self._food(screen, arena)
        z = self.zoom
        for s in sorted(arena.alive, key=lambda s: s.length):
            self._snake(screen, s, s.id == selected)

        if selected is not None:
            s = arena.snakes[selected]
            if s.alive:
                h = self.w2s(s.head)
                if show_vision:
                    self._radar_world(screen, s)
                pygame.draw.circle(screen, W.ACCENT, h, s.radius * z + 6, 2)
        if self.follow and z > 0.6:
            for s in arena.alive:
                h = self.w2s(s.head)
                if self.view.collidepoint(h):
                    label, col = ("Toi", W.ACCENT) if s.is_player else (f"#{s.id}", W.DIM)
                    W.text(screen, label, (h[0], h[1] - s.radius * z - 14), 12, col, anchor="center")
        screen.set_clip(None)

    def _grid(self, screen):
        if self.zoom < 0.45:
            return
        step = 60
        tl, br = self.s2w(self.view.topleft), self.s2w(self.view.bottomright)
        xs = np.arange(math.floor(tl[0] / step) * step, br[0] + step, step)
        ys = np.arange(math.floor(tl[1] / step) * step, br[1] + step, step)
        gx, gy = np.meshgrid(xs, ys)
        pts = np.column_stack([gx.ravel(), gy.ravel()])
        pts = pts[np.hypot(pts[:, 0], pts[:, 1]) < config.ARENA_R - 10]
        r = max(1, int(1.5 * self.zoom))
        for p in self.w2s(pts):
            pygame.draw.circle(screen, GRID_DOT, p, r)

    def _food(self, screen, arena):
        if not len(arena.food):
            return
        sp = self.w2s(arena.food)
        vis = ((sp[:, 0] > -5) & (sp[:, 0] < self.view.right + 5) & (sp[:, 1] > -5) & (sp[:, 1] < self.view.bottom + 5))
        z = self.zoom
        for p, v, h in zip(sp[vis], arena.food_val[vis], arena.food_hue[vis]):
            r = max(1.2, (2.2 + 1.2 * math.sqrt(v)) * z)
            pygame.draw.circle(screen, hue_color(round(h, 1) % 1.0, 0.55, 1.0), p, r)

    def _snake(self, screen, s: Snake, selected: bool):
        z = self.zoom
        r = max(1.5, s.radius * z)
        pts = self.w2s(s.body)
        step = 2 if z < 0.5 else 1
        base, dark = snake_color(s), snake_color(s, 0.65)
        if s.boosting:
            glow = snake_color(s, 1.0)
            for p in pts[::step * 2]:
                pygame.draw.circle(screen, glow, p, r + 2 * z + 1, 1)
        n = len(pts)
        h = self.w2s(s.head)
        if z < 0.6:     # vue d'ensemble : un trait épais, plus lisible et plus rapide
            line = np.vstack([pts, h])
            if len(line) > 1:
                pygame.draw.lines(screen, base, False, line, max(2, int(2 * r)))
            pygame.draw.circle(screen, base, h, max(2.0, r * 1.2))
            if selected:
                pygame.draw.circle(screen, W.ACCENT, h, r + 8, 2)
            return
        for i in range(0, n, step):
            col = dark if ((n - i) // 3) % 2 else base
            pygame.draw.circle(screen, col, pts[i], r)
        pygame.draw.circle(screen, base, h, r * 1.1)
        if r >= 4:
            ca, sa = math.cos(s.heading), math.sin(s.heading)
            for side in (-1, 1):
                ex = h[0] + (ca * 0.45 - sa * 0.5 * side) * r
                ey = h[1] + (sa * 0.45 + ca * 0.5 * side) * r
                pygame.draw.circle(screen, (245, 245, 245), (ex, ey), r * 0.38)
                pygame.draw.circle(screen, (15, 15, 20), (ex + ca * r * 0.15, ey + sa * r * 0.15), r * 0.2)

    def _radar_world(self, screen, s: Snake):
        """Les 8 secteurs de capteurs autour de la tête : vert = nourriture, rouge = danger."""
        layer = pygame.Surface(self.view.size, pygame.SRCALPHA)
        h = self.w2s(s.head)
        S = config.SECTORS
        V = s.vision * self.zoom
        for k in range(S):
            a0 = s.heading + (k - 0.5) * SECTOR_W
            pts = [h] + [(h[0] + math.cos(a0 + SECTOR_W * t / 6) * V, h[1] + math.sin(a0 + SECTOR_W * t / 6) * V)
                         for t in range(7)]
            danger, food = s.inputs[S + k], s.inputs[k]
            col = (230, 80, 70, int(25 + 110 * danger)) if danger > food else (110, 220, 120, int(15 + 90 * food))
            pygame.draw.polygon(layer, col, pts)
            pygame.draw.polygon(layer, (255, 255, 255, 30), pts, 1)
        screen.blit(layer, (0, 0))

    def pick(self, arena: Arena, pos) -> int | None:
        if not self.view.collidepoint(pos):
            return None
        wp = self.s2w(pos)
        best, best_d = None, max(14 / self.zoom, 10)
        for s in arena.alive:
            d = np.hypot(*(np.vstack([s.body, s.head]) - wp).T).min()
            if d < best_d + s.radius:
                best, best_d = s.id, d
        return best

    # ------------------------------------------------------------------ panneau
    def draw_panel(self, screen, app):
        sw, sh = screen.get_size()
        p = pygame.Rect(sw - config.PANEL_W, 0, config.PANEL_W, sh)
        pygame.draw.rect(screen, W.PANEL, p)
        pygame.draw.line(screen, W.BORDER, p.topleft, p.bottomleft)
        arena = app.arena
        x, y, width = p.x + 16, 14, p.width - 32

        W.text(screen, "Rejeu du champion" if app.state == "replay" else "Arène de serpents", (x, y), 20, W.TEXT, bold=True)
        y += 30
        if app.state != "replay":
            W.text(screen, f"Génération {arena.generation} / {app.ev.max_gens}", (x, y), 16, W.ACCENT, bold=True)
            y += 24
        W.bar(screen, (x, y, width, 8), arena.tick / arena.max_ticks, W.ACCENT)
        W.text(screen, f"tick {arena.tick} / {arena.max_ticks}", (x, y + 12), 12, W.DIM)
        W.text(screen, f"granules : {len(arena.food)}", (x + width, y + 12), 12, W.DIM, anchor="topright")
        y += 32
        if app.paused:
            label, col = "PAUSE", W.BAD
        elif app.turbo:
            label, col = f"TURBO ({app.tps:.0f} ticks/s)", W.ACCENT
        else:
            label, col = f"Vitesse x{config.SPEEDS[app.speed_i]}", W.TEXT
        W.text(screen, label, (x, y), 15, col, bold=True)
        W.text(screen, "caméra : suivi" if self.follow else "caméra : arène", (x + width, y + 2), 12, W.DIM, anchor="topright")
        y += 24
        n_alive = arena.alive_count
        W.text(screen, f"En vie : {n_alive} / {len(arena.snakes)}", (x, y), 14, W.TEXT)
        y += 19
        W.bar(screen, (x, y, width, 6), n_alive / max(1, len(arena.snakes)), W.PREY)
        y += 16

        # Classement.
        W.text(screen, "Classement (longueur)", (x, y), 13, W.TEXT, bold=True)
        W.text(screen, "kills", (x + width, y), 12, W.DIM, anchor="topright")
        y += 20
        for rank, s in enumerate(arena.leaderboard(6), 1):
            sel = s.id == app.selected
            W.text(screen, f"{rank}.", (x, y), 13, W.ACCENT if sel else W.DIM)
            pygame.draw.circle(screen, snake_color(s), (x + 30, y + 8), 5)
            W.text(screen, f"#{s.id}", (x + 42, y), 13, W.ACCENT if sel else W.TEXT)
            W.text(screen, f"{s.length:.0f}", (x + width - 50, y), 13, W.TEXT, anchor="topright")
            W.text(screen, f"{s.kills}", (x + width, y), 13, W.DIM, anchor="topright")
            y += 18
        y += 6

        if app.ev.history and app.state != "replay":
            xs = [h["gen"] for h in app.ev.history]
            hw = (width - 8) // 2
            W.line_chart(screen, (x, y, hw, 100), [([h["fit_max"] for h in app.ev.history], W.PREY, "max"),
                                                  ([h["fit_mean"] for h in app.ev.history], W.PREY_DIM, "moy")],
                         title="Fitness", xs=xs, legend=False, small=True)
            W.line_chart(screen, (x + hw + 8, y, hw, 100), [([h["len_max"] for h in app.ev.history], W.EXTRA, "max"),
                                                           ([h["len_mean"] for h in app.ev.history], W.PANEL_2, "moy")],
                         title="Longueur", xs=xs, legend=False, small=True)
            y += 108

        help_h = 100
        box = pygame.Rect(x - 6, y, width + 12, sh - y - help_h - 8)
        if box.height > 110:
            self.draw_inspector(screen, box, arena, app.selected)

        hy = sh - help_h
        pygame.draw.line(screen, W.BORDER, (p.x + 10, hy - 6), (p.right - 10, hy - 6))
        keys = ["Espace : pause   +/- : vitesse   Tab : turbo",
                "Clic : choisir   N : suivant   F : suivre",
                "Molette : zoom   V : capteurs",
                "S / L : sauver / charger   E : résumé" if app.state != "replay" else "Échap : retour au résumé"]
        for i, k in enumerate(keys):
            W.text(screen, k, (x, hy + i * 18), 12, W.DIM)
        if app.message:
            W.text(screen, app.message, (x, hy - 26), 12, W.ACCENT)

    def draw_inspector(self, screen, box, arena: Arena, selected):
        pygame.draw.rect(screen, W.PANEL_2, box, border_radius=6)
        x, y = box.x + 10, box.y + 8
        if selected is None:
            for i, line in enumerate(["Clique sur un serpent (ou N)", "pour voir ses capteurs et son",
                                      "cerveau en direct. F : le suivre."]):
                W.text(screen, line, (x, y + i * 18), 13, W.DIM)
            return
        s = arena.snakes[selected]
        W.text(screen, f"Serpent #{s.id}", (x, y), 15, snake_color(s), bold=True)
        st = "vivant" if s.alive else f"mort ({s.death_cause}, tick {s.death_tick})"
        W.text(screen, st, (box.right - 10, y + 2), 12, W.DIM if s.alive else W.BAD, anchor="topright")
        y += 22
        W.text(screen, f"Longueur {s.length:.0f} (max {s.max_len:.0f})   kills {s.kills}", (x, y), 12, W.TEXT)
        y += 16
        W.text(screen, f"Âge {s.age}   boost {100 * s.boost_ticks / max(1, s.age):.0f} %   fitness {s.fitness():.0f}",
               (x, y), 12, W.TEXT)
        y += 16
        W.text(screen, f"vision {s.vision:.0f}   vitesse {s.speed:.2f}   agilité {s.agility:.3f}", (x, y), 12, W.EXTRA)
        y += 20

        # Radar des capteurs.
        rad = 42
        c = (x + rad + 4, y + rad + 2)
        S = config.SECTORS
        pygame.draw.circle(screen, W.PANEL, c, rad)
        for k in range(S):
            a0 = -math.pi / 2 + (k - 0.5) * SECTOR_W           # devant = vers le haut
            for val, col, scale in ((s.inputs[S + k], W.BAD, 1.0), (s.inputs[k], W.GOOD, 0.6)):
                if val <= 0:
                    continue
                rr = 6 + (rad - 6) * val * scale
                pts = [c] + [(c[0] + math.cos(a0 + SECTOR_W * t / 5) * rr, c[1] + math.sin(a0 + SECTOR_W * t / 5) * rr)
                             for t in range(6)]
                pygame.draw.polygon(screen, col, pts)
        pygame.draw.circle(screen, W.BORDER, c, rad, 1)
        pygame.draw.polygon(screen, W.TEXT, [(c[0], c[1] - 7), (c[0] - 4, c[1] + 4), (c[0] + 4, c[1] + 4)])

        ox = x + 2 * rad + 20
        ow = box.right - ox - 12
        turn, boost = s.outputs
        W.text(screen, "tourner", (ox, y), 12, W.DIM)
        bar = pygame.Rect(ox, y + 16, ow, 8)
        pygame.draw.rect(screen, W.PANEL, bar, border_radius=3)
        mid = bar.centerx
        tw = int(abs(turn) * ow / 2)
        pygame.draw.rect(screen, W.ACCENT, (mid if turn > 0 else mid - tw, bar.y, tw, bar.h), border_radius=3)
        pygame.draw.line(screen, W.DIM, (mid, bar.y - 2), (mid, bar.bottom + 2))
        W.text(screen, "boost", (ox, y + 34), 12, W.DIM)
        W.text(screen, "ON" if s.boosting else "off", (ox + ow, y + 34), 12, W.ACCENT if s.boosting else W.DIM,
               anchor="topright")
        W.bar(screen, (ox, y + 50, ow, 8), (boost + 1) / 2, W.EXTRA, bg=W.PANEL)
        W.text(screen, "vert : nourriture  rouge : danger", (ox, y + 66), 11, W.DIM)
        y += 2 * rad + 10

        nn = pygame.Rect(box.x + 4, y, box.width - 8, box.bottom - y - 6)
        if nn.height > 70:
            W.draw_network(screen, nn, s.genome.w1, s.genome.w2, s.inputs, s.hidden, s.outputs,
                           out_labels=OUTPUT_NAMES)
