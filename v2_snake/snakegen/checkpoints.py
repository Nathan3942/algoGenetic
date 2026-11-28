"""Bots entraînés sauvegardés à certaines générations, pour jouer contre eux (mode joueur)."""
from __future__ import annotations

import pickle
import time
from pathlib import Path

BOTS_DIR = Path(__file__).resolve().parent.parent / "bots"


def save_checkpoint(seed: int, gen: int, genomes: list, stats: dict) -> Path:
    folder = BOTS_DIR / f"run_{seed}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"gen{gen:03d}.pkl"
    data = {"seed": seed, "gen": gen, "genomes": [g.copy() for g in genomes], "time": time.time(),
            "fit_mean": stats["fit_mean"], "len_mean": stats["len_mean"], "len_max": stats["len_max"],
            "traits": stats.get("traits", {})}
    path.write_bytes(pickle.dumps(data))
    return path


def list_checkpoints() -> list[dict]:
    """Tous les checkpoints (sans les génomes), entraînement le plus récent d'abord."""
    out = []
    for path in BOTS_DIR.glob("run_*/gen*.pkl"):
        try:
            d = pickle.loads(path.read_bytes())
        except Exception:
            continue
        d.pop("genomes", None)
        d["path"] = path
        d["run_time"] = path.parent.stat().st_mtime
        out.append(d)
    out.sort(key=lambda d: (-d["run_time"], d["seed"], d["gen"]))
    return out


def load_genomes(path: Path) -> list:
    return pickle.loads(Path(path).read_bytes())["genomes"]
