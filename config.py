"""
NETRUNNER // MISSION CTRL v2.0
Configuration & Constants
"""

# ── Screen ──────────────────────────────────────────────
SCREEN_WIDTH = 1024
SCREEN_HEIGHT = 600
FPS = 30
APP_TITLE = "NETRUNNER // MISSION CTRL"

# ── Cyberpunk Color Palette ─────────────────────────────
BLACK = (5, 5, 12)
DARK_BG = (10, 10, 22)
PANEL_BG = (15, 18, 35)
PANEL_BORDER = (30, 35, 65)
DARK_SURFACE = (20, 22, 42)

CYAN = (0, 255, 244)
CYAN_DIM = (0, 120, 115)
CYAN_GLOW = (0, 200, 190)
MAGENTA = (255, 0, 110)
MAGENTA_DIM = (120, 0, 55)
YELLOW = (255, 230, 0)
YELLOW_DIM = (140, 125, 0)
GREEN = (0, 255, 100)
GREEN_DIM = (0, 130, 50)
RED = (255, 40, 40)
RED_DIM = (140, 20, 20)
ORANGE = (255, 150, 0)
ORANGE_DIM = (160, 90, 0)
PURPLE = (180, 80, 255)
PURPLE_DIM = (90, 40, 130)
WHITE = (220, 225, 235)
GRAY = (100, 105, 120)
DARK_GRAY = (50, 53, 65)

# ── Gamification ────────────────────────────────────────
RANKS = [
    (0, "SCRIPT_KIDDIE"),
    (100, "DATA_MINER"),
    (300, "CODE_JOCKEY"),
    (600, "WIRE_HEAD"),
    (1000, "NET_CRAWLER"),
    (1500, "ICE_BREAKER"),
    (2200, "DECK_JOCKEY"),
    (3000, "CONSOLE_COWBOY"),
    (4000, "PHANTOM_NODE"),
    (5500, "GHOST_RUNNER"),
    (7500, "ZERO_DAY"),
    (10000, "NEURAL_APEX"),
]

XP_REWARDS = {
    "daily": 15,
    "weekly": 30,
    "monthly": 60,
    "one_time": 25,
    "long_term": 100,
}

STREAK_MULTIPLIERS = {
    3: 1.2, 7: 1.5, 14: 1.8, 30: 2.0, 60: 2.5, 100: 3.0,
}

# ── Credits ─────────────────────────────────────────────
CREDITS_PER_MISSION = {
    "daily": 5, "weekly": 10, "monthly": 20, "one_time": 8, "long_term": 30,
}
CREDIT_COSTS = {
    "streak_shield": 50,
    "xp_boost_2x": 75,
    "theme_neon_red": 150,
    "theme_matrix": 200,
    "theme_synthwave": 250,
    "theme_ice": 300,
    "theme_gold": 350,
    "theme_blood": 400,
    "theme_vapor": 450,
    "theme_hacker": 500,
}

# ── Themes (accent1=primary, accent2=secondary, accent3=highlight) ──
THEMES = {
    "default":   {"label": "CYBER (defaut)", "accent1": (0,255,244),  "accent2": (255,0,110),  "accent3": (255,230,0),   "cost": 0},
    "neon_red":  {"label": "NEON RED",       "accent1": (255,40,40),  "accent2": (255,150,0),  "accent3": (255,230,0),   "cost": 150},
    "matrix":    {"label": "MATRIX",         "accent1": (0,255,100),  "accent2": (0,180,70),   "accent3": (100,255,150), "cost": 200},
    "synthwave": {"label": "SYNTHWAVE",      "accent1": (255,0,200),  "accent2": (100,0,255),  "accent3": (255,100,200), "cost": 250},
    "ice":       {"label": "ICE BLUE",       "accent1": (100,180,255),"accent2": (50,100,200), "accent3": (200,230,255), "cost": 300},
    "gold":      {"label": "GOLD RUSH",      "accent1": (255,200,0),  "accent2": (200,150,0),  "accent3": (255,230,100), "cost": 350},
    "blood":     {"label": "BLOOD MOON",     "accent1": (200,0,0),    "accent2": (150,0,50),   "accent3": (255,80,80),   "cost": 400},
    "vapor":     {"label": "VAPORWAVE",      "accent1": (255,100,200),"accent2": (100,200,255),"accent3": (200,150,255), "cost": 450},
    "hacker":    {"label": "HACKER GREEN",   "accent1": (0,200,0),    "accent2": (0,150,0),    "accent3": (100,255,0),   "cost": 500},
}

# ── Profile Colors ──────────────────────────────────────
PROFILE_COLORS = [
    (0, 255, 244),   # Cyan
    (255, 0, 110),   # Magenta
    (0, 255, 100),   # Green
    (255, 200, 0),   # Gold
    (100, 180, 255), # Ice Blue
    (255, 100, 200), # Pink
    (255, 150, 0),   # Orange
    (200, 100, 255), # Purple
]

