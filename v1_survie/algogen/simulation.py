"""Une génération : proies + prédateurs dans le monde, tick par tick."""
from __future__ import annotations

import numpy as np

import config
from .genome import Genome
from .species import Species, nearest_in_view, ray_sensors
from .world import World


class Simulation:
    def __init__(self, world: World, prey_genomes: list[Genome], pred_genomes: list[Genome],
                 rng: np.random.Generator, generation: int = 1, max_ticks: int = config.GEN_TICKS):
        self.world = world
        self.rng = rng
        self.generation = generation
        self.max_ticks = max_ticks
        world.reset_food()
        self.prey = Species("Proies", False, prey_genomes, world, rng)
        self.pred = Species("Prédateurs", True, pred_genomes, world, rng)
        self.tick = 0
        self.extinct_tick = {"prey": None, "pred": None}

    @property
    def done(self) -> bool:
        return self.tick >= self.max_ticks or (self.prey.alive_count == 0 and self.pred.alive_count == 0)

    def species(self, key: str) -> Species:
        return self.prey if key == "prey" else self.pred

    # ------------------------------------------------------------------
    def _inputs(self, sp: Species, targets, t_valid, threats, m_valid, exclude_self) -> np.ndarray:
        _, ta, tc = nearest_in_view(sp.pos, sp.heading, sp.vision, sp.fov_half, targets, t_valid)
        _, ma, mc = nearest_in_view(sp.pos, sp.heading, sp.vision, sp.fov_half, threats, m_valid, exclude_self)
        rays = ray_sensors(sp.pos, sp.heading, sp.vision, self.world)
        energy = np.clip(sp.energy / sp.max_energy, 0, 1)
        temp = self.world.temperature(sp.pos, self.tick) - sp.temp_pref
        terrain = self.world.terrain_speed(sp.pos)
        return np.column_stack([ta, tc, ma, mc, rays, energy, temp, terrain])

    def step(self):
        w, prey, pred = self.world, self.prey, self.pred

        # 1. Perception + décision (proies : cible = nourriture, menace = prédateurs ;
        #    prédateurs : cible = proies, « menace » = prédateur concurrent le plus proche).
        prey.think(self._inputs(prey, w.food, None, pred.pos, pred.alive, False))
        pred.think(self._inputs(pred, prey.pos, prey.alive, pred.pos, pred.alive, True))

        # 2. Mouvement + dépense d'énergie.
        prey.move(w, self.tick)
        pred.move(w, self.tick)

        # 3. Les proies mangent la nourriture touchée.
        if len(w.food) and prey.alive.any():
            d = np.hypot(prey.pos[:, None, 0] - w.food[None, :, 0], prey.pos[:, None, 1] - w.food[None, :, 1])
            contact = (d < prey.size[:, None] + config.FOOD_RADIUS) & prey.alive[:, None]
            eaters, foods = _pick_pairs(contact, d)
            if len(eaters):
                prey.energy[eaters] = np.minimum(prey.energy[eaters] + config.FOOD_ENERGY, prey.max_energy[eaters])
                prey.eaten[eaters] += 1
                w.food = np.delete(w.food, foods, axis=0)

        # 4. Les prédateurs mangent les proies touchées (s'ils sont assez gros et ont digéré).
        if pred.alive.any() and prey.alive.any():
            d = np.hypot(pred.pos[:, None, 0] - prey.pos[None, :, 0], pred.pos[:, None, 1] - prey.pos[None, :, 1])
            contact = ((d < pred.size[:, None] + prey.size[None, :] * 0.8)
                       & (pred.alive & (pred.cooldown == 0))[:, None]
                       & prey.alive[None, :]
                       & (pred.size[:, None] >= config.PRED_SIZE_RATIO * prey.size[None, :]))
            hunters, victims = _pick_pairs(contact, d)
            if len(hunters):
                gain = config.PREY_ENERGY_GAIN + 0.5 * np.maximum(prey.energy[victims], 0)
                pred.energy[hunters] = np.minimum(pred.energy[hunters] + gain, pred.max_energy[hunters])
                pred.eaten[hunters] += 1
                pred.cooldown[hunters] = config.DIGEST_TICKS
                mask = np.zeros(prey.n, dtype=bool)
                mask[victims] = True
                prey.kill(mask, "mangé", self.tick)

        # 5. Morts de faim / de froid-chaleur.
        prey.starve(self.tick)
        pred.starve(self.tick)
        for key, sp in (("prey", prey), ("pred", pred)):
            if self.extinct_tick[key] is None and sp.n and sp.alive_count == 0:
                self.extinct_tick[key] = self.tick

        # 6. La nourriture repousse selon la saison.
        w.grow(self.tick)
        self.tick += 1


def _pick_pairs(contact: np.ndarray, d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Chaque ligne prend sa colonne en contact la plus proche ; une colonne ne sert qu'une fois."""
    has = contact.any(axis=1)
    if not has.any():
        return np.array([], dtype=int), np.array([], dtype=int)
    rows = np.flatnonzero(has)
    cols = np.where(contact, d, np.inf)[rows].argmin(axis=1)
    _, first = np.unique(cols, return_index=True)
    return rows[first], cols[first]
