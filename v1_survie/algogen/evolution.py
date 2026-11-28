"""Sélection par tournoi, élitisme, croisement et mutation."""
from __future__ import annotations

import numpy as np

import config
from .genome import Genome


def tournament(fitness: np.ndarray, rng: np.random.Generator, k: int = config.TOURNAMENT_K) -> int:
    n = len(fitness)
    idx = rng.choice(n, size=min(k, n), replace=False)
    return int(idx[np.argmax(fitness[idx])])


def next_generation(genomes: list[Genome], fitness: np.ndarray, rng: np.random.Generator,
                    size: int | None = None) -> list[Genome]:
    size = len(genomes) if size is None else size
    if not genomes:
        return []
    order = np.argsort(-fitness)
    new = [genomes[i].copy() for i in order[:min(config.ELITE, size)]]
    while len(new) < size:
        a = genomes[tournament(fitness, rng)]
        if rng.random() < config.CROSSOVER_RATE:
            b = genomes[tournament(fitness, rng)]
            child = Genome.crossover(a, b, rng)
        else:
            child = a.copy()
        new.append(child.mutate(rng))
    return new
