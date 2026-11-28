"""Arène circulaire : serpents, granules, collisions, capteurs. Une génération = une partie."""
from __future__ import annotations

import math

import numpy as np

import config
from .genome import Genome

SECTOR_W = 2 * np.pi / config.SECTORS


class Snake:
    def __init__(self, sid: int, genome: Genome, pos, heading: float, is_player: bool = False):
        self.id = sid
        self.genome = genome
        self.is_player = is_player
        t = genome.decoded()
        self.vision, self.speed, self.agility = t["vision"], t["vitesse"], t["agilité"]
        self.metab = (config.METAB_BASE + config.VISION_COST * (self.vision / 260) ** 2
                      + config.SPEED_COST * (self.speed / 2.6) ** 2
                      + config.AGILITY_COST * (self.agility / 0.13) ** 2)
        self.head = np.array(pos, dtype=float)
        self.heading = heading
        self.length = float(config.START_LEN)
        back = -np.array([math.cos(heading), math.sin(heading)])
        k = np.arange(config.START_LEN, 0, -1)[:, None]          # queue d'abord
        self.body = self.head + back * k * config.SPACING
        self.alive = True
        self.age = 0
        self.kills = 0
        self.eaten = 0.0
        self.max_len = self.length
        self.boost_ticks = 0
        self.boosting = False
        self._boost_acc = 0
        self.death_cause = ""
        self.death_tick = -1
        self.killer = -1
        self.inputs = np.zeros(len(genome.w1[0]) - 1)
        self.hidden = np.zeros(len(genome.w1))
        self.outputs = np.zeros(2)

    @property
    def radius(self) -> float:
        return min(config.MAX_RADIUS, config.BASE_RADIUS + config.RADIUS_GROWTH * self.length)

    def fitness(self) -> float:
        return (config.FIT_LENGTH * (self.max_len - config.START_LEN) + config.FIT_KILL * self.kills
                + config.FIT_AGE * self.age + config.FIT_SURVIVE_BONUS * self.alive)

    def advance(self, speed: float):
        self.head = self.head + np.array([math.cos(self.heading), math.sin(self.heading)]) * speed
        last = self.body[-1]
        d = math.hypot(self.head[0] - last[0], self.head[1] - last[1])
        new = []
        while d >= config.SPACING:
            last = last + (self.head - last) / d * config.SPACING
            new.append(last)
            d = math.hypot(self.head[0] - last[0], self.head[1] - last[1])
        if new:
            self.body = np.vstack([self.body, new])
        n = max(2, int(self.length))
        if len(self.body) > n:
            self.body = self.body[-n:]


