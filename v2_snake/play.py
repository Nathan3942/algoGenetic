"""Mode joueur : choisir une génération de bots entraînés et jouer contre eux."""
from __future__ import annotations

import math

import numpy as np
import pygame

import config
from snakegen.arena import Arena
from snakegen.checkpoints import list_checkpoints, load_genomes
from snakegen.genome import Genome, TRAIT_NAMES, TRAIT_MIN, TRAIT_MAX
from ui import widgets as W
from ui.renderer import Renderer

CAUSE_TEXT = {
    "mur": "contre le bord de l'arène",
    "suicide": "tu t'es mordu toi-même",
    "famine": "mort de faim (moins de %d segments)" % config.MIN_LEN,
}


def player_genome(like: Genome) -> Genome:
    vals = np.array([config.PLAYER_TRAITS[t] for t in TRAIT_NAMES])
    traits = np.clip((vals - TRAIT_MIN) / (TRAIT_MAX - TRAIT_MIN), 0, 1)
    return Genome(config.PLAYER_HUE, np.zeros_like(like.w1), np.zeros_like(like.w2), traits)


class PlayApp:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Arène de serpents : mode joueur")
        self.screen = pygame.display.set_mode((config.WINDOW_W, config.WINDOW_H), pygame.RESIZABLE)
        self.clock = pygame.time.Clock()
        self.renderer = Renderer()
        self.renderer.panel_w = 0
        self.renderer.follow = True
        self.checkpoints = list_checkpoints()
        self.cursor = 0
        self.state = "menu"                 # menu | game | over
        self.paused = False
        self.arena: Arena | None = None
        self.chosen: dict | None = None
        self.rows: list[tuple[pygame.Rect, int]] = []

    # ------------------------------------------------------------------ boucle
    def run(self):
        running = True
        while running:
            dt = self.clock.tick(config.FPS) / 1000
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    running = False
                elif e.type == pygame.KEYDOWN:
                    running = self.on_key(e.key)
                elif e.type == pygame.MOUSEWHEEL:
                    if self.state == "menu":
                        self.cursor = int(np.clip(self.cursor - e.y, 0, max(0, len(self.checkpoints) - 1)))
                    else:
                        self.renderer.wheel(e.y)
                elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.state == "menu":
                    for rect, i in self.rows:
                        if rect.collidepoint(e.pos):
                            self.cursor = i
                            self.start(self.checkpoints[i])
            if self.state in ("game", "over") and not self.paused:
                self.update(dt)
            self.draw()
        pygame.quit()

    def on_key(self, k) -> bool:
        if self.state == "menu":
            if k == pygame.K_ESCAPE:
                return False
            if k in (pygame.K_UP, pygame.K_z, pygame.K_w):
                self.cursor = max(0, self.cursor - 1)
            elif k in (pygame.K_DOWN, pygame.K_s):
                self.cursor = min(len(self.checkpoints) - 1, self.cursor + 1)
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE) and self.checkpoints:
                self.start(self.checkpoints[self.cursor])
            return True
        if self.state == "over":
            if k in (pygame.K_RETURN, pygame.K_r):
                self.start(self.chosen)
            elif k == pygame.K_m:
                self.state = "menu"
            elif k == pygame.K_ESCAPE:
                return False
            return True
        if k == pygame.K_ESCAPE:
            self.state = "menu"
        elif k == pygame.K_p:
            self.paused = not self.paused
        return True

    # ------------------------------------------------------------------ partie
    def start(self, cp: dict):
        self.chosen = cp
        genomes = load_genomes(cp["path"])
        rng = np.random.default_rng()
        bots = [genomes[i % len(genomes)].copy() for i in rng.permutation(max(len(genomes), config.PLAY_BOTS))[:config.PLAY_BOTS]]
        self.arena = Arena(bots, rng, generation=cp["gen"], max_ticks=10 ** 9, end_when_alive=-1,
                           player=player_genome(bots[0]), respawn=True)
        self.best_rank = 10 ** 6
        self.dead_timer = 0.0
        self.paused = False
        self.renderer.follow = True
        self.renderer.cam = self.arena.player.head.copy()
        self.state = "game"

    def control(self):
        a, p = self.arena, self.arena.player
        keys = pygame.key.get_pressed()
        left = keys[pygame.K_LEFT] or keys[pygame.K_q] or keys[pygame.K_a]
        right = keys[pygame.K_RIGHT] or keys[pygame.K_d]
        if left or right:
            turn = (1.0 if right else 0.0) - (1.0 if left else 0.0)
        else:
            mx, my = pygame.mouse.get_pos()
            hx, hy = self.renderer.w2s(p.head)
            if math.hypot(mx - hx, my - hy) < 8:
                turn = 0.0
            else:
                diff = (math.atan2(my - hy, mx - hx) - p.heading + math.pi) % (2 * math.pi) - math.pi
                max_turn = p.agility / (1 + p.length / 400)
                turn = float(np.clip(diff / max_turn, -1, 1))
        a.player_turn = turn
        a.player_boost = bool(pygame.mouse.get_pressed()[0] or keys[pygame.K_SPACE] or keys[pygame.K_UP])

    def update(self, dt):
        a = self.arena
        if a.player.alive:
            self.control()
        a.step()
        p = a.player
        if p.alive:
            self.best_rank = min(self.best_rank, self.rank())
        elif self.state == "game":
            self.dead_timer += dt
            if self.dead_timer > 1.2:
                self.state = "over"

    def rank(self) -> int:
        p = self.arena.player
        return 1 + sum(s.alive and s.length > p.length for s in self.arena.snakes)

    # ------------------------------------------------------------------ dessin
    def draw(self):
        self.screen = pygame.display.get_surface()
        if self.state == "menu":
            self.draw_menu()
        else:
            self.renderer.draw(self.screen, self.arena, self.arena.player.id, False)
            self.draw_hud()
            if self.state == "over":
                self.draw_over()
            elif self.paused:
                W.text(self.screen, "PAUSE (P)", self.renderer.view.center, 32, W.ACCENT, bold=True, anchor="center")
        pygame.display.flip()

    def draw_menu(self):
        sc = self.screen
        sc.fill(W.BG)
        sw, sh = sc.get_size()
        W.text(sc, "Mode joueur", (sw // 2, 50), 34, W.TEXT, bold=True, anchor="center")
        W.text(sc, "Choisis une génération de bots entraînés à affronter", (sw // 2, 92), 16, W.DIM, anchor="center")
        self.rows = []
        if not self.checkpoints:
            for i, line in enumerate(["Aucun bot entraîné pour l'instant.",
                                      "Lance d'abord un entraînement, par exemple :",
                                      "../.venv/bin/python main.py --headless --generations 60",
                                      f"(les bots sont sauvegardés à la génération 1, toutes les {config.CHECKPOINT_EVERY} générations et à la dernière)"]):
                W.text(sc, line, (sw // 2, 180 + i * 28), 16, W.TEXT if i != 2 else W.ACCENT, anchor="center")
            W.text(sc, "Échap : quitter", (sw // 2, sh - 30), 14, W.DIM, anchor="center")
            return

        bw = min(900, sw - 80)
        x0 = (sw - bw) // 2
        top, row_h = 130, 38
        visible = max(1, (sh - top - 70) // row_h)
        first = int(np.clip(self.cursor - visible // 2, 0, max(0, len(self.checkpoints) - visible)))
        cols = [(16, "Bots"), (170, "Entraînement"), (360, "Long. moy."), (470, "Long. max"), (570, "Gènes moyens (vision / vitesse / agilité)")]
        for cx, label in cols:
            W.text(sc, label, (x0 + cx, top - 22), 13, W.DIM)
        prev_seed = None
        for row, i in enumerate(range(first, min(len(self.checkpoints), first + visible))):
            cp = self.checkpoints[i]
            r = pygame.Rect(x0, top + row * row_h, bw, row_h - 4)
            sel = i == self.cursor
            pygame.draw.rect(sc, W.PANEL_2 if sel else W.PANEL, r, border_radius=6)
            if sel:
                pygame.draw.rect(sc, W.ACCENT, r, 1, border_radius=6)
            cy = r.centery
            W.text(sc, f"Génération {cp['gen']}", (r.x + 16, cy), 16, W.ACCENT if sel else W.TEXT, bold=True, anchor="midleft")
            seed_label = f"seed {cp['seed']}" if cp["seed"] != prev_seed or row == 0 else ""
            prev_seed = cp["seed"]
            W.text(sc, seed_label, (r.x + 170, cy), 14, W.DIM, anchor="midleft")
            W.text(sc, f"{cp['len_mean']:.1f}", (r.x + 360, cy), 14, W.TEXT, anchor="midleft")
            W.text(sc, f"{cp['len_max']:.0f}", (r.x + 470, cy), 14, W.TEXT, anchor="midleft")
            t = cp.get("traits") or {}
            if t:
                W.text(sc, f"{t['vision']:.0f} / {t['vitesse']:.2f} / {t['agilité']:.3f}", (r.x + 570, cy), 14, W.EXTRA,
                       anchor="midleft")
            self.rows.append((r, i))
        W.text(sc, "Haut/bas ou molette : choisir   ·   Entrée ou clic : jouer   ·   Échap : quitter",
               (sw // 2, sh - 30), 14, W.DIM, anchor="center")

    def draw_hud(self):
        sc, a, p = self.screen, self.arena, self.arena.player
        sw, sh = sc.get_size()
        # Infos joueur.
        box = pygame.Rect(16, 16, 290, 104)
        panel = pygame.Surface(box.size, pygame.SRCALPHA)
        panel.fill((20, 22, 27, 200))
        sc.blit(panel, box.topleft)
        secs = p.age / config.FPS
        W.text(sc, f"Longueur {p.length:.0f}", (box.x + 14, box.y + 10), 20, W.ACCENT, bold=True)
        W.text(sc, f"Kills {p.kills}    Rang {self.rank() if p.alive else '-'} / {a.alive_count}", (box.x + 14, box.y + 40), 15, W.TEXT)
        W.text(sc, f"Temps {int(secs // 60)}:{int(secs % 60):02d}    bots : gén. {a.generation}", (box.x + 14, box.y + 64), 13, W.DIM)
        if p.boosting:
            W.text(sc, "BOOST", (box.right - 14, box.y + 14), 14, W.EXTRA, bold=True, anchor="topright")

        # Classement.
        lb = a.leaderboard(10)
        bw = 220
        box = pygame.Rect(sw - bw - 16, 16, bw, 34 + 20 * max(len(lb), 1) + (22 if p.alive and p not in lb else 0))
        panel = pygame.Surface(box.size, pygame.SRCALPHA)
        panel.fill((20, 22, 27, 200))
        sc.blit(panel, box.topleft)
        W.text(sc, "Classement", (box.x + 12, box.y + 8), 14, W.TEXT, bold=True)
        y = box.y + 32
        for rank, s in enumerate(lb, 1):
            me = s.is_player
            col = W.ACCENT if me else W.TEXT
            W.text(sc, f"{rank}. {'Toi' if me else '#' + str(s.id)}", (box.x + 12, y), 13, col, bold=me)
            W.text(sc, f"{s.length:.0f}", (box.right - 12, y), 13, col, anchor="topright")
            y += 20
        if p.alive and p not in lb:
            W.text(sc, f"{self.rank()}. Toi", (box.x + 12, y + 2), 13, W.ACCENT, bold=True)
            W.text(sc, f"{p.length:.0f}", (box.right - 12, y + 2), 13, W.ACCENT, anchor="topright")

        W.text(sc, "Souris : diriger (ou flèches)   ·   clic / Espace : boost   ·   molette : zoom   ·   P : pause   ·   Échap : menu",
               (sw // 2, sh - 20), 13, W.DIM, anchor="center")

    def draw_over(self):
        sc, p = self.screen, self.arena.player
        sw, sh = sc.get_size()
        box = pygame.Rect(0, 0, 460, 300)
        box.center = (sw // 2, sh // 2)
        panel = pygame.Surface(box.size, pygame.SRCALPHA)
        panel.fill((20, 22, 27, 235))
        sc.blit(panel, box.topleft)
        pygame.draw.rect(sc, W.BORDER, box, 1, border_radius=10)
        W.text(sc, "Tu es mort", (box.centerx, box.y + 36), 30, W.BAD, bold=True, anchor="center")
        cause = (f"percuté contre le serpent #{p.killer}" if p.death_cause == "collision"
                 else CAUSE_TEXT.get(p.death_cause, p.death_cause))
        W.text(sc, cause, (box.centerx, box.y + 74), 16, W.TEXT, anchor="center")
        secs = p.age / config.FPS
        stats = [("Longueur max", f"{p.max_len:.0f}"), ("Kills", f"{p.kills}"),
                 ("Meilleur rang", f"{self.best_rank if self.best_rank < 10 ** 6 else '-'}"),
                 ("Survie", f"{int(secs // 60)}:{int(secs % 60):02d}"),
                 ("Bots", f"génération {self.arena.generation} (seed {self.chosen['seed']})")]
        for i, (k, v) in enumerate(stats):
            y = box.y + 110 + i * 26
            W.text(sc, k, (box.x + 60, y), 15, W.DIM)
            W.text(sc, v, (box.right - 60, y), 15, W.TEXT, bold=True, anchor="topright")
        W.text(sc, "Entrée / R : rejouer   ·   M : menu   ·   Échap : quitter",
               (box.centerx, box.bottom - 24), 14, W.ACCENT, anchor="center")
