"""Stats par génération, champion et faits marquants."""
from __future__ import annotations

import numpy as np

import config
from .arena import Arena
from .genome import TRAIT_NAMES

CAUSES = ["mur", "collision", "suicide", "famine"]


def collect(arena: Arena) -> dict:
    sn = arena.snakes
    fit = np.array([s.fitness() for s in sn])
    lens = np.array([s.max_len for s in sn])
    ranked = sorted(sn, key=lambda s: -s.fitness())
    return {
        "gen": arena.generation,
        "ticks": arena.tick,
        "count": len(sn),
        "survivors": arena.alive_count,
        "fit_max": float(fit.max()),
        "fit_mean": float(fit.mean()),
        "len_max": float(lens.max()),
        "len_mean": float(lens.mean()),
        "kills": int(sum(s.kills for s in sn)),
        "kills_max": int(max(s.kills for s in sn)),
        "mean_age": float(np.mean([s.age for s in sn])),
        "boost": float(sum(s.boost_ticks for s in sn) / max(1, sum(s.age for s in sn))),
        "deaths": {c: sum(s.death_cause == c for s in sn) for c in CAUSES},
        "traits": {t: float(np.mean([s.genome.decoded()[t] for s in sn])) for t in TRAIT_NAMES},
        "traits_best": ranked[0].genome.decoded(),
        "best": ranked[0].id,
        "top": [{"id": s.id, "fit": s.fitness(), "len": s.max_len, "kills": s.kills, "alive": s.alive,
                 "hue": s.genome.hue} for s in ranked[:5]],
    }


def update_champion(champion: dict | None, arena: Arena, st: dict) -> dict | None:
    s = arena.snakes[st["best"]]
    if champion is None or st["fit_max"] > champion["fitness"]:
        return {"genome": s.genome.copy(), "fitness": st["fit_max"], "gen": arena.generation,
                "len": s.max_len, "kills": s.kills, "age": s.age, "survived": s.alive,
                "cause": s.death_cause, "boost": s.boost_ticks / max(1, s.age), "traits": s.genome.decoded()}
    return champion


def facts(history: list[dict], champion: dict | None) -> list[str]:
    if not history:
        return ["Aucune génération terminée."]
    f, l = history[0], history[-1]
    ticks = f"{sum(h['ticks'] for h in history):,}".replace(",", " ")
    out = [f"{len(history)} générations de {f['count']} serpents, {ticks} ticks au total."]
    if champion:
        fin = "a survécu jusqu'au bout" if champion["survived"] else f"est mort ({champion['cause']}) après {champion['age']} ticks"
        out.append(f"Champion : génération {champion['gen']}, fitness {champion['fitness']:.0f}, "
                   f"longueur max {champion['len']:.0f}, {champion['kills']} victime(s), {fin}.")
    rec = max(history, key=lambda h: h["len_max"])
    out.append(f"Plus long serpent : {rec['len_max']:.0f} segments (génération {rec['gen']}).")
    kil = max(history, key=lambda h: h["kills_max"])
    if kil["kills_max"]:
        out.append(f"Plus grand chasseur : {kil['kills_max']} victimes en une partie (génération {kil['gen']}).")
    out.append(f"Fitness moyenne : {f['fit_mean']:.1f} (gén. 1) -> {l['fit_mean']:.1f} (gén. {l['gen']}).")
    out.append(f"Longueur max moyenne : {f['len_mean']:.1f} -> {l['len_mean']:.1f} segments.")
    out.append(f"Durée de vie moyenne : {f['mean_age']:.0f} -> {l['mean_age']:.0f} ticks.")
    if len(history) > 1:
        jumps = np.diff([h["fit_mean"] for h in history])
        j = int(jumps.argmax())
        if jumps[j] > 0:
            out.append(f"Plus gros bond : +{jumps[j]:.1f} de fitness moyenne entre les générations "
                       f"{history[j]['gen']} et {history[j + 1]['gen']}.")

    def wall_share(h):
        d = sum(h["deaths"].values())
        return 100 * h["deaths"]["mur"] / d if d else 0.0
    w0, w1 = wall_share(f), wall_share(l)
    if w0 - w1 > 15:
        out.append(f"Les serpents ont appris à éviter le bord : {w0:.0f} % des morts au mur au début, {w1:.0f} % à la fin.")
    else:
        out.append(f"Morts contre le bord : {w0:.0f} % au début, {w1:.0f} % à la fin.")
    for c in ("suicide", "famine"):
        a, b = f["deaths"].get(c, 0), l["deaths"].get(c, 0)
        out.append(f"Morts par {c} : {a} (gén. 1) -> {b} (gén. {l['gen']}).")
    best_t, best_d = None, 0.0
    for t in TRAIT_NAMES:
        lo, hi = config.TRAITS[t]
        a, b = f["traits"][t], l["traits"][t]
        out.append(f"Gène {t} : {a:.2f} -> {b:.2f} en moyenne.")
        if abs(b - a) / (hi - lo) > best_d:
            best_t, best_d = t, abs(b - a) / (hi - lo)
    if best_t:
        out.append(f"Le gène qui a le plus évolué est « {best_t} » ({100 * best_d:.0f} % de sa plage).")
    out.append(f"Kills par partie : {f['kills']} -> {l['kills']}.")
    b0, b1 = 100 * f["boost"], 100 * l["boost"]
    trend = "utilisent davantage" if b1 > b0 + 5 else "utilisent moins" if b1 < b0 - 5 else "utilisent autant"
    out.append(f"Les serpents {trend} le boost : {b0:.0f} % du temps -> {b1:.0f} %.")
    full = [h["gen"] for h in history if h["ticks"] >= 0.999 * max(hh["ticks"] for hh in history)]
    s0, s1 = 100 * f["survivors"] / f["count"], 100 * l["survivors"] / l["count"]
    out.append(f"Survivants en fin de partie : {s0:.0f} % -> {s1:.0f} %.")
    if len(full) < len(history):
        out.append(f"{len(history) - len(full)} partie(s) se sont terminées avant la limite de temps, "
                   f"faute de survivants.")
    return out
