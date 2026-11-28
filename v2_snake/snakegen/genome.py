"""Génome d'un serpent : gènes physiques + couleur + poids de son réseau de neurones."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

import config

S = config.SECTORS
INPUT_NAMES = ([f"nourriture {i * 360 // S}°" for i in range(S)]
               + [f"danger {i * 360 // S}°" for i in range(S)]
               + ["longueur", "dist. au centre"])
OUTPUT_NAMES = ["tourner", "boost"]
N_IN, N_OUT = len(INPUT_NAMES), len(OUTPUT_NAMES)

TRAIT_NAMES = list(config.TRAITS.keys())
TRAIT_MIN = np.array([v[0] for v in config.TRAITS.values()])
TRAIT_MAX = np.array([v[1] for v in config.TRAITS.values()])


@dataclass
class Genome:
    hue: float
    w1: np.ndarray          # (H, N_IN + 1)
    w2: np.ndarray          # (N_OUT, H + 1)
    traits: np.ndarray      # (T,) dans [0, 1], décodés via config.TRAITS

    @staticmethod
    def random(rng: np.random.Generator, hidden: int = config.HIDDEN) -> "Genome":
        return Genome(float(rng.random()),
                      rng.normal(0, 1.0, (hidden, N_IN + 1)),
                      rng.normal(0, 1.0, (N_OUT, hidden + 1)),
                      rng.random(len(TRAIT_NAMES)))

    def copy(self) -> "Genome":
        return Genome(self.hue, self.w1.copy(), self.w2.copy(), self.traits.copy())

    def decoded(self) -> dict[str, float]:
        vals = TRAIT_MIN + self.traits * (TRAIT_MAX - TRAIT_MIN)
        return dict(zip(TRAIT_NAMES, vals.tolist()))

    @staticmethod
    def crossover(a: "Genome", b: "Genome", rng: np.random.Generator) -> "Genome":
        # Réseau : chaque neurone caché (ligne de w1 + colonne de w2) vient d'un seul parent.
        pick = rng.random(a.w1.shape[0]) < 0.5
        w1 = np.where(pick[:, None], a.w1, b.w1)
        cols = np.append(pick, rng.random() < 0.5)
        w2 = np.where(cols[None, :], a.w2, b.w2)
        # Gènes physiques : mélange pondéré aléatoire par gène.
        alpha = rng.random(a.traits.shape)
        traits = alpha * a.traits + (1 - alpha) * b.traits
        hue = a.hue if rng.random() < 0.5 else b.hue
        return Genome(hue, w1, w2, traits)

    def mutate(self, rng: np.random.Generator, rate: float = config.MUTATION_RATE,
               sigma: float = config.MUTATION_SIGMA) -> "Genome":
        for name in ("w1", "w2"):
            arr = getattr(self, name)
            mask = rng.random(arr.shape) < rate
            setattr(self, name, np.clip(arr + mask * rng.normal(0, sigma, arr.shape), -4, 4))
        mask = rng.random(self.traits.shape) < config.MUTATION_RATE_TRAIT
        self.traits = np.clip(self.traits + mask * rng.normal(0, config.MUTATION_SIGMA_TRAIT, self.traits.shape), 0, 1)
        self.hue = float((self.hue + rng.normal(0, config.MUTATION_SIGMA_HUE)) % 1.0)
        return self