class Arena:
    def __init__(self, genomes: list[Genome], rng: np.random.Generator, generation: int = 1,
                 max_ticks: int = config.GEN_TICKS, end_when_alive: int = config.END_WHEN_ALIVE,
                 player: Genome | None = None, respawn: bool = False):
        """player : génome (traits) du serpent contrôlé par l'humain ; respawn : les bots morts reviennent."""
        self.rng = rng
        self.generation = generation
        self.max_ticks = max_ticks
        self.end_when_alive = end_when_alive if len(genomes) > end_when_alive else 0
        self.R = config.ARENA_R
        self.tick = 0
        self.snakes = [Snake(i, g, p, h) for i, (g, p, h) in
                       enumerate(zip(genomes, self._spawn_points(len(genomes)), rng.uniform(-np.pi, np.pi, len(genomes))))]
        self.pool = genomes                     # génomes utilisés pour faire réapparaître des bots
        self.respawn = respawn
        self._respawn_at: list[int] = []
        self.player: Snake | None = None
        self.player_turn, self.player_boost = 0.0, False
        if player is not None:
            self.player = Snake(len(self.snakes), player, self._free_point(), float(rng.uniform(-np.pi, np.pi)), True)
            self.snakes.append(self.player)
        self.food = np.zeros((0, 2))
        self.food_val = np.zeros(0)
        self.food_hue = np.zeros(0)
        self._add_food(self._random_disc(config.FOOD_TARGET), np.full(config.FOOD_TARGET, config.FOOD_VALUE))
        self.deaths: list[tuple[int, int, str, int]] = []      # (tick, victime, cause, tueur)

    # ------------------------------------------------------------------ utilitaires
    def _random_disc(self, n: int, frac: float = 0.97) -> np.ndarray:
        r = self.R * frac * np.sqrt(self.rng.random(n))
        t = self.rng.uniform(0, 2 * np.pi, n)
        return np.column_stack([r * np.cos(t), r * np.sin(t)])

    def _spawn_points(self, n: int) -> np.ndarray:
        pts = []
        for _ in range(n):
            for _try in range(40):
                p = self._random_disc(1, 0.8)[0]
                if all(math.hypot(*(p - q)) > 110 for q in pts):
                    break
            pts.append(p)
        return np.array(pts).reshape(-1, 2)

    def _free_point(self) -> np.ndarray:
        """Point de l'arène le plus éloigné des serpents existants (parmi quelques candidats)."""
        cands = self._random_disc(30, 0.8)
        alive = [s for s in getattr(self, "snakes", []) if s.alive]
        if not alive:
            return cands[0]
        pts = np.vstack([s.body[::3] for s in alive] + [np.array([s.head for s in alive])])
        d = np.hypot(cands[:, None, 0] - pts[None, :, 0], cands[:, None, 1] - pts[None, :, 1]).min(axis=1)
        return cands[d.argmax()]

    def _spawn_bot(self):
        g = self.pool[int(self.rng.integers(len(self.pool)))]
        s = Snake(len(self.snakes), g, self._free_point(), float(self.rng.uniform(-np.pi, np.pi)))
        self.snakes.append(s)

    def _add_food(self, pos: np.ndarray, val: np.ndarray):
        self.food = np.vstack([self.food, pos])
        self.food_val = np.concatenate([self.food_val, val])
        self.food_hue = np.concatenate([self.food_hue, self.rng.random(len(pos))])

    @property
    def alive(self) -> list[Snake]:
        return [s for s in self.snakes if s.alive]

    @property
    def alive_count(self) -> int:
        return sum(s.alive for s in self.snakes)

    @property
    def done(self) -> bool:
        return self.tick >= self.max_ticks or self.alive_count <= self.end_when_alive

    # ------------------------------------------------------------------ tick
    def step(self):
        snakes = self.alive
        if not snakes:
            self.tick += 1
            return
        n = len(snakes)
        heads = np.array([s.head for s in snakes])
        heading = np.array([s.heading for s in snakes])
        rad = np.array([s.radius for s in snakes])

        # Tous les points de corps (+ têtes) avec leur propriétaire.
        pts = np.vstack([np.vstack([s.body, s.head]) for s in snakes])
        owner = np.concatenate([np.full(len(s.body) + 1, i) for i, s in enumerate(snakes)])
        prad = rad[owner]
        # Rang de chaque point depuis la tête (0 = tête) ; le cou (premiers points) ne compte pas
        # pour se mordre soi-même.
        from_head = np.concatenate([np.arange(len(s.body), -1, -1) for s in snakes])
        neck = np.ceil(3 * rad / config.SPACING).astype(int) + config.NECK
        far = from_head >= neck[owner]
        other = owner[None, :] != np.arange(n)[:, None]
        solid = other | far[None, :]            # ce qu'une tête peut percuter : les autres + son propre corps hors cou
        dB = np.hypot(pts[None, :, 0] - heads[:, None, 0], pts[None, :, 1] - heads[:, None, 1])

        # 1. Collisions : tête contre un corps (le sien compris = suicide), ou contre le bord.
        hit = (dB < prad[None, :] + rad[:, None] * 0.6) & solid
        dead = hit.any(axis=1)
        wall = np.hypot(heads[:, 0], heads[:, 1]) + rad > self.R
        killer = np.where(dead, owner[np.where(hit, dB, np.inf).argmin(axis=1)], -1)
        for i in np.flatnonzero(dead | wall):
            s = snakes[i]
            if wall[i] and not dead[i]:
                self._kill(s, "mur", -1)
            elif killer[i] == i:
                self._kill(s, "suicide", -1)
            else:
                k = snakes[killer[i]]
                k.kills += 1
                self._kill(s, "collision", k.id)
        alive_now = ~(dead | wall)

        # 2. Manger les granules.
        if len(self.food):
            dF = np.hypot(self.food[None, :, 0] - heads[:, None, 0], self.food[None, :, 1] - heads[:, None, 1])
            contact = (dF < rad[:, None] + config.EAT_RADIUS) & alive_now[:, None]
            eaters, foods = _pick_pairs(contact, dF)
            if len(eaters):
                for e, f in zip(eaters, foods):
                    s = snakes[e]
                    s.length += self.food_val[f]
                    s.eaten += self.food_val[f]
                    s.max_len = max(s.max_len, s.length)
                keep = np.ones(len(self.food), dtype=bool)
                keep[foods] = False
                dF = dF[:, keep]
                self.food, self.food_val, self.food_hue = self.food[keep], self.food_val[keep], self.food_hue[keep]
        else:
            dF = np.zeros((n, 0))

        # 3. Capteurs (sur les mêmes distances) -> décision -> mouvement.
        valid = alive_now[owner][None, :] & solid      # on voit aussi son propre corps (hors cou)
        inputs = self._sense(heads, heading, pts, dB, valid, dF, snakes)
        W1 = np.stack([s.genome.w1 for s in snakes])
        W2 = np.stack([s.genome.w2 for s in snakes])
        x = np.concatenate([inputs, np.ones((n, 1))], axis=1)
        hidden = np.tanh(np.einsum("nhi,ni->nh", W1, x))
        out = np.tanh(np.einsum("noh,nh->no", W2, np.concatenate([hidden, np.ones((n, 1))], axis=1)))
        for i, s in enumerate(snakes):
            if s.is_player:                     # l'humain remplace la décision du réseau
                out[i] = (self.player_turn, 1.0 if self.player_boost else -1.0)

        for i, s in enumerate(snakes):
            s.inputs, s.hidden, s.outputs = inputs[i], hidden[i], out[i]
            if not s.alive:
                continue
            s.heading = (s.heading + out[i, 0] * s.agility / (1 + s.length / 400) + np.pi) % (2 * np.pi) - np.pi
            s.boosting = out[i, 1] > 0 and s.length > config.MIN_BOOST_LEN
            if s.boosting:
                s.length -= config.BOOST_COST
                s.boost_ticks += 1
                s._boost_acc += 1
                if s._boost_acc >= config.BOOST_DROP_EVERY:
                    s._boost_acc = 0
                    self._add_food(s.body[:1].copy(), np.array([config.BOOST_COST * config.BOOST_DROP_EVERY * 0.8]))
            s.advance(s.speed * (config.BOOST_MULT if s.boosting else 1.0))
            s.age += 1
            s.length -= s.metab                 # métabolisme : prix des gènes physiques
            if s.length < config.MIN_LEN:
                self._kill(s, "famine", -1)

        # 4. Repousse des granules.
        missing = config.FOOD_TARGET - len(self.food)
        if missing > 0:
            k = min(missing, config.FOOD_SPAWN_PER_TICK)
            self._add_food(self._random_disc(k), np.full(k, config.FOOD_VALUE))
        while self._respawn_at and self._respawn_at[0] <= self.tick:
            self._respawn_at.pop(0)
            self._spawn_bot()
        self.tick += 1

    def _sense(self, heads, heading, pts, dB, valid, dF, snakes) -> np.ndarray:
        n, S = len(heads), config.SECTORS
        V = np.array([s.vision for s in snakes])        # portée propre à chaque serpent
        food_in = np.zeros((n, S))
        danger = np.zeros((n, S))

        def sectors(targets, d, mask, out):
            rows, cols = np.nonzero(mask)
            if not len(rows):
                return
            ang = np.arctan2(targets[cols, 1] - heads[rows, 1], targets[cols, 0] - heads[rows, 0]) - heading[rows]
            ang = (ang + np.pi) % (2 * np.pi) - np.pi
            sec = np.floor((ang + SECTOR_W / 2) / SECTOR_W).astype(int) % S
            np.maximum.at(out, (rows, sec), 1 - d[rows, cols] / V[rows])

        sectors(pts, dB, valid & (dB < V[:, None]), danger)
        if dF.shape[1]:
            sectors(self.food, dF, dF < V[:, None], food_in)

        # Bord de l'arène, un rayon par secteur.
        a = heading[:, None] + np.arange(S)[None, :] * SECTOR_W
        ux, uy = np.cos(a), np.sin(a)
        pu = heads[:, 0:1] * ux + heads[:, 1:2] * uy
        pp = (heads ** 2).sum(axis=1)[:, None]
        t = -pu + np.sqrt(np.maximum(pu ** 2 - pp + self.R ** 2, 0))
        danger = np.maximum(danger, np.clip(1 - t / V[:, None], 0, 1))

        length = np.array([min(1.0, math.log(s.length) / math.log(500)) for s in snakes])
        centre = np.hypot(heads[:, 0], heads[:, 1]) / self.R
        return np.column_stack([food_in, danger, length, centre])

    def _kill(self, s: Snake, cause: str, killer: int):
        s.alive = False
        s.death_cause, s.death_tick, s.killer = cause, self.tick, killer
        self.deaths.append((self.tick, s.id, cause, killer))
        if self.respawn and not s.is_player:
            self._respawn_at.append(self.tick + config.RESPAWN_DELAY)
        drop = s.body[::2]
        if len(drop):
            val = config.DEATH_FOOD_SHARE * s.length / len(drop)
            jitter = self.rng.normal(0, 3, drop.shape)
            self._add_food(drop + jitter, np.full(len(drop), val))

    def leaderboard(self, k: int = 10) -> list[Snake]:
        return sorted(self.alive, key=lambda s: -s.length)[:k]


def _pick_pairs(contact: np.ndarray, d: np.ndarray):
    has = contact.any(axis=1)
    if not has.any():
        return np.array([], dtype=int), np.array([], dtype=int)
    rows = np.flatnonzero(has)
    cols = np.where(contact, d, np.inf)[rows].argmin(axis=1)
    _, first = np.unique(cols, return_index=True)
    return rows[first], cols[first]
