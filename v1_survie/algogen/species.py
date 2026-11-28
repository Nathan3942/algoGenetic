"""Population d'une espèce, stockée en tableaux NumPy pour simuler vite."""
from __future__ import annotations

import numpy as np

import config
from .genome import Genome, TRAIT_NAMES, TRAIT_MIN, TRAIT_MAX, N_IN
from .world import World

RAY_OFFSETS = np.array([-0.5, 0.0, 0.5])     # rayons gauche / centre / droite (rad)


class Species:
    def __init__(self, name: str, is_pred: bool, genomes: list[Genome], world: World,
                 rng: np.random.Generator):
        self.name = name
        self.is_pred = is_pred
        self.genomes = genomes
        self.n = n = len(genomes)

        genes = np.array([g.traits for g in genomes]).reshape(n, len(TRAIT_NAMES))
        vals = TRAIT_MIN + genes * (TRAIT_MAX - TRAIT_MIN)
        self.traits = {k: vals[:, i] for i, k in enumerate(TRAIT_NAMES)}
        self.size = self.traits["taille"]
        self.max_speed = self.traits["vitesse"]
        self.vision = self.traits["vision"]
        self.fov_half = np.radians(self.traits["champ"]) / 2
        self.temp_pref = self.traits["temp_pref"]
        self.hue = self.traits["teinte"]

        self.W1 = np.stack([g.w1 for g in genomes]) if n else np.zeros((0, config.HIDDEN, N_IN + 1))
        self.W2 = np.stack([g.w2 for g in genomes]) if n else np.zeros((0, 2, config.HIDDEN + 1))

        self.max_energy = 50 + self.size * config.ENERGY_PER_SIZE
        self.energy = self.max_energy * config.START_ENERGY
        self.pos = world.random_free_positions(n, rng)
        self.heading = rng.uniform(-np.pi, np.pi, n)
        self.alive = np.ones(n, dtype=bool)
        self.age = np.zeros(n, dtype=int)
        self.eaten = np.zeros(n, dtype=int)            # nourriture (proies) ou proies (prédateurs)
        self.cooldown = np.zeros(n, dtype=int)
        self.spent = np.zeros(n)
        self.climate_loss = np.zeros(n)
        self.speed_now = np.zeros(n)
        self.death_cause = np.array([""] * n, dtype=object)
        self.death_tick = np.full(n, -1)

        self.inputs = np.zeros((n, N_IN))
        self.hidden = np.zeros((n, self.W1.shape[1]))
        self.outputs = np.zeros((n, 2))

    # ------------------------------------------------------------------
    @property
    def alive_count(self) -> int:
        return int(self.alive.sum())

    def think(self, inputs: np.ndarray):
        self.inputs = inputs
        x = np.concatenate([inputs, np.ones((self.n, 1))], axis=1)
        self.hidden = np.tanh(np.einsum("nhi,ni->nh", self.W1, x))
        hb = np.concatenate([self.hidden, np.ones((self.n, 1))], axis=1)
        self.outputs = np.tanh(np.einsum("noh,nh->no", self.W2, hb))

    def move(self, world: World, tick: int):
        a = self.alive
        turn = self.outputs[:, 0] * config.TURN_RATE
        thrust = (self.outputs[:, 1] + 1) / 2
        self.heading = np.where(a, (self.heading + turn + np.pi) % (2 * np.pi) - np.pi, self.heading)
        speed = np.where(a, thrust * self.max_speed * world.terrain_speed(self.pos), 0.0)
        self.speed_now = speed
        self.pos = self.pos + np.column_stack([np.cos(self.heading), np.sin(self.heading)]) * speed[:, None]

        # Collisions avec les rochers : on repousse sur le bord.
        for rx, ry, rr in world.rocks:
            dx, dy = self.pos[:, 0] - rx, self.pos[:, 1] - ry
            d = np.hypot(dx, dy) + 1e-9
            lim = rr + self.size
            hit = d < lim
            if hit.any():
                self.pos[hit, 0] = rx + dx[hit] / d[hit] * lim[hit]
                self.pos[hit, 1] = ry + dy[hit] / d[hit] * lim[hit]
        self.pos[:, 0] = np.clip(self.pos[:, 0], self.size, world.w - self.size)
        self.pos[:, 1] = np.clip(self.pos[:, 1], self.size, world.h - self.size)

        # Dépense d'énergie.
        cost = (config.BASE_COST + config.SIZE_COST * self.size
                + config.MOVE_COST * (self.size / 8) * speed ** 2
                + config.VISION_COST * self.vision)
        climate = config.TEMP_COST * np.abs(world.temperature(self.pos, tick) - self.temp_pref)
        mult = config.PRED_COST_MULT if self.is_pred else 1.0
        total = (cost + climate) * mult * a
        self.energy = self.energy - total
        self.spent += total
        self.climate_loss += climate * mult * a
        self.cooldown = np.maximum(self.cooldown - 1, 0)
        self.age += a

    def kill(self, mask: np.ndarray, cause: str | np.ndarray, tick: int):
        mask = mask & self.alive
        if not mask.any():
            return
        self.alive &= ~mask
        self.death_cause[mask] = cause[mask] if isinstance(cause, np.ndarray) else cause
        self.death_tick[mask] = tick

    def starve(self, tick: int):
        dead = self.alive & (self.energy <= 0)
        if dead.any():
            share = self.climate_loss / np.maximum(self.spent, 1e-9)
            cause = np.where(share > 0.35, "climat", "faim").astype(object)
            self.kill(dead, cause, tick)

    def fitness(self) -> np.ndarray:
        weight = config.FIT_KILL if self.is_pred else config.FIT_FOOD
        return self.age + weight * self.eaten + config.FIT_SURVIVE_BONUS * self.alive


