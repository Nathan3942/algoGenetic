# Algorithmes génétiques

Deux simulations en Python et Pygame. Dans chacune, des créatures pilotées par un petit réseau de neurones évoluent par algorithme génétique. On suit l'évolution en temps réel, on lit des stats à la fin de chaque génération, et un résumé final récapitule l'évolution.

| Version | Description |
|---|---|
| [v1_survie/](v1_survie/) | Proies et prédateurs dans un monde avec terrains, rochers, saisons et climat. Le génome contient des traits physiques et un réseau de neurones. |
| [v2_snake/](v2_snake/) | Arène de serpents façon « .io » : 40 bots grandissent, se percutent et évoluent. Un **mode joueur** permet d'affronter les bots d'une génération au choix. |

## Installation

```bash
python3 -m venv .venv          # sous Debian/Ubuntu : sudo apt install python3-venv
.venv/bin/pip install -r requirements.txt
```

## Lancer

```bash
cd v2_snake
../.venv/bin/python main.py                 # entraînement avec visuel
../.venv/bin/python main.py --headless      # entraînement sans fenêtre (rapide)
../.venv/bin/python main.py --play          # jouer contre des bots entraînés
```

Les bots d'un entraînement de 60 générations sont fournis dans `v2_snake/bots/run_42/`. Tu peux donc lancer `--play` tout de suite. Le README de chaque version détaille les contrôles et le fonctionnement.
