"""Paramètres de la simulation. Modifie librement ces valeurs."""

# --- Fenêtre / affichage ---------------------------------------------------
WINDOW_W, WINDOW_H = 1400, 820      # taille initiale (fenêtre redimensionnable)
PANEL_W = 320                       # panneau latéral droit
FPS = 60
OVERLAY_SECONDS = 5.0               # durée d'affichage des stats de fin de génération (0 = attendre Espace)
SPEEDS = [1, 2, 4, 8, 16, 32, 64, 128]   # ticks simulés par image

# --- Monde -----------------------------------------------------------------
WORLD_W, WORLD_H = 1200, 800
SEED = None                         # None = aléatoire, sinon un entier pour rejouer la même carte
TERRAIN_CELL = 40                   # taille d'une case de terrain (px)
TERRAIN_SHARE = {"marais": 0.18, "foret": 0.27}   # le reste = plaine
TERRAIN = {
    # nom: (multiplicateur de vitesse, fertilité pour la pousse de nourriture)
    "plaine": (1.00, 1.0),
    "foret":  (0.75, 2.4),
    "marais": (0.45, 0.5),
}
ROCK_COUNT = 9
ROCK_RADIUS = (25, 65)

# --- Nourriture ------------------------------------------------------------
FOOD_INITIAL = 140
FOOD_MAX = 220
FOOD_SPAWN_PER_TICK = 0.45          # moyenne, multipliée par la saison
FOOD_ENERGY = 32
FOOD_RADIUS = 3

# --- Climat / saisons --------------------------------------------------------
YEAR_TICKS = 2400                   # durée d'une année (4 saisons)
SEASONS = [
    # nom, multiplicateur de pousse, décalage de température
    ("Printemps", 1.2, 0.00),
    ("Été",       1.5, 0.20),
    ("Automne",   0.8, 0.00),
    ("Hiver",     0.3, -0.25),
]
# Température locale = y / hauteur (froid en haut, chaud en bas) + décalage de saison.
TEMP_COST = 0.06                    # énergie perdue par tick et par unité d'écart à la température préférée

# --- Générations -------------------------------------------------------------
GENERATIONS = 50
GEN_TICKS = 2400                    # durée max d'une génération
PREY_COUNT = 60
PRED_COUNT = 15

# --- Algorithme génétique ----------------------------------------------------
ELITE = 2                           # meilleurs copiés tels quels
TOURNAMENT_K = 3
CROSSOVER_RATE = 0.8
MUTATION_RATE = 0.08                # probabilité de muter chaque gène / poids
MUTATION_SIGMA_TRAIT = 0.08
MUTATION_SIGMA_WEIGHT = 0.35
HIDDEN = 8                          # neurones cachés

# --- Traits génétiques : (min, max) ------------------------------------------
TRAITS = {
    "taille":   (4.0, 12.0),        # rayon : + d'énergie max, + coût, plus dur à manger
    "vitesse":  (0.8, 3.5),         # vitesse max (px/tick)
    "vision":   (50.0, 220.0),      # portée de vue
    "champ":    (60.0, 300.0),      # angle de vue (degrés)
    "temp_pref": (0.0, 1.0),        # température préférée
    "teinte":   (0.0, 1.0),         # couleur héritée (cosmétique, montre les lignées)
}

# --- Énergie -------------------------------------------------------------------
ENERGY_PER_SIZE = 14                # énergie max = 50 + taille * ENERGY_PER_SIZE
START_ENERGY = 0.6                  # fraction de l'énergie max au départ
BASE_COST = 0.03
SIZE_COST = 0.002                   # * taille
MOVE_COST = 0.012                   # * (taille/8) * vitesse²
VISION_COST = 0.00022               # * portée de vue
TURN_RATE = 0.15                    # rad/tick max

# --- Prédation -----------------------------------------------------------------
PRED_SIZE_RATIO = 0.85              # un prédateur mange une proie si taille_pred >= ratio * taille_proie
PREY_ENERGY_GAIN = 90               # + 50 % de l'énergie restante de la proie
DIGEST_TICKS = 50                   # temps de digestion entre deux repas
PRED_COST_MULT = 0.8                # les prédateurs dépensent un peu moins

# --- Fitness -------------------------------------------------------------------
FIT_FOOD = 25                       # par nourriture mangée (proies)
FIT_KILL = 300                      # par proie mangée (prédateurs)
FIT_SURVIVE_BONUS = 500             # vivant à la fin de la génération
