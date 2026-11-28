"""Rendu du monde en temps réel + panneau latéral + inspecteur de créature."""
from __future__ import annotations

import math

import numpy as np
import pygame

import config
from algogen.genome import INPUT_NAMES, OUTPUT_NAMES
from algogen.world import World
from . import widgets as W


class Renderer:
    def __init__(self, world: World):
        self.world = world
        self.surf = pygame.Surface((world.w, world.h))
        self.bg = self._make_background()
        self._temp_cache: dict[int, pygame.Surface] = {}
        self.view = pygame.Rect(0, 0, world.w, world.h)
        self.scale = 1.0

    # ------------------------------------------------------------------ fond
    def _make_background(self) -> pygame.Surface:
        w = self.world
        bg = pygame.Surface((w.w, w.h))
        for iy in range(w.gh):
            for ix in range(w.gw):
                base = W.TERRAIN_COLORS[w.terrain[iy, ix]]
                jitter = ((ix * 7 + iy * 13) % 5) - 2          # léger damier pour la texture
                c = tuple(max(0, min(255, v + jitter * 2)) for v in base)
                pygame.draw.rect(bg, c, (ix * w.cell, iy * w.cell, w.cell, w.cell))
        for x, y, r in w.rocks:
            pygame.draw.circle(bg, W.ROCK_EDGE, (x, y), r + 2)
            pygame.draw.circle(bg, W.ROCK, (x, y), r)
            pygame.draw.circle(bg, (128, 122, 115), (x - r * 0.25, y - r * 0.3), r * 0.45)
        return bg

    def _temp_layer(self, season: int) -> pygame.Surface:
        if season not in self._temp_cache:
            w = self.world
            layer = pygame.Surface((w.w, w.h), pygame.SRCALPHA)
            off = config.SEASONS[season][2]
            bands = 40
            for b in range(bands):
                t = min(1.0, max(0.0, (b + 0.5) / bands + off))
                c = W.lerp((70, 130, 255), (255, 90, 50), t)
                pygame.draw.rect(layer, (*c, 75), (0, b * w.h / bands, w.w, w.h / bands + 1))
            self._temp_cache[season] = layer
        return self._temp_cache[season]

    # ------------------------------------------------------------------ monde
    def layout(self, screen: pygame.Surface):
        sw, sh = screen.get_size()
        aw = max(100, sw - config.PANEL_W)
        self.scale = min(aw / self.world.w, sh / self.world.h)
        vw, vh = int(self.world.w * self.scale), int(self.world.h * self.scale)
        self.view = pygame.Rect((aw - vw) // 2, (sh - vh) // 2, vw, vh)

    def screen_to_world(self, pos):
        return ((pos[0] - self.view.x) / self.scale, (pos[1] - self.view.y) / self.scale)

    def draw_world(self, screen, sim, selected=None, show_temp=False, show_vision=False):
        self.layout(screen)
        s = self.surf
        s.blit(self.bg, (0, 0))
        if show_temp:
            s.blit(self._temp_layer(self.world.season(sim.tick)), (0, 0))

        for x, y in sim.world.food:
            pygame.draw.circle(s, W.FOOD, (x, y), config.FOOD_RADIUS)

        if show_vision:
            cones = pygame.Surface(s.get_size(), pygame.SRCALPHA)
            for key in ("prey", "pred"):
                sp = sim.species(key)
                for i in np.flatnonzero(sp.alive):
                    self._cone(cones, sp, i, (255, 255, 255, 14))
            s.blit(cones, (0, 0))

        if selected:
            key, i = selected
            sp = sim.species(key)
            if sp.alive[i]:
                cone = pygame.Surface(s.get_size(), pygame.SRCALPHA)
                self._cone(cone, sp, i, (255, 230, 120, 45))
                s.blit(cone, (0, 0))

        for key in ("prey", "pred"):
            sp = sim.species(key)
            efrac = sp.energy / sp.max_energy
            for i in np.flatnonzero(sp.alive):
                self._creature(s, sp, i, efrac[i])

        if selected:
            key, i = selected
            sp = sim.species(key)
            if sp.alive[i]:
                pygame.draw.circle(s, W.ACCENT, sp.pos[i], sp.size[i] + 6, 2)

        screen.blit(pygame.transform.smoothscale(s, self.view.size), self.view.topleft)

    @staticmethod
    def _creature(s, sp, i, efrac):
        x, y = sp.pos[i]
        r = sp.size[i]
        h = sp.heading[i]
        c = W.creature_color(sp.hue[i], sp.is_pred, efrac)
        dx, dy = math.cos(h), math.sin(h)
        if sp.is_pred:
            pts = [(x + dx * r * 1.6, y + dy * r * 1.6)]
            for a in (2.4, -2.4):
                pts.append((x + math.cos(h + a) * r * 1.1, y + math.sin(h + a) * r * 1.1))
            pygame.draw.polygon(s, c, pts)
            pygame.draw.polygon(s, (40, 10, 10), pts, 1)
            if sp.cooldown[i]:
                pygame.draw.circle(s, (255, 255, 255), (x, y), 2)
        else:
            pygame.draw.circle(s, c, (x, y), r)
            pygame.draw.circle(s, (15, 30, 20), (x, y), r, 1)
            pygame.draw.line(s, (15, 30, 20), (x, y), (x + dx * r, y + dy * r), 2)

    @staticmethod
    def _cone(layer, sp, i, color):
        x, y = sp.pos[i]
        h, half, v = sp.heading[i], sp.fov_half[i], sp.vision[i]
        steps = 18
        pts = [(x, y)] + [(x + math.cos(h - half + 2 * half * k / steps) * v,
                           y + math.sin(h - half + 2 * half * k / steps) * v) for k in range(steps + 1)]
        pygame.draw.polygon(layer, color, pts)

    def pick(self, sim, screen_pos):
        """Renvoie (espèce, index) de la créature vivante la plus proche du clic."""
        if not self.view.collidepoint(screen_pos):
            return None
        wx, wy = self.screen_to_world(screen_pos)
        best, best_d = None, 1e9
        for key in ("prey", "pred"):
            sp = sim.species(key)
            for i in np.flatnonzero(sp.alive):
                d = math.hypot(sp.pos[i, 0] - wx, sp.pos[i, 1] - wy)
                if d < max(sp.size[i] + 6, 12 / self.scale) and d < best_d:
                    best, best_d = (key, int(i)), d
        return best

    # ------------------------------------------------------------------ panneau
    def draw_panel(self, screen, app):
        sw, sh = screen.get_size()
        p = pygame.Rect(sw - config.PANEL_W, 0, config.PANEL_W, sh)
        pygame.draw.rect(screen, W.PANEL, p)
        pygame.draw.line(screen, W.BORDER, p.topleft, p.bottomleft)
        x, y = p.x + 16, 14
        sim = app.sim
        width = p.width - 32

        title = "Rejeu des champions" if app.state == "replay" else "Survie génétique"
        W.text(screen, title, (x, y), 20, W.TEXT, bold=True)
        y += 32
        if app.state != "replay":
            W.text(screen, f"Génération {sim.generation} / {app.max_gens}", (x, y), 16, W.ACCENT, bold=True)
            y += 24
        W.bar(screen, (x, y, width, 8), sim.tick / sim.max_ticks, W.ACCENT)
        W.text(screen, f"tick {sim.tick} / {sim.max_ticks}", (x, y + 12), 12, W.DIM)
        season = config.SEASONS[sim.world.season(sim.tick)]
        W.text(screen, f"{season[0]}  (nourriture x{season[1]}, temp. {season[2]:+.2f})",
               (x + width, y + 12), 12, W.DIM, anchor="topright")
        y += 34

        if app.paused:
            speed, col = "PAUSE", W.BAD
        elif app.turbo:
            speed, col = f"TURBO ({app.tps:.0f} ticks/s)", W.ACCENT
        else:
            speed, col = f"Vitesse x{config.SPEEDS[app.speed_i]}", W.TEXT
        W.text(screen, speed, (x, y), 15, col, bold=True)
        y += 26

        for key, col, label in (("prey", W.PREY, "Proies"), ("pred", W.PRED, "Prédateurs")):
            sp = sim.species(key)
            W.text(screen, label, (x, y), 14, col, bold=True)
            W.text(screen, f"{sp.alive_count} / {sp.n}", (x + width, y), 14, W.TEXT, anchor="topright")
            y += 19
            W.bar(screen, (x, y, width, 6), sp.alive_count / max(1, sp.n), col)
            y += 12
        W.text(screen, f"Nourriture au sol : {len(sim.world.food)}", (x, y), 13, W.DIM)
        y += 24

        # Mini-graphiques d'historique.
        if app.history and app.state != "replay":
            xs = [h["gen"] for h in app.history]
            hw = (width - 8) // 2
            for j, (key, c, cd, label) in enumerate((("prey", W.PREY, W.PREY_DIM, "Fitness proies"),
                                                    ("pred", W.PRED, W.PRED_DIM, "Fitness préd."))):
                W.line_chart(screen, (x + j * (hw + 8), y, hw, 110),
                             [([h[key]["fit_max"] for h in app.history], c, "max"),
                              ([h[key]["fit_mean"] for h in app.history], cd, "moy")],
                             title=label, xs=xs, legend=False, small=True)
            y += 120

        # Inspecteur.
        help_h = 118
        box = pygame.Rect(x - 6, y, width + 12, sh - y - help_h - 8)
        if box.height > 120:
            self.draw_inspector(screen, box, sim, app.selected)

        # Aide clavier.
        hy = sh - help_h
        pygame.draw.line(screen, W.BORDER, (p.x + 10, hy - 6), (p.right - 10, hy - 6))
        keys = ["Espace : pause    +/- : vitesse    Tab : turbo",
                "Clic : inspecter    C : climat    V : visions",
                "S : sauvegarder    L : charger",
                "E : terminer et voir le résumé" if app.state != "replay" else "Échap : retour au résumé",
                "Échap : quitter" if app.state != "replay" else ""]
        for i, k in enumerate(keys):
            W.text(screen, k, (x, hy + i * 18), 12, W.DIM)
        if app.message:
            W.text(screen, app.message, (x, hy - 28), 12, W.ACCENT)

    def draw_inspector(self, screen, box, sim, selected):
        pygame.draw.rect(screen, W.PANEL_2, box, border_radius=6)
        x, y = box.x + 10, box.y + 8
        if not selected:
            for i, line in enumerate(["Clique sur une créature", "pour voir ses gènes et son", "cerveau en direct."]):
                W.text(screen, line, (x, y + i * 18), 13, W.DIM)
            return
        key, i = selected
        sp = sim.species(key)
        col = W.PRED if sp.is_pred else W.PREY
        name = "Prédateur" if sp.is_pred else "Proie"
        W.text(screen, f"{name} n°{i}", (x, y), 15, col, bold=True)
        status = "vivant" if sp.alive[i] else f"mort ({sp.death_cause[i]}, tick {sp.death_tick[i]})"
        W.text(screen, status, (box.right - 10, y + 2), 12, W.DIM if sp.alive[i] else W.BAD, anchor="topright")
        y += 22
        ef = max(0.0, sp.energy[i] / sp.max_energy[i])
        W.text(screen, f"Énergie {max(0, sp.energy[i]):.0f}/{sp.max_energy[i]:.0f}", (x, y), 12, W.TEXT)
        W.bar(screen, (x + 130, y + 4, box.width - 150, 7), ef, W.GOOD if ef > 0.3 else W.BAD)
        y += 17
        what = "proies mangées" if sp.is_pred else "nourriture"
        W.text(screen, f"Âge {sp.age[i]}   {what} {sp.eaten[i]}   fitness {sp.fitness()[i]:.0f}", (x, y), 12, W.TEXT)
        y += 20
        g = sp.genomes[i].decoded()
        cols = [("taille", "{:.1f}"), ("vitesse", "{:.2f}"), ("vision", "{:.0f}"),
                ("champ", "{:.0f}°"), ("temp_pref", "{:.2f}")]
        for j, (t, fmt) in enumerate(cols):
            cx = x + (j % 3) * ((box.width - 20) // 3)
            cy = y + (j // 3) * 30
            W.text(screen, t, (cx, cy), 11, W.DIM)
            W.text(screen, fmt.format(g[t]), (cx, cy + 13), 13, W.TEXT, bold=True)
        y += 64
        nn = pygame.Rect(box.x + 4, y, box.width - 8, box.bottom - y - 6)
        if nn.height > 80:
            W.draw_network(screen, nn, sp.W1[i], sp.W2[i], sp.inputs[i], sp.hidden[i], sp.outputs[i],
                           INPUT_NAMES, OUTPUT_NAMES)
