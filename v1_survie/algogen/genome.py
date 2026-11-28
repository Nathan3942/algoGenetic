"""Génome : traits physiques + poids d'un petit réseau de neurones."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

import config

TRAIT_NAMES = list(config.TRAITS.keys())
TRAIT_MIN = np.array([v[0] for v in config.TRAITS.values()])
TRAIT_MAX = np.array([v[1] for v in config.TRAITS.values()])

INPUT_NAMES = [
    "angle cible", "proximité cible",
    "angle menace", "proximité menace",
    "obstacle G", "obstacle C", "obstacle D",
    "énergie", "écart temp.", "terrain",
]
OUTPUT_NAMES = ["tourner", "avancer"]
N_IN, N_OUT = len(INPUT_NAMES), len(OUTPUT_NAMES)


@dataclass
class Genome:
    traits: np.ndarray      # (T,) dans [0, 1]
    w1: np.ndarray          # (H, N_IN + 1)   (+1 = biais)
    w2: np.ndarray          # (N_OUT, H + 1)

    @staticmethod
    def random(rng: np.random.Generator, hidden: int = config.HIDDEN) -> "Genome":
        return Genome(
            traits=rng.random(len(TRAIT_NAMES)),
            w1=rng.normal(0, 1.0, (hidden, N_IN + 1)),
            w2=rng.normal(0, 1.0, (N_OUT, hidden + 1)),
        )

    def copy(self) -> "Genome":
        return Genome(self.traits.copy(), self.w1.copy(), self.w2.copy())

    def decoded(self) -> dict[str, float]:
        vals = TRAIT_MIN + self.traits * (TRAIT_MAX - TRAIT_MIN)
        return dict(zip(TRAIT_NAMES, vals.tolist()))

    @staticmethod
    def crossover(a: "Genome", b: "Genome", rng: np.random.Generator) -> "Genome":
        # Traits : mélange pondéré aléatoire par gène.
        alpha = rng.random(a.traits.shape)
        traits = alpha * a.traits + (1 - alpha) * b.traits
        # Réseau : chaque neurone caché (ligne de w1 + colonne de w2) vient d'un seul parent,
        # pour garder des « fonctions » cohérentes.
        pick = rng.random(a.w1.shape[0]) < 0.5
        w1 = np.where(pick[:, None], a.w1, b.w1)
        w2 = a.w2.copy()
        cols = np.append(pick, rng.random() < 0.5)          # dernière colonne = biais
        w2[:, ~cols] = b.w2[:, ~cols]
        return Genome(traits, w1, w2)

    def mutate(self, rng: np.random.Generator,
               rate: float = config.MUTATION_RATE,
               sigma_t: float = config.MUTATION_SIGMA_TRAIT,
               sigma_w: float = config.MUTATION_SIGMA_WEIGHT) -> "Genome":
        def _mut(arr, sigma, lo, hi):
            mask = rng.random(arr.shape) < rate
            arr = arr + mask * rng.normal(0, sigma, arr.shape)
            return np.clip(arr, lo, hi)

        self.traits = _mut(self.traits, sigma_t, 0.0, 1.0)
        self.w1 = _mut(self.w1, sigma_w, -4.0, 4.0)
        self.w2 = _mut(self.w2, sigma_w, -4.0, 4.0)
        return self