# ── Categories ──────────────────────────────────────────
CATEGORIES = {
    "none":     {"label": "AUCUNE",  "color": GRAY,    "short": "---"},
    "health":   {"label": "SANTE",   "color": GREEN,   "short": "SAN"},
    "code":     {"label": "CODE",    "color": CYAN,    "short": "COD"},
    "learn":    {"label": "ETUDE",   "color": PURPLE,  "short": "ETU"},
    "work":     {"label": "TRAVAIL", "color": YELLOW,  "short": "TRA"},
    "home":     {"label": "MAISON",  "color": ORANGE,  "short": "MAI"},
    "social":   {"label": "SOCIAL",  "color": MAGENTA, "short": "SOC"},
    "finance":  {"label": "FINANCE", "color": GREEN,   "short": "FIN"},
    "creative": {"label": "CREATIF", "color": PURPLE,  "short": "CRE"},
}

# ── Schedule ────────────────────────────────────────────
SCHEDULE_TYPES = ["daily", "weekly", "monthly", "one_time", "long_term"]
SCHEDULE_LABELS = {
    "daily": "QUOTIDIENNE", "weekly": "HEBDO", "monthly": "MENSUELLE",
    "one_time": "UNIQUE", "long_term": "LONG TERME",
}
WEEKDAYS = ["LUN", "MAR", "MER", "JEU", "VEN", "SAM", "DIM"]

