"""
NETRUNNER // MISSION CTRL v2.0
Game Engine — XP, Ranks, Streaks, Achievements, Credits, Seasons, Prestige
"""

import hashlib
import json
from datetime import datetime, date
from config import (
    RANKS, STREAK_MULTIPLIERS, XP_REWARDS, CREDITS_PER_MISSION,
    ACHIEVEMENTS, CREDIT_COSTS, DAILY_CHALLENGES, SEASONAL_EVENTS,
    PRESTIGE_THRESHOLD, PRESTIGE_BONUSES,
)
import database as db


def get_rank(total_xp):
    current = RANKS[0]
    for threshold, name in RANKS:
        if total_xp >= threshold:
            current = (threshold, name)
        else:
            break
    return current


def get_next_rank(total_xp):
    for threshold, name in RANKS:
        if total_xp < threshold:
            return threshold, name
    return None, None


def get_xp_progress(total_xp):
    current_threshold = 0
    next_threshold = RANKS[1][0] if len(RANKS) > 1 else 100
    for i, (threshold, name) in enumerate(RANKS):
        if total_xp >= threshold:
            current_threshold = threshold
            if i + 1 < len(RANKS):
                next_threshold = RANKS[i + 1][0]
            else:
                return 1.0
        else:
            break
    if next_threshold == current_threshold:
        return 1.0
    return (total_xp - current_threshold) / (next_threshold - current_threshold)


def get_streak_multiplier(streak):
    mult = 1.0
    for threshold, bonus in sorted(STREAK_MULTIPLIERS.items()):
        if streak >= threshold:
            mult = bonus
        else:
            break
    return mult


def get_next_streak_milestone(streak):
    for threshold in sorted(STREAK_MULTIPLIERS.keys()):
        if streak < threshold:
            return threshold
    return None


def calculate_xp_reward(mission, streak, xp_boost=False):
    base_xp = mission.get("xp_reward", XP_REWARDS.get(mission["schedule_type"], 15))
    multiplier = get_streak_multiplier(streak)
    if xp_boost:
        multiplier *= 2.0

    # Prestige permanent bonus
    prestige = db.get_prestige_level()
    if prestige > 0:
        pdata = PRESTIGE_BONUSES.get(min(prestige, max(PRESTIGE_BONUSES.keys())), {})
        multiplier *= pdata.get("perm_xp_mult", 1.0)

    # Seasonal event
    season = get_current_season()
    if season:
        xp_mult = season.get("xp_mult", 1.0)
        multiplier *= xp_mult
        # Category bonus
        cat_bonus = season.get("category_bonus")
        if cat_bonus and mission.get("category") == cat_bonus:
            multiplier *= 2.0

    return int(base_xp * multiplier), multiplier


def calculate_credits(mission):
    base = CREDITS_PER_MISSION.get(mission["schedule_type"], 5)
    season = get_current_season()
    if season:
        base = int(base * season.get("credit_mult", 1.0))
    return base


# ── Seasonal Events ─────────────────────────────────────

def get_current_season():
    month = date.today().month
    return SEASONAL_EVENTS.get(month)


# ── Daily Challenges ────────────────────────────────────

def get_todays_challenge():
    """Get or assign today's daily challenge."""
    state = db.get_daily_challenge_state()
    if state["is_today"]:
        idx = state["idx"]
        return DAILY_CHALLENGES[idx % len(DAILY_CHALLENGES)], state["done"]

    # Deterministic pseudo-random based on date
    today_str = date.today().isoformat()
    h = int(hashlib.md5(today_str.encode()).hexdigest(), 16)
    idx = h % len(DAILY_CHALLENGES)
    db.set_daily_challenge(idx)
    return DAILY_CHALLENGES[idx], False


def complete_daily_challenge_action():
    """Complete today's challenge. Returns XP and credits earned."""
    challenge, already_done = get_todays_challenge()
    if already_done:
        return None
    db.complete_daily_challenge()
    xp = challenge["xp"]
    cr = challenge["credits"]
    db.add_xp(xp)
    db.add_credits(cr)
    db.add_journal_entry("challenge", f"Defi {challenge['name']} complete (+{xp} XP)")
    return {"xp": xp, "credits": cr, "name": challenge["name"]}