# ---------------------------------------------------------------------- capteurs
def nearest_in_view(pos, heading, vision, fov_half, targets, valid=None, exclude_self=False):
    """Pour chaque individu : (index, angle relatif / pi, proximité 0..1) de la cible visible la plus proche."""
    n = len(pos)
    none = (np.full(n, -1), np.zeros(n), np.zeros(n))
    if n == 0 or len(targets) == 0:
        return none
    dx = targets[None, :, 0] - pos[:, None, 0]
    dy = targets[None, :, 1] - pos[:, None, 1]
    d = np.hypot(dx, dy)
    ang = (np.arctan2(dy, dx) - heading[:, None] + np.pi) % (2 * np.pi) - np.pi
    mask = (d < vision[:, None]) & (np.abs(ang) <= fov_half[:, None])
    if valid is not None:
        mask &= valid[None, :]
    if exclude_self:
        np.fill_diagonal(mask, False)
    dm = np.where(mask, d, np.inf)
    idx = dm.argmin(axis=1)
    rows = np.arange(n)
    dmin = dm[rows, idx]
    found = np.isfinite(dmin)
    a = np.where(found, ang[rows, idx], 0.0) / np.pi
    close = np.where(found, 1 - dmin / vision, 0.0)
    return np.where(found, idx, -1), a, close


def ray_sensors(pos, heading, vision, world: World) -> np.ndarray:
    """Distance aux murs/rochers sur 3 rayons, 1 = collé, 0 = rien en vue."""
    if len(pos) == 0:
        return np.zeros((0, 3))
    ang = heading[:, None] + RAY_OFFSETS[None, :]
    ux, uy = np.cos(ang), np.sin(ang)
    x, y = pos[:, 0:1], pos[:, 1:2]
    with np.errstate(divide="ignore", invalid="ignore"):
        tx = np.where(ux > 1e-9, (world.w - x) / ux, np.where(ux < -1e-9, -x / ux, np.inf))
        ty = np.where(uy > 1e-9, (world.h - y) / uy, np.where(uy < -1e-9, -y / uy, np.inf))
    t = np.minimum(tx, ty)
    if len(world.rocks):
        rx, ry, rr = (world.rocks[:, i][None, None, :] for i in range(3))
        px, py = rx - x[..., None], ry - y[..., None]
        tp = px * ux[..., None] + py * uy[..., None]
        perp2 = px ** 2 + py ** 2 - tp ** 2
        hit = (tp > 0) & (perp2 < rr ** 2)
        th = np.where(hit, np.maximum(tp - np.sqrt(np.maximum(rr ** 2 - perp2, 0)), 0), np.inf)
        t = np.minimum(t, th.min(axis=2))
    return np.clip(1 - t / vision[:, None], 0, 1)