# ── Achievements (45 badges) ────────────────────────────
ACHIEVEMENTS = {
    # ── Missions completees ──
    "missions_1":       {"name": "FIRST_BLOOD",        "desc": "1ere mission completee",              "icon": "!", "xp": 10},
    "missions_10":      {"name": "DATA_PACKET",         "desc": "10 missions completees",              "icon": ">", "xp": 25},
    "missions_50":      {"name": "BATCH_PROCESS",       "desc": "50 missions completees",              "icon": "#", "xp": 75},
    "missions_100":     {"name": "MEGA_UPLOAD",         "desc": "100 missions completees",             "icon": "*", "xp": 150},
    "missions_250":     {"name": "DATA_STREAM",         "desc": "250 missions completees",             "icon": "*", "xp": 300},
    "missions_500":     {"name": "NEURAL_FLOOD",        "desc": "500 missions completees",             "icon": "@", "xp": 500},
    "missions_1000":    {"name": "TERA_CORE",           "desc": "1000 missions completees",            "icon": "@", "xp": 1000},
    "missions_2000":    {"name": "INFINITE_LOOP",       "desc": "2000 missions completees",            "icon": "@", "xp": 2000},
    # ── Series ──
    "streak_3":         {"name": "SIGNAL_LOCK",         "desc": "Serie de 3 jours",                    "icon": "^", "xp": 15},
    "streak_7":         {"name": "WIRE_TAP",            "desc": "Serie de 7 jours",                    "icon": "^", "xp": 35},
    "streak_14":        {"name": "DEEP_LINK",           "desc": "Serie de 14 jours",                   "icon": "^", "xp": 70},
    "streak_30":        {"name": "GHOST_PROTOCOL",      "desc": "Serie de 30 jours",                   "icon": "^", "xp": 150},
    "streak_60":        {"name": "HARD_WIRED",          "desc": "Serie de 60 jours",                   "icon": "^", "xp": 300},
    "streak_100":       {"name": "IMMORTAL_PROCESS",    "desc": "Serie de 100 jours",                  "icon": "^", "xp": 500},
    "streak_200":       {"name": "ETERNAL_DAEMON",      "desc": "Serie de 200 jours",                  "icon": "^", "xp": 1000},
    "streak_365":       {"name": "YEAR_ONE",            "desc": "Serie de 365 jours!",                 "icon": "^", "xp": 3000},
    # ── Journees parfaites ──
    "perfect_day":      {"name": "ZERO_PACKET_LOSS",    "desc": "Toutes les missions du jour faites",  "icon": "O", "xp": 20},
    "perfect_week":     {"name": "FULL_BANDWIDTH",      "desc": "Journee parfaite 7j d'affilee",       "icon": "O", "xp": 100},
    "perfect_month":    {"name": "FLAWLESS_UPTIME",     "desc": "Journee parfaite 30j d'affilee",      "icon": "O", "xp": 500},
    # ── Sessions focus ──
    "focus_1":          {"name": "BREACH_INIT",         "desc": "1ere session focus completee",         "icon": "!", "xp": 30},
    "focus_10":         {"name": "FOCUS_ADEPT",         "desc": "10 sessions focus",                   "icon": "!", "xp": 100},
    "focus_25":         {"name": "DEEP_STATE",          "desc": "25 sessions focus",                   "icon": "!", "xp": 200},
    "focus_50":         {"name": "ZONE_MASTER",         "desc": "50 sessions focus",                   "icon": "!", "xp": 400},
    "focus_100":        {"name": "FLOW_STATE",          "desc": "100 sessions focus",                  "icon": "!", "xp": 800},
    # ── Credits ──
    "credits_100":      {"name": "POCKET_CHANGE",       "desc": "Depenser 100 credits",                "icon": "$", "xp": 20},
    "credits_500":      {"name": "CREDIT_BURN",         "desc": "Depenser 500 credits",                "icon": "$", "xp": 50},
    "credits_2000":     {"name": "HIGH_ROLLER",         "desc": "Depenser 2000 credits",               "icon": "$", "xp": 200},
    "credits_5000":     {"name": "WHALE",               "desc": "Depenser 5000 credits",               "icon": "$", "xp": 500},
    # ── Categories (10 missions dans chaque) ──
    "cat_health":       {"name": "BODY_HACK",           "desc": "10 missions SANTE completees",        "icon": "+", "xp": 40},
    "cat_code":         {"name": "SCRIPT_MASTER",       "desc": "10 missions CODE completees",         "icon": ">", "xp": 40},
    "cat_learn":        {"name": "KNOWLEDGE_BASE",      "desc": "10 missions ETUDE completees",        "icon": "*", "xp": 40},
    "cat_work":         {"name": "CORPORATE_RAID",      "desc": "10 missions TRAVAIL completees",      "icon": "#", "xp": 40},
    "cat_home":         {"name": "SAFE_HOUSE",          "desc": "10 missions MAISON completees",       "icon": "~", "xp": 40},
    "cat_social":       {"name": "NETWORK_NODE",        "desc": "10 missions SOCIAL completees",       "icon": "@", "xp": 40},
    "cat_finance":      {"name": "CRYPTO_WALLET",       "desc": "10 missions FINANCE completees",      "icon": "$", "xp": 40},
    "cat_creative":     {"name": "PIXEL_ART",           "desc": "10 missions CREATIF completees",      "icon": "~", "xp": 40},
    "cat_all":          {"name": "POLYMATH",            "desc": "Au moins 5 missions dans chaque cat", "icon": "@", "xp": 200},
    # ── Longevite (jours actifs) ──
    "days_7":           {"name": "BOOT_SEQUENCE",       "desc": "7 jours d'utilisation",               "icon": ".", "xp": 20},
    "days_30":          {"name": "RESIDENT_PROCESS",    "desc": "30 jours d'utilisation",              "icon": ".", "xp": 75},
    "days_90":          {"name": "QUARTER_CYCLE",       "desc": "90 jours d'utilisation",              "icon": ".", "xp": 200},
    "days_180":         {"name": "HALF_LIFE",           "desc": "180 jours d'utilisation",             "icon": ".", "xp": 400},
    "days_365":         {"name": "FULL_ORBIT",          "desc": "365 jours d'utilisation",             "icon": ".", "xp": 1500},
    # ── Prestige ──
    "prestige_1":       {"name": "CHROME_PLATED",       "desc": "Premier prestige",                    "icon": "P", "xp": 0},
    "prestige_3":       {"name": "TRIPLE_CHROME",       "desc": "Prestige niveau 3",                   "icon": "P", "xp": 0},
    "prestige_5":       {"name": "MAXIMUM_CHROME",      "desc": "Prestige niveau 5 (max)",             "icon": "P", "xp": 0},
    # ── Defis quotidiens ──
    "challenges_10":    {"name": "CHALLENGE_ACCEPTED",  "desc": "10 defis quotidiens completes",       "icon": "?", "xp": 50},
    "challenges_50":    {"name": "DAILY_GRIND",         "desc": "50 defis quotidiens completes",       "icon": "?", "xp": 200},
    "challenges_100":   {"name": "UNSTOPPABLE",         "desc": "100 defis quotidiens completes",      "icon": "?", "xp": 500},
}

# ── Focus Sessions (ex-Raid) ────────────────────────────
RAID_DURATIONS = [
    (15, "QUICK_HACK",       15),
    (25, "DEEP_FOCUS",       30),
    (45, "LONG_DIVE",        50),
    (60, "MARATHON_RUN",     75),
]

# ── Idle / Sounds / Backup ──────────────────────────────
IDLE_TIMEOUT = 300  # seconds
SOUND_ENABLED = True
SOUND_VOLUME = 0.5
BACKUP_KEEP_COUNT = 7

# ── Navigation ──────────────────────────────────────────
SCREENS = ["dashboard", "missions", "add_mission", "raid", "stats"]
SCREEN_LABELS = {
    "dashboard": "ACCUEIL", "missions": "MISSIONS", "add_mission": "NOUVEAU",
    "raid": "FOCUS", "stats": "STATS",
}