def complete_mission_action(mission):
    player = db.get_player()
    streak = player["current_streak"]
    xp_boost = player.get("xp_boost_active", 0)

    xp_earned, multiplier = calculate_xp_reward(mission, streak, xp_boost=bool(xp_boost))
    credits_earned = calculate_credits(mission)

    db.complete_mission(mission["id"], xp_earned, credits_earned, multiplier)
    new_total_xp = db.add_xp(xp_earned)
    db.add_credits(credits_earned)

    # Consume XP boost
    if xp_boost:
        db.update_player(xp_boost_active=0)

    old_rank = get_rank(player["total_xp"])
    new_rank = get_rank(new_total_xp)
    ranked_up = old_rank[1] != new_rank[1]

    # Check if this sub-mission completes a parent long-term mission
    parent_completed = None
    parent_id = mission.get("chain_parent_id")
    if parent_id:
        parent = db.get_mission_by_id(parent_id)
        if parent and parent.get("target_count"):
            progress = db.get_sub_completion_count(parent_id)
            if progress >= parent["target_count"] and not db.is_mission_completed_ever(parent_id):
                # Auto-complete parent!
                parent_xp, parent_mult = calculate_xp_reward(parent, streak)
                parent_credits = calculate_credits(parent)
                db.complete_mission(parent_id, parent_xp, parent_credits, parent_mult)
                db.add_xp(parent_xp)
                new_total_xp += parent_xp
                db.add_credits(parent_credits)
                parent_completed = {
                    "name": parent["name"],
                    "xp_earned": parent_xp,
                    "credits_earned": parent_credits,
                }

    # Check for perfect day
    today_missions = db.get_todays_missions()
    all_done = all(m.get("_completed", False) or m["id"] == mission["id"] for m in today_missions)
    if all_done and len(today_missions) > 0:
        due = len(today_missions)
        done = sum(1 for m in today_missions if m.get("_completed")) + 1
        db.log_daily_status(due, done)

    # Check achievements
    new_achievements = check_achievements()

    return {
        "xp_earned": xp_earned,
        "credits_earned": credits_earned,
        "multiplier": multiplier,
        "new_total_xp": new_total_xp,
        "new_rank": new_rank,
        "ranked_up": ranked_up,
        "streak": player["current_streak"],
        "new_achievements": new_achievements,
        "perfect_day": all_done and len(today_missions) > 0,
        "parent_completed": parent_completed,
    }


def buy_item(item_key):
    # Theme handling: buy vs activate
    if item_key.startswith("theme_"):
        theme_id = item_key.replace("theme_", "")
        player = db.get_player()
        owned = json.loads(player.get("owned_themes", "[]") or "[]")

        if theme_id == "default":
            # Default theme — always free, just activate
            db.update_player(active_theme="default")
            return True, "ACTIVE"

        if theme_id in owned:
            # Already owned — just activate for free
            db.update_player(active_theme=theme_id)
            check_achievements()
            return True, "ACTIVE"
        else:
            # Need to purchase
            cost = CREDIT_COSTS.get(item_key, 0)
            if cost == 0:
                return False, "Item inconnu"
            if not db.spend_credits(cost):
                return False, "Credits insuffisants"
            owned.append(theme_id)
            db.update_player(active_theme=theme_id, owned_themes=json.dumps(owned))
            check_achievements()
            return True, "ACHETE"

    # Non-theme items
    cost = CREDIT_COSTS.get(item_key, 0)
    if cost == 0:
        return False, "Item inconnu"

    if not db.spend_credits(cost):
        return False, "Credits insuffisants"

    player = db.get_player()
    if item_key == "streak_shield":
        db.update_player(streak_shield_active=1)
    elif item_key == "xp_boost_2x":
        db.update_player(xp_boost_active=1)

    check_achievements()
    return True, "OK"


