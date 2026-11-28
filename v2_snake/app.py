"""Application Pygame : états partie / stats de génération / résumé / rejeu."""
from __future__ import annotations

import time

import numpy as np
import pygame

import config
from snakegen import persistence
from snakegen.arena import Arena
from snakegen.stats import facts
from ui import widgets as W
from ui.overlay import draw_generation_overlay
from ui.renderer import Renderer
from ui.summary import SummaryScreen


class App:
    def __init__(self, ev):
        pygame.init()
        pygame.display.set_caption("Arène de serpents génétiques")
        self.screen = pygame.display.set_mode((config.WINDOW_W, config.WINDOW_H), pygame.RESIZABLE)
        self.clock = pygame.time.Clock()
        self.ev = ev
        self.renderer = Renderer()
        self.summary = SummaryScreen()
        self.state = "sim"                  # sim | overlay | summary | replay
        self.speed_i = 0
        self.paused = False
        self.turbo = False
        self.tps = 0.0
        self.show_vision = True
        self.selected: int | None = None
        self.message, self.message_t = "", 0.0
        self.overlay_t, self.overlay_hold = 0.0, False
        self.last_stats = None
        self.facts: list[str] = []
        self.replay: Arena | None = None

    @property
    def arena(self) -> Arena:
        return self.replay if self.state == "replay" else self.ev.arena

    def notify(self, msg):
        self.message, self.message_t = msg, 4.0

    # ------------------------------------------------------------------
    def run(self):
        running = True
        while running:
            dt = self.clock.tick(config.FPS) / 1000
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    running = False
                elif e.type == pygame.KEYDOWN:
                    running = self.on_key(e.key)
                elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.state in ("sim", "replay"):
                    picked = self.renderer.pick(self.arena, e.pos)
                    if picked is not None or self.renderer.view.collidepoint(e.pos):
                        self.selected = picked
                elif e.type == pygame.MOUSEWHEEL:
                    self.renderer.wheel(e.y)
            self.update(dt)
            self.draw()
        pygame.quit()

    def on_key(self, k) -> bool:
        if self.state == "summary":
            if k == pygame.K_ESCAPE:
                return False
            if k == pygame.K_r:
                self.start_replay()
            elif k == pygame.K_s:
                self.save()
            else:
                self.summary.key(k)
            return True
        if self.state == "overlay":
            if k in (pygame.K_SPACE, pygame.K_RETURN):
                self.leave_overlay()
            elif k == pygame.K_p:
                self.overlay_hold = not self.overlay_hold
            elif k == pygame.K_ESCAPE:
                return False
            return True

        if k == pygame.K_ESCAPE:
            if self.state == "replay":
                self.state = "summary"
                return True
            return False
        if k == pygame.K_SPACE:
            self.paused = not self.paused
        elif k in (pygame.K_PLUS, pygame.K_KP_PLUS, pygame.K_EQUALS, pygame.K_UP):
            self.speed_i = min(self.speed_i + 1, len(config.SPEEDS) - 1)
        elif k in (pygame.K_MINUS, pygame.K_KP_MINUS, pygame.K_DOWN):
            self.speed_i = max(self.speed_i - 1, 0)
        elif k == pygame.K_TAB:
            self.turbo = not self.turbo
        elif k == pygame.K_f:
            self.renderer.follow = not self.renderer.follow
        elif k == pygame.K_n:
            self.select_next()
        elif k == pygame.K_v:
            self.show_vision = not self.show_vision
        elif k == pygame.K_s and self.state == "sim":
            self.save()
        elif k == pygame.K_l and self.state == "sim":
            self.load()
        elif k == pygame.K_e and self.state == "sim" and self.ev.history:
            self.open_summary()
        return True

    def select_next(self):
        board = self.arena.leaderboard(len(self.arena.snakes))
        if not board:
            return
        ids = [s.id for s in board]
        self.selected = ids[(ids.index(self.selected) + 1) % len(ids)] if self.selected in ids else ids[0]

    # ------------------------------------------------------------------
    def update(self, dt):
        self.message_t = max(0.0, self.message_t - dt)
        if not self.message_t:
            self.message = ""
        if self.state in ("sim", "replay") and not self.paused:
            a = self.arena
            if self.turbo:
                t0, n = time.perf_counter(), 0
                while not a.done and time.perf_counter() - t0 < 0.030:
                    a.step()
                    n += 1
                self.tps = 0.8 * self.tps + 0.2 * n / max(dt, 1e-3)
            else:
                for _ in range(config.SPEEDS[self.speed_i]):
                    if a.done:
                        break
                    a.step()
            if a.done:
                if self.state == "replay":
                    self.state = "summary"
                else:
                    self.last_stats = self.ev.end_generation()
                    self.state = "overlay"
                    self.overlay_hold = False
                    self.overlay_t = min(1.5, config.OVERLAY_SECONDS) if self.turbo else config.OVERLAY_SECONDS
        elif self.state == "overlay" and not self.overlay_hold and config.OVERLAY_SECONDS > 0:
            self.overlay_t -= dt
            if self.overlay_t <= 0:
                self.leave_overlay()

    def leave_overlay(self):
        if self.ev.finished:
            self.open_summary()
        else:
            self.ev.start_next()
            self.selected = None
            self.state = "sim"

    def open_summary(self):
        self.facts = facts(self.ev.history, self.ev.champion)
        self.state = "summary"

    def start_replay(self):
        c = self.ev.champion
        if not c:
            return
        # Le champion (n°0) contre la dernière génération.
        genomes = [c["genome"].copy()] + [g.copy() for g in self.ev.genomes[:config.POP - 1]]
        self.replay = Arena(genomes, np.random.default_rng(), generation=0, end_when_alive=0)
        self.selected = 0
        self.renderer.follow = True
        self.paused = False
        self.state = "replay"

    def save(self):
        path = persistence.save(self.ev.state())
        self.notify(f"Sauvegardé : saves/{path.name}")

    def load(self):
        from main import Evolution
        try:
            self.ev = Evolution.from_state(persistence.load())
        except FileNotFoundError:
            self.notify("Aucune sauvegarde (saves/latest.pkl)")
            return
        self.selected = None
        self.notify(f"Chargé : génération {self.ev.generation}")

    # ------------------------------------------------------------------
    def draw(self):
        self.screen = pygame.display.get_surface()
        if self.state == "summary":
            self.summary.draw(self.screen, self.ev.history, self.ev.champion, self.facts, self.message)
        else:
            self.screen.fill(W.BG)
            if self.turbo and self.state != "overlay":
                self.renderer.layout(self.screen)
                W.text(self.screen, "TURBO : rendu désactivé (Tab pour revenir)", self.renderer.view.center, 18, W.DIM,
                       anchor="center")
            else:
                self.renderer.draw(self.screen, self.arena, self.selected, self.show_vision)
            self.renderer.draw_panel(self.screen, self)
            if self.state == "overlay":
                prev = self.ev.history[-2] if len(self.ev.history) > 1 else None
                draw_generation_overlay(self.screen, self.renderer.view, self.last_stats, prev,
                                        self.overlay_t, self.overlay_hold, self.ev.finished)
        pygame.display.flip()
