"""Paramètres de l'arène de serpents. Modifie librement ces valeurs."""

# --- Fenêtre ---------------------------------------------------------------
WINDOW_W, WINDOW_H = 1400, 820
PANEL_W = 320
FPS = 60
OVERLAY_SECONDS = 5.0               # stats de fin de génération (0 = attendre Espace)
SPEEDS = [1, 2, 4, 8, 16, 32, 64]   # ticks simulés par image
SEED = None

# --- Arène -----------------------------------------------------------------
ARENA_R = 1300                      # rayon de l'arène circulaire
FOOD_TARGET = 700                   # nombre de granules visé (repousse jusqu'à ce seuil)
FOOD_SPAWN_PER_TICK = 4
FOOD_VALUE = 1.0                    # segments gagnés par granule normal
DEATH_FOOD_SHARE = 0.6              # part de la longueur d'un serpent mort rendue en granules
EAT_RADIUS = 6

# --- Serpents ----------------------------------------------------------------
POP = 40                            # serpents par génération (tous dans l'arène en même temps)
START_LEN = 10                      # segments
SPACING = 6                         # px entre deux segments
BOOST_MULT = 2.0                    # le boost multiplie la vitesse
BOOST_COST = 0.06                   # segments perdus par tick de boost
MIN_BOOST_LEN = 12
BOOST_DROP_EVERY = 12               # le boost lâche un granule tous les N ticks
BASE_RADIUS = 5.0
RADIUS_GROWTH = 0.025               # + par segment, plafonné
MAX_RADIUS = 14.0

# --- Gènes physiques : (min, max) -----------------------------------------------
TRAITS = {
    "vision":  (120.0, 400.0),      # portée des capteurs (px)
    "vitesse": (1.6, 3.6),          # px/tick hors boost
    "agilité": (0.07, 0.22),        # vitesse de virage max (rad/tick, les gros serpents tournent moins vite)
}
# Métabolisme : longueur perdue par tick. Plus les gènes sont élevés, plus ça coûte.
METAB_BASE = 0.001
VISION_COST = 0.0015                # * (vision / 260)²
SPEED_COST = 0.0015                 # * (vitesse / 2.6)²
AGILITY_COST = 0.0008               # * (agilité / 0.13)²
MIN_LEN = 5                         # en dessous : mort de famine
NECK = 2                            # segments du cou ignorés pour le suicide (en plus de ~3 rayons)

# --- Capteurs / cerveau --------------------------------------------------------
SECTORS = 8                         # secteurs angulaires autour de la tête (0 = devant)
HIDDEN = 12

# --- Générations -----------------------------------------------------------------
GENERATIONS = 60
GEN_TICKS = 3000
END_WHEN_ALIVE = 1                  # la génération s'arrête quand il en reste ce nombre (ou moins)

# --- Bots sauvegardés pour le mode joueur ------------------------------------------
CHECKPOINT_EVERY = 10               # sauvegarde des bots toutes les N générations (+ la 1re et la dernière)

# --- Mode joueur (main.py --play) ---------------------------------------------------
PLAY_BOTS = 30                      # bots dans l'arène
RESPAWN_DELAY = 90                  # ticks avant qu'un bot mort soit remplacé
PLAYER_TRAITS = {"vision": 260.0, "vitesse": 2.6, "agilité": 0.13}
PLAYER_HUE = 0.12                   # couleur du joueur (doré)

# --- Algorithme génétique ----------------------------------------------------------
ELITE = 3
TOURNAMENT_K = 3
CROSSOVER_RATE = 0.8
MUTATION_RATE = 0.08
MUTATION_SIGMA = 0.35
MUTATION_SIGMA_HUE = 0.03
MUTATION_RATE_TRAIT = 0.25          # probabilité de muter chaque gène physique
MUTATION_SIGMA_TRAIT = 0.06

# --- Fitness -----------------------------------------------------------------------
FIT_LENGTH = 1.0                    # par segment de longueur max atteinte (au-delà du départ)
FIT_KILL = 15                       # par serpent qui meurt contre toi
FIT_AGE = 0.01                      # par tick vécu
FIT_SURVIVE_BONUS = 20              # vivant à la fin
