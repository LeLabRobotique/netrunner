# ╔══════════════════════════════════════════════════════════╗
# ║       NETRUNNER // MISSION CTRL v1.0                     ║
# ║       Cyberpunk Mission Tracker                          ║
# ║       Pour Raspberry Pi Zero 2 W + Spotpear 7" Kit      ║
# ╚══════════════════════════════════════════════════════════╝

## 🎮 Concept

Tu es un **Netrunner** — un hacker d'élite dans un monde cyberpunk. Tes tâches quotidiennes sont des **missions** assignées par ton réseau. Complète-les pour gagner des **crédits XP**, monte en **rang**, et maintiens ta **série** pour des bonus multiplicateurs.

## 🏗️ Architecture

```
netrunner/
├── main.py           # Application principale (boucle PyGame)
├── config.py         # Constantes, couleurs, paramètres
├── database.py       # Couche SQLite (missions, complétion, joueur)
├── game_engine.py    # Logique de gamification (XP, rangs, séries)
├── ui_renderer.py    # Composants UI cyberpunk (panels, boutons, etc.)
├── install.sh        # Script d'installation pour Pi Zero 2 W
├── launch.sh         # Script de lancement
└── netrunner.db      # Base de données SQLite (créée au 1er lancement)
```

## 📦 Installation

### Prérequis
- Raspberry Pi Zero 2 W avec Raspberry Pi OS (Bookworm recommandé)
- Spotpear 7" LCD Tablet Kit (1024x600, tactile)
- Python 3.9+

### Étapes

```bash
# 1. Copier les fichiers sur le Pi
scp -r netrunner/ pi@<IP_DU_PI>:~/

# 2. Se connecter au Pi
ssh pi@<IP_DU_PI>

# 3. Lancer l'installation
cd ~/netrunner
chmod +x install.sh launch.sh
./install.sh

# 4. Lancer l'application
./launch.sh
```

## 🎯 Fonctionnalités

### Types de Missions

| Type | Description | XP de base |
|------|-------------|------------|
| **Quotidienne** | À compléter chaque jour | 15 XP |
| **Hebdomadaire** | Un jour spécifique de la semaine | 30 XP |
| **Mensuelle** | Un jour spécifique du mois | 60 XP |
| **Unique** | Une seule fois, puis archivée | 25 XP |
| **Long terme** | Objectif majeur à accomplir | 100 XP |

### Système de Rangs

| XP Requis | Rang |
|-----------|------|
| 0 | SCRIPT_KIDDIE |
| 100 | DATA_MINER |
| 300 | CODE_JOCKEY |
| 600 | WIRE_HEAD |
| 1,000 | NET_CRAWLER |
| 1,500 | ICE_BREAKER |
| 2,200 | DECK_JOCKEY |
| 3,000 | CONSOLE_COWBOY |
| 4,000 | PHANTOM_NODE |
| 5,500 | GHOST_RUNNER |
| 7,500 | ZERO_DAY |
| 10,000 | NEURAL_APEX |

### Séries & Multiplicateurs

Complète au moins une mission par jour pour maintenir ta série.

| Jours consécutifs | Multiplicateur XP |
|-------------------|-------------------|
| 3 jours | x1.2 |
| 7 jours | x1.5 |
| 14 jours | x1.8 |
| 30 jours | x2.0 |
| 60 jours | x2.5 |
| 100 jours | x3.0 |

### Écrans

- **DASHBOARD** — Missions du jour, statut de complétion, citation motivationnelle
- **MISSIONS** — Toutes les missions avec filtres par type, option de suppression
- **+ MISSION** — Créer une nouvelle mission (nom, type, récurrence, XP)
- **STATS** — Rang, série, statistiques de complétion, graphique d'activité

## ⌨️ Contrôles

- **Écran tactile** : Navigation complète par toucher
- **Échap** : Quitter l'application
- **F11** : Basculer plein écran

## 🔧 Configuration Avancée

### Modifier les rangs/XP
Éditer `config.py` pour ajuster les seuils de rang, récompenses XP, et multiplicateurs de série.

### Démarrage automatique
L'installeur propose de créer un service systemd. Pour gérer manuellement :

```bash
# Activer
sudo systemctl enable netrunner.service

# Désactiver
sudo systemctl disable netrunner.service

# Voir les logs
journalctl -u netrunner.service -f
```

### Sauvegarde
Toutes les données sont dans `netrunner.db`. Pour sauvegarder :

```bash
cp ~/netrunner/netrunner.db ~/netrunner_backup_$(date +%Y%m%d).db
```

## 🔮 Idées d'Évolution

- **Système d'achievements** (badges pour jalons spécifiques)
- **Sons/Musique** cyberpunk ambient
- **Missions chaînées** (une mission débloque la suivante)
- **Mode "Raid"** (liste de missions à compléter dans un temps limité)
- **Export des stats** en CSV
- **Synchronisation Wi-Fi** avec un serveur
- **Thèmes visuels** débloqués par les rangs

---

*"Every mission completed is a step closer to becoming a ghost in the machine."*
