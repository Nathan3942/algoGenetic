"""Environnement : terrain, rochers, nourriture, saisons et température."""
from __future__ import annotations

import numpy as np

import config

TERRAIN_NAMES = ["plaine", "foret", "marais"]


class World:
    def __init__(self, seed: int):
        self.seed = seed
        rng = np.random.default_rng(seed)
        self.rng = np.random.default_rng(seed + 1)
        self.w, self.h = config.WORLD_W, config.WORLD_H
        self.cell = config.TERRAIN_CELL
        self.gw = int(np.ceil(self.w / self.cell))
        self.gh = int(np.ceil(self.h / self.cell))

        self.terrain = self._make_terrain(rng)
        self.speed_grid = np.array([config.TERRAIN[n][0] for n in TERRAIN_NAMES])[self.terrain]
        self.rocks = self._make_rocks(rng)               # (K, 3) : x, y, r
        fert = np.array([config.TERRAIN[n][1] for n in TERRAIN_NAMES])[self.terrain].astype(float)
        fert[self._cells_in_rocks()] = 0.0
        self.fert_p = (fert / fert.sum()).ravel()

        self.food = np.zeros((0, 2))
        self._spawn_acc = 0.0

    # ------------------------------------------------------------------ génération
    def _make_terrain(self, rng) -> np.ndarray:
        noise = rng.random((self.gh, self.gw))
        for _ in range(5):          # flou : moyenne des voisins -> zones continues
            noise = (noise + np.roll(noise, 1, 0) + np.roll(noise, -1, 0)
                     + np.roll(noise, 1, 1) + np.roll(noise, -1, 1)) / 5
        q = noise.ravel().argsort().argsort().reshape(noise.shape) / noise.size
        t = np.zeros(noise.shape, dtype=int)
        t[q < config.TERRAIN_SHARE["marais"]] = 2
        t[q > 1 - config.TERRAIN_SHARE["foret"]] = 1
        return t

    def _make_rocks(self, rng) -> np.ndarray:
        rocks = []
        tries = 0
        while len(rocks) < config.ROCK_COUNT and tries < 500:
            tries += 1
            r = rng.uniform(*config.ROCK_RADIUS)
            x = rng.uniform(r + 40, self.w - r - 40)
            y = rng.uniform(r + 40, self.h - r - 40)
            if all(np.hypot(x - rx, y - ry) > r + rr + 30 for rx, ry, rr in rocks):
                rocks.append((x, y, r))
        return np.array(rocks).reshape(-1, 3)

    def _cells_in_rocks(self) -> np.ndarray:
        ys, xs = np.mgrid[0:self.gh, 0:self.gw]
        cx, cy = (xs + 0.5) * self.cell, (ys + 0.5) * self.cell
        mask = np.zeros((self.gh, self.gw), dtype=bool)
        for x, y, r in self.rocks:
            mask |= np.hypot(cx - x, cy - y) < r
        return mask

    # ------------------------------------------------------------------ requêtes
    def in_rock(self, pos: np.ndarray, margin: float | np.ndarray = 0.0) -> np.ndarray:
        if len(self.rocks) == 0 or len(pos) == 0:
            return np.zeros(len(pos), dtype=bool)
        d = np.hypot(pos[:, None, 0] - self.rocks[None, :, 0], pos[:, None, 1] - self.rocks[None, :, 1])
        m = margin[:, None] if isinstance(margin, np.ndarray) else margin
        return (d < self.rocks[None, :, 2] + m).any(axis=1)

    def random_free_positions(self, n: int, rng: np.random.Generator, margin: float = 15.0) -> np.ndarray:
        pos = np.column_stack([rng.uniform(margin, self.w - margin, n), rng.uniform(margin, self.h - margin, n)])
        for _ in range(50):
            bad = self.in_rock(pos, margin)
            if not bad.any():
                break
            k = int(bad.sum())
            pos[bad] = np.column_stack([rng.uniform(margin, self.w - margin, k), rng.uniform(margin, self.h - margin, k)])
        return pos

    def cell_index(self, pos: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        ix = np.clip((pos[:, 0] // self.cell).astype(int), 0, self.gw - 1)
        iy = np.clip((pos[:, 1] // self.cell).astype(int), 0, self.gh - 1)
        return iy, ix

    def terrain_speed(self, pos: np.ndarray) -> np.ndarray:
        iy, ix = self.cell_index(pos)
        return self.speed_grid[iy, ix]

    @staticmethod
    def season(tick: int) -> int:
        phase = (tick % config.YEAR_TICKS) / config.YEAR_TICKS
        return min(int(phase * len(config.SEASONS)), len(config.SEASONS) - 1)

    def temp_offset(self, tick: int) -> float:
        return config.SEASONS[self.season(tick)][2]

    def temperature(self, pos: np.ndarray, tick: int) -> np.ndarray:
        return np.clip(pos[:, 1] / self.h + self.temp_offset(tick), 0.0, 1.0)

    # ------------------------------------------------------------------ nourriture
    def reset_food(self):
        self.food = np.zeros((0, 2))
        self._spawn_acc = 0.0
        self.spawn_food(config.FOOD_INITIAL)

    def spawn_food(self, n: int):
        n = min(n, config.FOOD_MAX - len(self.food))
        if n <= 0:
            return
        cells = self.rng.choice(self.fert_p.size, size=n, p=self.fert_p)
        iy, ix = np.divmod(cells, self.gw)
        pos = np.column_stack([(ix + self.rng.random(n)) * self.cell, (iy + self.rng.random(n)) * self.cell])
        pos = pos[(pos[:, 0] < self.w) & (pos[:, 1] < self.h)]
        pos = pos[~self.in_rock(pos, config.FOOD_RADIUS)]
        self.food = np.vstack([self.food, pos])

    def grow(self, tick: int):
        self._spawn_acc += config.FOOD_SPAWN_PER_TICK * config.SEASONS[self.season(tick)][1]
        n = int(self._spawn_acc)
        if n:
            self._spawn_acc -= n
            self.spawn_food(n)
