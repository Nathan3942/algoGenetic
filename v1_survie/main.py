"""Simulation de survie avec algorithme génétique.

    python main.py                     # nouvelle évolution
    python main.py --generations 100 --seed 42
    python main.py --load saves/latest.pkl
    python main.py --headless          # sans fenêtre (test rapide, stats dans le terminal)
"""
from __future__ import annotations

import argparse
import time

import numpy as np

import config
from algogen import persistence
from algogen.evolution import next_generation
from algogen.genome import Genome
from algogen.simulation import Simulation
from algogen.stats import collect, facts, update_champions
from algogen.world import World


class Evolution:
    """État de l'évolution, indépendant de l'affichage."""

    def __init__(self, seed: int, max_gens: int):
        self.seed = seed
        self.max_gens = max_gens
        self.world = World(seed)
        self.rng = np.random.default_rng(seed + 2)
        self.history: list[dict] = []
        self.champions: dict = {}
        self.generation = 1
        self.prey_genomes = [Genome.random(self.rng) for _ in range(config.PREY_COUNT)]
        self.pred_genomes = [Genome.random(self.rng) for _ in range(config.PRED_COUNT)]
        self.sim = self.new_sim()

    def new_sim(self) -> Simulation:
        return Simulation(self.world, self.prey_genomes, self.pred_genomes, self.rng, self.generation)

    def end_generation(self) -> dict:
        """Calcule les stats de la génération finie et prépare les génomes suivants."""
        st = collect(self.sim)
        self.history.append(st)
        update_champions(self.champions, self.sim, st)
        self.prey_genomes = next_generation(self.sim.prey.genomes, self.sim.prey.fitness(), self.rng)
        self.pred_genomes = next_generation(self.sim.pred.genomes, self.sim.pred.fitness(), self.rng)
        return st

    def start_next(self):
        self.generation += 1
        self.sim = self.new_sim()

    @property
    def finished(self) -> bool:
        return len(self.history) >= self.max_gens

    # ------------------------------------------------------------------ sauvegarde
    def state(self) -> dict:
        return {
            "seed": self.seed, "generation": self.generation, "max_gens": self.max_gens,
            "prey_genomes": self.sim.prey.genomes, "pred_genomes": self.sim.pred.genomes,
            "history": self.history, "champions": self.champions,
            "rng": self.rng.bit_generator.state,
        }

    @staticmethod
    def from_state(s: dict, max_gens: int | None = None) -> "Evolution":
        ev = Evolution.__new__(Evolution)
        ev.seed = s["seed"]
        ev.world = World(ev.seed)
        ev.rng = np.random.default_rng()
        ev.rng.bit_generator.state = s["rng"]
        ev.history, ev.champions = s["history"], s["champions"]
        ev.generation = s["generation"]
        ev.max_gens = max(max_gens or s["max_gens"], len(ev.history) + 1)
        ev.prey_genomes, ev.pred_genomes = s["prey_genomes"], s["pred_genomes"]
        ev.sim = ev.new_sim()
        return ev


# ---------------------------------------------------------------------- mode sans fenêtre
def run_headless(ev: Evolution):
    while not ev.finished:
        t0 = time.perf_counter()
        while not ev.sim.done:
            ev.sim.step()
        st = ev.end_generation()
        p, d = st["prey"], st["pred"]
        print(f"gén {st['gen']:3d} | {st['ticks']:4d} ticks | "
              f"proies surv {p['survivors']:2d}/{p['count']} fit {p['fit_mean']:6.0f}/{p['fit_max']:6.0f} mangé {p['eaten']:4d} | "
              f"préd surv {d['survivors']:2d}/{d['count']} fit {d['fit_mean']:6.0f}/{d['fit_max']:6.0f} proies {d['eaten']:3d} | "
              f"{time.perf_counter() - t0:.1f}s")
        if not ev.finished:
            ev.start_next()
    print("\nRésumé :")
    for f in facts(ev.history, ev.champions):
        print(" -", f)


