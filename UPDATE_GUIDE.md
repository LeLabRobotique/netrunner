# NETRUNNER v2.1 — Guide de mise a jour

## Methode rapide (via WinSCP)

### 1. Arreter l'application

```bash
sudo systemctl stop netrunner.service
```

### 2. Sauvegarder (optionnel)

```bash
cp ~/netrunner/netrunner.db ~/netrunner_backup.db
```

### 3. Copier les fichiers via WinSCP

Ecrase ces fichiers dans `~/netrunner/` :

| Fichier | Change |
|---------|--------|
| `config.py` | Defis quotidiens, events saisonniers, prestige, nav francise |
| `database.py` | Journal de bord, prestige, defis quotidiens |
| `game_engine.py` | Bonus saisonniers, defis, prestige XP permanent |
| `sounds.py` | Inchange |
| `ui_renderer.py` | Polices agrandies (date, onglets, formulaire) |
| `main.py` | Dashboard: defi+saison, Stats: journal+prestige, tailles corrigees |
| `install.sh` | Inchange |
| `launch.sh` | Inchange |

La base de donnees migre automatiquement (nouvelles colonnes ajoutees).

### 4. Relancer

```bash
DISPLAY=:0 python3 ~/netrunner/main.py
```

---

## Nouveautes v2.1

### Textes agrandis
- Date en haut a gauche: plus lisible
- Onglets missions (TOUT, QUOTIDIENNE, etc.): plus gros
- Formulaire NOUVEAU: toutes les sections agrandies
- Selecteur de categories: texte complet (SANTE, CODE, TRAVAIL...)
- Navigation: "+ NEW" renomme "NOUVEAU"

### Defis quotidiens
- Un defi bonus different chaque jour sur le dashboard
- Touche le defi pour le valider quand rempli
- Exemples: "Complete 3 missions", "Session focus 25+ min", "Mission avant 9h"
- Bonus XP + credits a chaque defi

### Evenements saisonniers (12 mois)
- Chaque mois a un modificateur unique affiche sur le dashboard
- Fevrier (LOVE_BUG): missions SOCIAL = double XP
- Juin (HALF_YEAR): +50% credits sur tout
- Decembre (YEAR_END): +50% XP et credits
- Les bonus s'appliquent automatiquement

### Systeme de Prestige
- Atteins NEURAL_APEX (10000 XP) pour debloquer
- "Prestige" remet ton XP a zero MAIS tu gardes:
  - Un bonus XP permanent (x1.1, x1.2, x1.35, x1.5, x2.0)
  - Tes achievements
  - Tes missions
- 5 niveaux de prestige: CHROME I a V
- Accessible dans STATS > OUTILS

### Journal de bord
- Nouvel onglet STATS > JOURNAL
- Log automatique de tous les evenements importants:
  - Changements de rang
  - Badges debloques
  - Defis completes
  - Sessions focus terminees
  - Etapes de serie (3j, 7j, 14j, 30j...)
  - Prestige
- Historique scrollable des 40 derniers evenements

### Categories lisibles
- Plus d'icones cryptiques
- Texte complet partout: SANTE, CODE, ETUDE, TRAVAIL, MAISON, SOCIAL, FINANCE, CREATIF
- Selecteur en 2 rangees dans le formulaire
- Barre de couleur + label dans les listes

---

## Systemes de longevite (pour tenir 1 an+)

| Systeme | Renouvellement | Effet |
|---------|---------------|-------|
| Defis quotidiens | Chaque jour | Un objectif bonus different |
| Events saisonniers | Chaque mois | Modificateurs de gameplay |
| Achievements | Progressif | 15 badges a debloquer |
| Prestige (5 niveaux) | Long terme | Recommencer avec bonus permanent |
| Streaks + multiplicateurs | Continue | Motivation a ne pas casser la serie |
| Credits + boutique | Continue | Objectif d'epargne |
| Journal | Continue | Voir son historique grandir |
| Sessions focus | A volonte | Varier l'utilisation |
