"""Arène de serpents pilotés par des bots qui évoluent par algorithme génétique.

    python main.py                         # nouvelle évolution
    python main.py --generations 100 --seed 42
    python main.py --load saves/latest.pkl
    python main.py --headless              # sans fenêtre, stats dans le terminal
    python main.py --play                  # jouer contre des bots entraînés
"""
from __future__ import annotations

import argparse
import time

import numpy as np

import config
from snakegen import persistence
from snakegen.arena import Arena
from snakegen.evolution import next_generation
from snakegen.genome import Genome
from snakegen.checkpoints import save_checkpoint
from snakegen.stats import collect, facts, update_champion


class Evolution:
    def __init__(self, seed: int, max_gens: int):
        self.seed = seed
        self.max_gens = max_gens
        self.rng = np.random.default_rng(seed)
        self.history: list[dict] = []
        self.champion: dict | None = None
        self.generation = 1
        self.genomes = [Genome.random(self.rng) for _ in range(config.POP)]
        self.arena = Arena(self.genomes, self.rng, self.generation)

    def end_generation(self) -> dict:
        st = collect(self.arena)
        self.history.append(st)
        self.champion = update_champion(self.champion, self.arena, st)
        g = st["gen"]
        if g == 1 or g % config.CHECKPOINT_EVERY == 0 or self.finished:
            save_checkpoint(self.seed, g, [s.genome for s in self.arena.snakes], st)
        fit = np.array([s.fitness() for s in self.arena.snakes])
        self.genomes = next_generation([s.genome for s in self.arena.snakes], fit, self.rng)
        return st

    def start_next(self):
        self.generation += 1
        self.arena = Arena(self.genomes, self.rng, self.generation)

    @property
    def finished(self) -> bool:
        return len(self.history) >= self.max_gens

    def state(self) -> dict:
        return {"seed": self.seed, "generation": self.generation, "max_gens": self.max_gens,
                "genomes": [s.genome for s in self.arena.snakes], "history": self.history,
                "champion": self.champion, "rng": self.rng.bit_generator.state}

    @staticmethod
    def from_state(s: dict, max_gens: int | None = None) -> "Evolution":
        ev = Evolution.__new__(Evolution)
        ev.seed = s["seed"]
        ev.rng = np.random.default_rng()
        ev.rng.bit_generator.state = s["rng"]
        ev.history, ev.champion, ev.generation = s["history"], s["champion"], s["generation"]
        ev.max_gens = max(max_gens or s["max_gens"], len(ev.history) + 1)
        ev.genomes = s["genomes"]
        ev.arena = Arena(ev.genomes, ev.rng, ev.generation)
        return ev


def run_headless(ev: Evolution):
    while not ev.finished:
        t0 = time.perf_counter()
        while not ev.arena.done:
            ev.arena.step()
        st = ev.end_generation()
        d, tr = st["deaths"], st["traits"]
        print(f"gén {st['gen']:3d} | {st['ticks']:4d} ticks | surv {st['survivors']:2d}/{st['count']} | "
              f"fit moy {st['fit_mean']:6.1f} max {st['fit_max']:6.1f} | long. max {st['len_max']:5.0f} moy {st['len_mean']:5.1f} | "
              f"kills {st['kills']:2d} | mur {d['mur']:2d} coll. {d['collision']:2d} suic. {d['suicide']:2d} fam. {d['famine']:2d} | "
              f"boost {100 * st['boost']:3.0f}% | vis {tr['vision']:3.0f} vit {tr['vitesse']:.2f} agi {tr['agilité']:.3f} | "
              f"{time.perf_counter() - t0:.1f}s", flush=True)
        if not ev.finished:
            ev.start_next()
    print("\nRésumé :")
    for f in facts(ev.history, ev.champion):
        print(" -", f)


def main():
    ap = argparse.ArgumentParser(description="Serpents pilotés par algorithme génétique")
    ap.add_argument("--generations", type=int, default=config.GENERATIONS)
    ap.add_argument("--seed", type=int, default=config.SEED)
    ap.add_argument("--load", help="sauvegarde à reprendre (ex. saves/latest.pkl)")
    ap.add_argument("--headless", action="store_true", help="sans fenêtre, stats dans le terminal")
    ap.add_argument("--play", action="store_true", help="mode joueur : affronter des bots entraînés")
    args = ap.parse_args()

    if args.play:
        from play import PlayApp
        PlayApp().run()
        return

    if args.load:
        ev = Evolution.from_state(persistence.load(args.load), args.generations)
    else:
        seed = args.seed if args.seed is not None else int(np.random.default_rng().integers(1_000_000))
        ev = Evolution(seed, args.generations)

    if args.headless:
        run_headless(ev)
    else:
        from app import App
        App(ev).run()


if __name__ == "__main__":
    main()
