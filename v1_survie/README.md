# Survie génétique

Des proies et des prédateurs évoluent par algorithme génétique dans un monde 2D. Ce monde contient de la nourriture, des rochers, plusieurs terrains (plaine, forêt, marais), des saisons et un gradient de température.

## Installation

```bash
sudo apt install python3.14-venv      # une seule fois (ensurepip manquant)
python3 -m venv ../.venv   # à la racine du projet
../.venv/bin/pip install -r ../requirements.txt
```

## Lancer

```bash
../.venv/bin/python main.py                       # 50 générations (voir config.py)
../.venv/bin/python main.py --generations 100 --seed 42
../.venv/bin/python main.py --load saves/latest.pkl
../.venv/bin/python main.py --headless --generations 10   # sans fenêtre, pour tester ou régler
```

## Contrôles

| Touche | Action |
|---|---|
| Espace | pause |
| + / - | vitesse (x1 à x128) |
| Tab | turbo (sans rendu, aussi vite que possible) |
| Clic | inspecter une créature (gènes, énergie, réseau en direct) |
| C / V | afficher la température / les champs de vision |
| S / L | sauvegarder / charger (`saves/latest.pkl`) |
| E | terminer et afficher le résumé |
| Fin de génération | Espace pour continuer, P pour garder les stats affichées |
| Résumé | flèches ou 1-4 pour les pages, R pour rejouer les champions |

## Fonctionnement

- **Génome** : 6 traits (taille, vitesse, vision, champ de vue, température préférée, teinte) et les poids d'un réseau de 10 entrées, 8 neurones cachés et 2 sorties (tourner, avancer).
- **Entrées du réseau** : angle et proximité de la cible (nourriture ou proie), angle et proximité de la menace (prédateur ou concurrent), 3 rayons d'obstacles, énergie, écart de température, terrain.
- **Coûts** : chaque trait coûte de l'énergie. Une grande taille ou une grande vitesse dépense plus, mais une proie assez grosse ne peut pas être mangée par un petit prédateur.
- **Générations discrètes** : la fitness compte les ticks survécus, les repas (×25 pour les proies, ×300 pour les prédateurs) et un bonus de survie. La génération suivante se forme par élitisme (2), sélection par tournoi (k=3), croisement (traits mélangés, neurones entiers) et mutation gaussienne.

Tous les réglages se trouvent dans `config.py`.

```
main.py            boucle, états (sim / stats / résumé / rejeu), mode headless
algogen/           logique, sans Pygame
  genome.py        traits + réseau, croisement, mutation
  world.py         terrain, rochers, nourriture, saisons, température
  species.py       population vectorisée (NumPy), capteurs, mouvement, énergie
  simulation.py    un tick : perception, décision, mouvement, repas, morts
  evolution.py     tournoi + élitisme
  stats.py         stats par génération, champions, faits marquants
  persistence.py   sauvegarde pickle
ui/                rendu Pygame (monde, panneau, inspecteur, overlay, résumé)
```
