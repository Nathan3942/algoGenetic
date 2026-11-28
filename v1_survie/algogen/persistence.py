"""Sauvegarde / reprise d'une évolution (pickle)."""
from __future__ import annotations

import pickle
from pathlib import Path

SAVE_DIR = Path(__file__).resolve().parent.parent / "saves"
LATEST = SAVE_DIR / "latest.pkl"


def save(state: dict) -> Path:
    SAVE_DIR.mkdir(exist_ok=True)
    path = SAVE_DIR / f"gen{state['generation']:03d}.pkl"
    data = pickle.dumps(state)
    path.write_bytes(data)
    LATEST.write_bytes(data)
    return path


def load(path: str | Path | None = None) -> dict:
    path = Path(path) if path else LATEST
    with open(path, "rb") as f:
        return pickle.load(f)
