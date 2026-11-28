"""Stats par génération, champions et faits marquants du résumé final."""
from __future__ import annotations

import numpy as np

from config import TRAITS
from .genome import TRAIT_NAMES
from .simulation import Simulation
from .species import Species

KEYS = {"prey": "proies", "pred": "prédateurs"}
CAUSES = ["faim", "mangé", "climat"]
SHOWN_TRAITS = [t for t in TRAIT_NAMES if t != "teinte"]


def species_stats(sp: Species, extinct_tick) -> dict:
    fit = sp.fitness()
    n = sp.n
    vals = {k: float(v.mean()) if n else 0.0 for k, v in sp.traits.items()}
    deaths = {c: int((sp.death_cause == c).sum()) for c in CAUSES}
    return {
        "count": n,
        "survivors": sp.alive_count,
        "fit_max": float(fit.max()) if n else 0.0,
        "fit_mean": float(fit.mean()) if n else 0.0,
        "best": int(fit.argmax()) if n else -1,
        "eaten": int(sp.eaten.sum()),
        "mean_age": float(sp.age.mean()) if n else 0.0,
        "traits": vals,
        "deaths": deaths,
        "extinct_tick": extinct_tick,
    }


def collect(sim: Simulation) -> dict:
    return {
        "gen": sim.generation,
        "ticks": sim.tick,
        "prey": species_stats(sim.prey, sim.extinct_tick["prey"]),
        "pred": species_stats(sim.pred, sim.extinct_tick["pred"]),
    }


def update_champions(champions: dict, sim: Simulation, gen_stats: dict):
    for key in ("prey", "pred"):
        sp, st = sim.species(key), gen_stats[key]
        if st["best"] < 0:
            continue
        if key not in champions or st["fit_max"] > champions[key]["fitness"]:
            i = st["best"]
            g = sp.genomes[i]
            champions[key] = {
                "genome": g.copy(),
                "fitness": st["fit_max"],
                "gen": sim.generation,
                "eaten": int(sp.eaten[i]),
                "age": int(sp.age[i]),
                "survived": bool(sp.alive[i]),
                "traits": g.decoded(),
            }


# ---------------------------------------------------------------------- faits
def facts(history: list[dict], champions: dict) -> list[str]:
    if not history:
        return ["Aucune génération terminée."]
    out = []
    first, last = history[0], history[-1]
    out.append(f"{len(history)} génération(s) simulée(s), {sum(h['ticks'] for h in history):,} ticks au total."
               .replace(",", " "))

    for key, label in KEYS.items():
        series = [h[key] for h in history]
        if not series[0]["count"]:
            continue
        L = label.capitalize()

        if key in champions:
            c = champions[key]
            what = "nourritures" if key == "prey" else "proies"
            fin = "a survécu jusqu'au bout" if c["survived"] else f"a vécu {c['age']} ticks"
            out.append(f"Record des {label} : fitness {c['fitness']:.0f} à la génération {c['gen']} "
                       f"(le champion a mangé {c['eaten']} {what} et {fin}).")

        m0, m1 = series[0]["fit_mean"], series[-1]["fit_mean"]
        ratio = f", x{m1 / m0:.1f}" if m0 > 0 else ""
        out.append(f"{L} : fitness moyenne {m0:.0f} (gén. 1) -> {m1:.0f} (gén. {last['gen']}){ratio}.")

        if len(series) > 1:
            jumps = np.diff([s["fit_mean"] for s in series])
            j = int(jumps.argmax())
            if jumps[j] > 0:
                out.append(f"Plus gros bond des {label} : +{jumps[j]:.0f} de fitness moyenne "
                           f"entre les générations {history[j]['gen']} et {history[j + 1]['gen']}.")

        s0 = 100 * series[0]["survivors"] / series[0]["count"]
        s1 = 100 * series[-1]["survivors"] / series[-1]["count"]
        out.append(f"Taux de survie des {label} : {s0:.0f} % -> {s1:.0f} %.")

        ext = [h["gen"] for h in history if h[key]["extinct_tick"] is not None]
        if ext:
            ex = ", ".join(map(str, ext[:8])) + ("…" if len(ext) > 8 else "")
            out.append(f"Les {label} se sont éteints avant la fin dans {len(ext)} génération(s) (gén. {ex}).")
        else:
            out.append(f"Les {label} n'ont jamais disparu avant la fin d'une génération.")

        tot = {c: sum(s["deaths"][c] for s in series) for c in CAUSES}
        n_dead = sum(tot.values())
        if n_dead:
            ranked = sorted(tot.items(), key=lambda kv: -kv[1])
            parts = [f"{c} ({100 * v / n_dead:.0f} %)" for c, v in ranked if v]
            out.append(f"Causes de mort des {label} : " + ", puis ".join(parts) + ".")

        # Trait ayant le plus bougé (relativement à sa plage).
        best, best_d = None, 0.0
        for t in SHOWN_TRAITS:
            lo, hi = TRAITS[t]
            d = abs(series[-1]["traits"][t] - series[0]["traits"][t]) / (hi - lo)
            if d > best_d:
                best, best_d = t, d
        if best:
            a, b = series[0]["traits"][best], series[-1]["traits"][best]
            out.append(f"Trait qui a le plus évolué chez les {label} : {best} ({a:.2f} -> {b:.2f}).")

        tp = series[-1]["traits"]["temp_pref"]
        zone = "le froid (haut de la carte)" if tp < 0.35 else "la chaleur (bas de la carte)" if tp > 0.65 else "les températures moyennes"
        out.append(f"Les {label} préfèrent désormais {zone} (préférence {tp:.2f}).")

    if first["prey"]["count"] and first["pred"]["count"]:
        v = lambda h, k: h[k]["traits"]["vitesse"]
        dp, dd = v(last, "prey") - v(first, "prey"), v(last, "pred") - v(first, "pred")
        if dp > 0.1 and dd > 0.1:
            out.append(f"Course aux armements : les proies ont accéléré ({v(first, 'prey'):.2f} -> {v(last, 'prey'):.2f}) "
                       f"et les prédateurs aussi ({v(first, 'pred'):.2f} -> {v(last, 'pred'):.2f}).")
        tp, td = last["prey"]["traits"]["taille"], last["pred"]["traits"]["taille"]
        if tp * 0.85 > td:
            out.append(f"Les proies sont devenues trop grosses pour une partie des prédateurs "
                       f"(taille {tp:.1f} contre {td:.1f}) : c'est une stratégie de défense.")
    return out