# ── UI Layout ───────────────────────────────────────────
TOP_BAR_HEIGHT = 55
NAV_BAR_HEIGHT = 60
CONTENT_Y = TOP_BAR_HEIGHT + 5
CONTENT_HEIGHT = SCREEN_HEIGHT - TOP_BAR_HEIGHT - NAV_BAR_HEIGHT - 10
CONTENT_WIDTH = SCREEN_WIDTH - 20

# ── Daily Challenges ────────────────────────────────────
DAILY_CHALLENGES = [
    {"name": "EARLY_BIRD",       "desc": "Complete 1 mission avant 9h",        "xp": 20, "credits": 10},
    {"name": "TRIPLE_TAP",       "desc": "Complete 3 missions aujourd'hui",     "xp": 25, "credits": 15},
    {"name": "FULL_CLEAR",       "desc": "Complete TOUTES tes missions du jour","xp": 40, "credits": 25},
    {"name": "CATEGORY_MIX",     "desc": "Complete 2 missions de categories differentes", "xp": 20, "credits": 10},
    {"name": "SPEED_RUN",        "desc": "Complete 2 missions en 1 heure",      "xp": 30, "credits": 15},
    {"name": "FOCUS_MASTER",     "desc": "Termine une session focus de 25+ min","xp": 30, "credits": 20},
    {"name": "STREAK_KEEPER",    "desc": "Maintiens ta serie un jour de plus",  "xp": 15, "credits": 10},
    {"name": "DOUBLE_DOWN",      "desc": "Complete 2 missions du meme type",    "xp": 20, "credits": 10},
    {"name": "NIGHT_OWL",        "desc": "Complete 1 mission apres 21h",        "xp": 20, "credits": 10},
    {"name": "FIVE_STAR",        "desc": "Complete 5 missions aujourd'hui",     "xp": 50, "credits": 30},
    {"name": "FIRST_STRIKE",     "desc": "Complete ta premiere mission en 30 min","xp": 15, "credits": 10},
    {"name": "MARATHON",         "desc": "Complete une session focus de 45+ min","xp": 40, "credits": 25},
]

# ── Seasonal Events (monthly modifiers) ────────────────
SEASONAL_EVENTS = {
    1:  {"name": "REBOOT",         "desc": "Nouveau depart: +25% XP toute mission", "xp_mult": 1.25},
    2:  {"name": "LOVE_BUG",       "desc": "Bonus social: missions SOCIAL = double XP", "category_bonus": "social"},
    3:  {"name": "SPRING_CLEAN",   "desc": "Nettoyage: missions MAISON = double XP", "category_bonus": "home"},
    4:  {"name": "CODE_RUSH",      "desc": "Rush de code: missions CODE = double XP", "category_bonus": "code"},
    5:  {"name": "GROWTH_HACK",    "desc": "Croissance: missions ETUDE = double XP", "category_bonus": "learn"},
    6:  {"name": "HALF_YEAR",      "desc": "Mi-annee: +50% credits sur tout", "credit_mult": 1.5},
    7:  {"name": "HEAT_WAVE",      "desc": "Canicule: missions SANTE = double XP", "category_bonus": "health"},
    8:  {"name": "OVERDRIVE",      "desc": "Overdrive: +25% XP toute mission", "xp_mult": 1.25},
    9:  {"name": "HARVEST",        "desc": "Recolte: missions TRAVAIL = double XP", "category_bonus": "work"},
    10: {"name": "GHOST_MONTH",    "desc": "Mois fantome: XP serie x1.5 supplementaire", "streak_boost": 1.5},
    11: {"name": "CRUNCH_TIME",    "desc": "Crunch: missions FINANCE = double XP", "category_bonus": "finance"},
    12: {"name": "YEAR_END",       "desc": "Fin d'annee: +50% XP et credits sur tout", "xp_mult": 1.5, "credit_mult": 1.5},
}

# ── Prestige System ─────────────────────────────────────
PRESTIGE_THRESHOLD = 10000  # Must reach NEURAL_APEX
PRESTIGE_BONUSES = {
    1: {"label": "CHROME I",   "perm_xp_mult": 1.1},
    2: {"label": "CHROME II",  "perm_xp_mult": 1.2},
    3: {"label": "CHROME III", "perm_xp_mult": 1.35},
    4: {"label": "CHROME IV",  "perm_xp_mult": 1.5},
    5: {"label": "CHROME V",   "perm_xp_mult": 2.0},
}

# ── Virtual Keyboard ───────────────────────────────────
KB_ROWS = [
    list("1234567890"),
    list("AZERTYUIOP"),
    list("QSDFGHJKLM"),
    ["MAJ"] + list("WXCVBN") + ["DEL"],
    ["ESP", ".", "-", "'", "OK"],
]