def check_achievements():
    """Check all achievements and unlock new ones. Returns list of newly unlocked."""
    player = db.get_player()
    unlocked = db.get_unlocked_achievements()
    new_unlocks = []

    total = player["total_missions_completed"]
    best_streak = player["best_streak"]
    total_xp = player["total_xp"]
    raids = player.get("raids_completed", 0)
    credits_spent = player.get("credits_spent", 0)
    prestige = player.get("prestige_level", 0)
    challenges_done = player.get("challenges_completed", 0)
    perfect_streak = db.get_perfect_day_streak()
    days_active = db.get_days_active()
    cat_counts = db.get_category_completion_counts()

    checks = {
        # Missions
        "missions_1":       total >= 1,
        "missions_10":      total >= 10,
        "missions_50":      total >= 50,
        "missions_100":     total >= 100,
        "missions_250":     total >= 250,
        "missions_500":     total >= 500,
        "missions_1000":    total >= 1000,
        "missions_2000":    total >= 2000,
        # Streaks
        "streak_3":         best_streak >= 3,
        "streak_7":         best_streak >= 7,
        "streak_14":        best_streak >= 14,
        "streak_30":        best_streak >= 30,
        "streak_60":        best_streak >= 60,
        "streak_100":       best_streak >= 100,
        "streak_200":       best_streak >= 200,
        "streak_365":       best_streak >= 365,
        # Perfect days
        "perfect_day":      perfect_streak >= 1,
        "perfect_week":     perfect_streak >= 7,
        "perfect_month":    perfect_streak >= 30,
        # Focus sessions
        "focus_1":          raids >= 1,
        "focus_10":         raids >= 10,
        "focus_25":         raids >= 25,
        "focus_50":         raids >= 50,
        "focus_100":        raids >= 100,
        # Credits
        "credits_100":      credits_spent >= 100,
        "credits_500":      credits_spent >= 500,
        "credits_2000":     credits_spent >= 2000,
        "credits_5000":     credits_spent >= 5000,
        # Categories
        "cat_health":       cat_counts.get("health", 0) >= 10,
        "cat_code":         cat_counts.get("code", 0) >= 10,
        "cat_learn":        cat_counts.get("learn", 0) >= 10,
        "cat_work":         cat_counts.get("work", 0) >= 10,
        "cat_home":         cat_counts.get("home", 0) >= 10,
        "cat_social":       cat_counts.get("social", 0) >= 10,
        "cat_finance":      cat_counts.get("finance", 0) >= 10,
        "cat_creative":     cat_counts.get("creative", 0) >= 10,
        "cat_all":          all(cat_counts.get(c, 0) >= 5 for c in
                                ["health", "code", "learn", "work", "home", "social", "finance", "creative"]),
        # Longevity
        "days_7":           days_active >= 7,
        "days_30":          days_active >= 30,
        "days_90":          days_active >= 90,
        "days_180":         days_active >= 180,
        "days_365":         days_active >= 365,
        # Prestige
        "prestige_1":       prestige >= 1,
        "prestige_3":       prestige >= 3,
        "prestige_5":       prestige >= 5,
        # Daily challenges
        "challenges_10":    challenges_done >= 10,
        "challenges_50":    challenges_done >= 50,
        "challenges_100":   challenges_done >= 100,
    }

    for ach_id, condition_met in checks.items():
        if condition_met and ach_id not in unlocked and ach_id in ACHIEVEMENTS:
            xp_bonus = ACHIEVEMENTS[ach_id].get("xp", 0)
            db.unlock_achievement(ach_id, xp_bonus)
            if xp_bonus > 0:
                db.update_player(total_xp=player["total_xp"] + xp_bonus)
                player["total_xp"] += xp_bonus
            new_unlocks.append(ach_id)

    return new_unlocks


def get_player_summary():
    player = db.get_player()
    total_xp = player["total_xp"]
    streak = player["current_streak"]
    rank = get_rank(total_xp)
    next_rank_xp, next_rank_name = get_next_rank(total_xp)
    progress = get_xp_progress(total_xp)
    multiplier = get_streak_multiplier(streak)
    next_milestone = get_next_streak_milestone(streak)
    stats = db.get_completion_stats()
    prestige = player.get("prestige_level", 0)
    season = get_current_season()
    can_prestige = total_xp >= PRESTIGE_THRESHOLD

    return {
        "handle": player["handle"],
        "total_xp": total_xp,
        "credits": player.get("credits", 0),
        "credits_spent": player.get("credits_spent", 0),
        "rank_name": rank[1],
        "rank_threshold": rank[0],
        "next_rank_name": next_rank_name,
        "next_rank_xp": next_rank_xp,
        "xp_progress": progress,
        "streak": streak,
        "best_streak": player["best_streak"],
        "multiplier": multiplier,
        "next_streak_milestone": next_milestone,
        "total_completed": player["total_missions_completed"],
        "raids_completed": player.get("raids_completed", 0),
        "xp_boost_active": player.get("xp_boost_active", 0),
        "streak_shield_active": player.get("streak_shield_active", 0),
        "active_theme": player.get("active_theme", "default"),
        "owned_themes": player.get("owned_themes", "[]"),
        "prestige_level": prestige,
        "can_prestige": can_prestige,
        "season": season,
        "stats": stats,
        "created_at": player["created_at"],
    }
