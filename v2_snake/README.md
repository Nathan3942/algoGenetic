# Arène de serpents génétiques (v2)

40 serpents pilotés par des bots partagent une arène circulaire, à la manière des jeux « snake .io ». Chaque serpent mange des granules pour grandir. Il meurt si sa tête touche le corps d'un autre serpent, son propre corps (suicide) ou le bord, ou s'il tombe sous 5 segments (famine). Son corps se transforme alors en granules. Le boost accélère le serpent mais lui coûte de la longueur. Les cerveaux des bots évoluent par algorithme génétique.

## Lancer (depuis `v2_snake/`)

```bash
../.venv/bin/python main.py                          # 60 générations (voir config.py)
../.venv/bin/python main.py --generations 100 --seed 42
../.venv/bin/python main.py --load saves/latest.pkl
../.venv/bin/python main.py --headless --generations 30   # sans fenêtre, une ligne de stats par génération
../.venv/bin/python main.py --play                        # mode joueur : affronter des bots entraînés
```

## Mode joueur

Pendant l'entraînement, avec ou sans fenêtre, les bots sont sauvegardés dans `bots/run_<seed>/genNNN.pkl`. La sauvegarde a lieu à la génération 1, toutes les `CHECKPOINT_EVERY` générations (10 par défaut) et à la dernière.

`main.py --play` ouvre un menu qui liste ces générations. Tu en choisis une, et tu affrontes 30 de ces bots (`PLAY_BOTS`). Chaque bot mort réapparaît au bout de 1,5 s.

- **Diriger** : la souris (le serpent tourne vers le curseur), ou les flèches gauche/droite (ou Q/D).
- **Boost** : clic gauche, Espace ou flèche du haut.
- **Molette** : zoom. **P** : pause. **Échap** : retour au menu.

Ton serpent suit les mêmes règles que les bots : métabolisme, famine, suicide. Ses gènes sont fixes, définis par `PLAYER_TRAITS` dans `config.py`.

À ta mort, un écran affiche la cause, ta longueur max, tes kills, ton meilleur rang et ton temps de survie. Entrée relance une partie, M revient au menu.

## Contrôles

| Touche | Action |
|---|---|
| Espace | pause |
| + / - | vitesse (x1 à x64) |
| Tab | turbo (sans rendu) |
| Clic / N | choisir un serpent / passer au suivant du classement |
| F | caméra : suivre le serpent choisi (ou le premier du classement) / voir toute l'arène |
| Molette | zoom en mode suivi |
| V | afficher les 8 secteurs de capteurs autour de la tête |
| S / L | sauvegarder / charger (`saves/latest.pkl`) |
| E | terminer et afficher le résumé |
| Fin de génération | Espace pour continuer, P pour garder les stats affichées |
| Résumé | flèches ou 1-4 pour les pages, R pour rejouer le champion contre la dernière génération |

## Génome

**Gènes physiques**, chacun avec un coût de métabolisme : le serpent perd un peu de longueur à chaque tick, d'autant plus que ses gènes sont élevés.

| Gène | Plage | Effet |
|---|---|---|
| vision | 120 à 400 px | portée des capteurs |
| vitesse | 1,6 à 3,6 px/tick | déplacement (le boost la double) |
| agilité | 0,07 à 0,22 rad/tick | virage max ; trop agile, le serpent risque de se mordre |

Le cou, c'est-à-dire les quelques segments derrière la tête, ne compte pas pour le suicide. Le reste du corps compte comme un danger : les capteurs le voient.

**Cerveau** : la couleur et les poids d'un réseau de neurones :
- **18 entrées** : 8 secteurs autour de la tête (0° = devant) qui indiquent la proximité de la nourriture la plus proche, 8 secteurs qui indiquent la proximité du danger le plus proche (un corps, le sien compris, ou le bord), la longueur du serpent et sa distance au centre ;
- **12 neurones cachés** ;
- **2 sorties** : tourner et boost.

**Fitness** = longueur max gagnée + 15 par kill + 0,01 par tick vécu + 20 si le serpent est vivant à la fin.

**Évolution** : les 3 meilleurs sont gardés tels quels (élitisme). Les autres naissent par sélection par tournoi (k=3), croisement neurone par neurone et mutation gaussienne.

## Fichiers

```
main.py          évolution + mode headless
app.py           application Pygame (partie / stats / résumé / rejeu)
config.py        tous les réglages
snakegen/        logique sans Pygame : genome, arena (physique, capteurs), evolution, stats, persistence
ui/              renderer (caméra, panneau, inspecteur), overlay, summary, widgets
```