# ---------------------------------------------------------------------- application
class App:
    def __init__(self, ev: Evolution):
        import pygame
        from ui.renderer import Renderer
        from ui.summary import SummaryScreen

        self.pg = pygame
        pygame.init()
        pygame.display.set_caption("Survie génétique")
        self.screen = pygame.display.set_mode((config.WINDOW_W, config.WINDOW_H), pygame.RESIZABLE)
        self.clock = pygame.time.Clock()
        self.ev = ev
        self.renderer = Renderer(ev.world)
        self.summary = SummaryScreen()
        self.state = "sim"              # sim | overlay | summary | replay
        self.speed_i = 0
        self.paused = False
        self.turbo = False
        self.tps = 0.0
        self.show_temp = False
        self.show_vision = False
        self.selected = None
        self.message, self.message_t = "", 0.0
        self.overlay_t = 0.0
        self.overlay_hold = False
        self.last_stats = None
        self.facts: list[str] = []
        self.replay_sim = None

    # Raccourcis utilisés par le renderer.
    @property
    def sim(self):
        return self.replay_sim if self.state == "replay" else self.ev.sim

    @property
    def history(self):
        return self.ev.history

    @property
    def max_gens(self):
        return self.ev.max_gens

    def notify(self, msg: str):
        self.message, self.message_t = msg, 4.0

    # ------------------------------------------------------------------
    def run(self):
        pg = self.pg
        running = True
        while running:
            dt = self.clock.tick(config.FPS) / 1000
            for e in pg.event.get():
                if e.type == pg.QUIT:
                    running = False
                elif e.type == pg.KEYDOWN:
                    running = self.on_key(e.key)
                elif e.type == pg.MOUSEBUTTONDOWN and e.button == 1 and self.state in ("sim", "replay"):
                    self.selected = self.renderer.pick(self.sim, e.pos)
            self.update(dt)
            self.draw()
        pg.quit()

    def on_key(self, k) -> bool:
        pg = self.pg
        if self.state == "summary":
            if k == pg.K_ESCAPE:
                return False
            if k == pg.K_r:
                self.start_replay()
            elif k == pg.K_s:
                self.save()
            else:
                self.summary.key(k)
            return True

        if self.state == "overlay":
            if k in (pg.K_SPACE, pg.K_RETURN):
                self.leave_overlay()
            elif k == pg.K_p:
                self.overlay_hold = not self.overlay_hold
            elif k == pg.K_ESCAPE:
                return False
            return True

        # sim / replay
        if k == pg.K_ESCAPE:
            if self.state == "replay":
                self.state = "summary"
                return True
            return False
        if k == pg.K_SPACE:
            self.paused = not self.paused
        elif k in (pg.K_PLUS, pg.K_KP_PLUS, pg.K_EQUALS, pg.K_UP):
            self.speed_i = min(self.speed_i + 1, len(config.SPEEDS) - 1)
        elif k in (pg.K_MINUS, pg.K_KP_MINUS, pg.K_DOWN):
            self.speed_i = max(self.speed_i - 1, 0)
        elif k == pg.K_TAB:
            self.turbo = not self.turbo
        elif k == pg.K_c:
            self.show_temp = not self.show_temp
        elif k == pg.K_v:
            self.show_vision = not self.show_vision
        elif k == pg.K_s and self.state == "sim":
            self.save()
        elif k == pg.K_l and self.state == "sim":
            self.load()
        elif k == pg.K_e and self.state == "sim" and self.ev.history:
            self.open_summary()
        return True

    # ------------------------------------------------------------------
    def update(self, dt):
        self.message_t = max(0.0, self.message_t - dt)
        if self.message_t == 0:
            self.message = ""

        if self.state in ("sim", "replay") and not self.paused:
            sim = self.sim
            t0 = time.perf_counter()
            n = 0
            if self.turbo:
                while not sim.done and time.perf_counter() - t0 < 0.030:
                    sim.step()
                    n += 1
                self.tps = 0.8 * self.tps + 0.2 * (n / max(dt, 1e-3))
            else:
                for _ in range(config.SPEEDS[self.speed_i]):
                    if sim.done:
                        break
                    sim.step()
            if sim.done:
                if self.state == "replay":
                    self.state = "summary"
                else:
                    self.last_stats = self.ev.end_generation()
                    self.state = "overlay"
                    self.overlay_hold = False
                    self.overlay_t = config.OVERLAY_SECONDS if not self.turbo else min(1.5, config.OVERLAY_SECONDS)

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
        self.facts = facts(self.ev.history, self.ev.champions)
        self.state = "summary"

    def start_replay(self):
        ch = self.ev.champions
        if not ch:
            return
        prey = [ch["prey"]["genome"].copy() for _ in range(10)] if "prey" in ch else []
        pred = [ch["pred"]["genome"].copy() for _ in range(3)] if "pred" in ch else []
        self.replay_sim = Simulation(self.ev.world, prey, pred, np.random.default_rng(), generation=0)
        self.selected = ("prey", 0) if prey else ("pred", 0)
        self.paused = False
        self.state = "replay"

    def save(self):
        path = persistence.save(self.ev.state())
        self.notify(f"Sauvegardé : saves/{path.name}")

    def load(self):
        try:
            ev = Evolution.from_state(persistence.load())
        except FileNotFoundError:
            self.notify("Aucune sauvegarde (saves/latest.pkl)")
            return
        self.ev = ev
        self.renderer = type(self.renderer)(ev.world)
        self.selected = None
        self.notify(f"Chargé : génération {ev.generation}")

    # ------------------------------------------------------------------
    def draw(self):
        from ui import widgets as W
        from ui.overlay import draw_generation_overlay

        self.screen = self.pg.display.get_surface()
        if self.state == "summary":
            self.summary.draw(self.screen, self.ev.history, self.ev.champions, self.facts, self.message)
        else:
            self.screen.fill(W.BG)
            if self.turbo and self.state != "overlay":
                self.renderer.layout(self.screen)
                W.text(self.screen, "TURBO : rendu du monde désactivé (Tab pour revenir)",
                       self.renderer.view.center, 18, W.DIM, anchor="center")
            else:
                self.renderer.draw_world(self.screen, self.sim, self.selected, self.show_temp, self.show_vision)
            self.renderer.draw_panel(self.screen, self)
            if self.state == "overlay":
                prev = self.ev.history[-2] if len(self.ev.history) > 1 else None
                draw_generation_overlay(self.screen, self.renderer.view, self.last_stats, prev,
                                        self.overlay_t, self.overlay_hold, self.ev.finished)
        self.pg.display.flip()


def main():
    ap = argparse.ArgumentParser(description="Simulation de survie par algorithme génétique")
    ap.add_argument("--generations", type=int, default=config.GENERATIONS)
    ap.add_argument("--seed", type=int, default=config.SEED)
    ap.add_argument("--load", help="fichier de sauvegarde à reprendre (ex. saves/latest.pkl)")
    ap.add_argument("--headless", action="store_true", help="sans fenêtre, stats dans le terminal")
    args = ap.parse_args()

    if args.load:
        ev = Evolution.from_state(persistence.load(args.load), args.generations)
    else:
        seed = args.seed if args.seed is not None else int(np.random.default_rng().integers(1_000_000))
        ev = Evolution(seed, args.generations)

    if args.headless:
        run_headless(ev)
    else:
        App(ev).run()


if __name__ == "__main__":
    main()
