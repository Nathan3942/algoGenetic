"""Sélection par tournoi, élitisme, croisement et mutation."""
from __future__ import annotations

import numpy as np

import config
from .genome import Genome


def tournament(fitness: np.ndarray, rng: np.random.Generator, k: int = config.TOURNAMENT_K) -> int:
    idx = rng.choice(len(fitness), size=min(k, len(fitness)), replace=False)
    return int(idx[np.argmax(fitness[idx])])


def next_generation(genomes: list[Genome], fitness: np.ndarray, rng: np.random.Generator) -> list[Genome]:
    order = np.argsort(-fitness)
    new = [genomes[i].copy() for i in order[:config.ELITE]]
    while len(new) < len(genomes):
        a = genomes[tournament(fitness, rng)]
        if rng.random() < config.CROSSOVER_RATE:
            child = Genome.crossover(a, genomes[tournament(fitness, rng)], rng)
        else:
            child = a.copy()
        new.append(child.mutate(rng))
    return new
