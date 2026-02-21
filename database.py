"""
NETRUNNER // MISSION CTRL v2.2
Database Layer — Multi-profile support
"""

import sqlite3
import os
import json
import csv
import shutil
import glob
from datetime import datetime, date, timedelta

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(_BASE_DIR, "netrunner.db")
BACKUP_DIR = os.path.join(_BASE_DIR, "backups")
PROFILES_FILE = os.path.join(_BASE_DIR, "profiles.json")

# ── Profile Management ──────────────────────────────────

def _load_profiles():
    if os.path.exists(PROFILES_FILE):
        with open(PROFILES_FILE, "r") as f:
            return json.load(f)
    return []


def _save_profiles(profiles):
    with open(PROFILES_FILE, "w") as f:
        json.dump(profiles, f, indent=2)


def get_all_profiles():
    return _load_profiles()


def create_profile(name, color_idx=0):
    profiles = _load_profiles()
    pid = f"player_{len(profiles) + 1}_{name.lower().replace(' ', '_')}"
    profile = {
        "id": pid,
        "name": name,
        "color_idx": color_idx,
        "db_file": f"netrunner_{pid}.db",
        "created_at": datetime.now().isoformat(),
    }
    profiles.append(profile)
    _save_profiles(profiles)
    # Initialize DB for this profile
    old_path = DB_PATH
    set_active_profile(pid)
    init_db()
    update_player(handle=name.upper())
    return profile


def delete_profile(pid):
    profiles = _load_profiles()
    profiles = [p for p in profiles if p["id"] != pid]
    _save_profiles(profiles)
    db_file = os.path.join(_BASE_DIR, f"netrunner_{pid}.db")
    if os.path.exists(db_file):
        os.remove(db_file)


def set_active_profile(pid):
    global DB_PATH
    profiles = _load_profiles()
    for p in profiles:
        if p["id"] == pid:
            DB_PATH = os.path.join(_BASE_DIR, p["db_file"])
            return True
    return False


def get_active_db_path():
    return DB_PATH


def get_profile_db_path(pid):
    profiles = _load_profiles()
    for p in profiles:
        if p["id"] == pid:
            return os.path.join(_BASE_DIR, p["db_file"])
    return None


def get_family_leaderboard():
    """Read summary from ALL profiles for comparison."""
    profiles = _load_profiles()
    board = []
    saved_path = DB_PATH
    for p in profiles:
        db_path = os.path.join(_BASE_DIR, p["db_file"])
        if not os.path.exists(db_path):
            continue
        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            player = dict(conn.execute("SELECT * FROM player WHERE id = 1").fetchone() or {})

            # Today's completion rate
            today = date.today().isoformat()
            today_missions = conn.execute(
                "SELECT COUNT(*) as cnt FROM missions WHERE archived = 0"
            ).fetchone()["cnt"]

            today_done = conn.execute(
                "SELECT COUNT(*) as cnt FROM completions WHERE date(completed_at) = ?",
                (today,)
            ).fetchone()["cnt"]

            rate = (today_done / today_missions * 100) if today_missions > 0 else 0

            # 7-day average completion rate
            week_rates = []
            for i in range(7):
                d = (date.today() - timedelta(days=i)).isoformat()
                due = conn.execute(
                    "SELECT COUNT(*) as cnt FROM missions WHERE archived = 0"
                ).fetchone()["cnt"]
                done = conn.execute(
                    "SELECT COUNT(*) as cnt FROM completions WHERE date(completed_at) = ?",
                    (d,)
                ).fetchone()["cnt"]
                if due > 0:
                    week_rates.append(done / due * 100)
            avg_rate = sum(week_rates) / len(week_rates) if week_rates else 0

            board.append({
                "id": p["id"],
                "name": p["name"],
                "color_idx": p.get("color_idx", 0),
                "total_xp": player.get("total_xp", 0),
                "streak": player.get("current_streak", 0),
                "today_rate": round(rate, 1),
                "week_rate": round(avg_rate, 1),
                "today_done": today_done,
                "today_total": today_missions,
                "total_completed": player.get("total_missions_completed", 0),
                "prestige": player.get("prestige_level", 0),
            })
            conn.close()
        except Exception:
            pass
    # Sort by today_rate desc, then streak desc
    board.sort(key=lambda x: (x["today_rate"], x["streak"]), reverse=True)
    return board


# ── Migration: move existing single-player DB to first profile ──

def migrate_single_to_profiles():
    """If old netrunner.db exists but no profiles, create a profile for it."""
    old_db = os.path.join(_BASE_DIR, "netrunner.db")
    if os.path.exists(old_db) and not os.path.exists(PROFILES_FILE):
        profiles = [{
            "id": "player_1_runner",
            "name": "RUNNER",
            "color_idx": 0,
            "db_file": "netrunner.db",  # Keep the original file
            "created_at": datetime.now().isoformat(),
        }]
        _save_profiles(profiles)
        return True
    return False


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute("""CREATE TABLE IF NOT EXISTS missions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT DEFAULT '',
        schedule_type TEXT NOT NULL,
        schedule_data TEXT DEFAULT '{}',
        category TEXT DEFAULT 'none',
        xp_reward INTEGER DEFAULT 15,
        chain_parent_id INTEGER DEFAULT NULL,
        chain_order INTEGER DEFAULT 0,
        created_at TEXT NOT NULL,
        archived INTEGER DEFAULT 0,
        sort_order INTEGER DEFAULT 0,
        FOREIGN KEY (chain_parent_id) REFERENCES missions(id)
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS completions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        mission_id INTEGER NOT NULL,
        completed_at TEXT NOT NULL,
        xp_earned INTEGER DEFAULT 0,
        credits_earned INTEGER DEFAULT 0,
        streak_bonus REAL DEFAULT 1.0,
        FOREIGN KEY (mission_id) REFERENCES missions(id)
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS player (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        handle TEXT DEFAULT 'RUNNER',
        total_xp INTEGER DEFAULT 0,
        credits INTEGER DEFAULT 0,
        credits_spent INTEGER DEFAULT 0,
        current_streak INTEGER DEFAULT 0,
        best_streak INTEGER DEFAULT 0,
        perfect_day_streak INTEGER DEFAULT 0,
        last_active_date TEXT,
        total_missions_completed INTEGER DEFAULT 0,
        raids_completed INTEGER DEFAULT 0,
        xp_boost_active INTEGER DEFAULT 0,
        streak_shield_active INTEGER DEFAULT 0,
        active_theme TEXT DEFAULT 'default',
        created_at TEXT NOT NULL
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS achievements (
        id TEXT PRIMARY KEY,
        unlocked_at TEXT NOT NULL,
        xp_awarded INTEGER DEFAULT 0
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS daily_log (
        log_date TEXT PRIMARY KEY,
        missions_due INTEGER DEFAULT 0,
        missions_done INTEGER DEFAULT 0,
        perfect INTEGER DEFAULT 0
    )""")

    # Initialize player
    c.execute("SELECT COUNT(*) FROM player")
    if c.fetchone()[0] == 0:
        c.execute(
            "INSERT INTO player (id, created_at, last_active_date) VALUES (1, ?, ?)",
            (datetime.now().isoformat(), date.today().isoformat()),
        )

    # Migrate: add missing columns silently
    for col, default in [
        ("category", "'none'"), ("chain_parent_id", "NULL"), ("chain_order", "0"),
        ("target_count", "NULL"),
    ]:
        try:
            c.execute(f"ALTER TABLE missions ADD COLUMN {col} DEFAULT {default}")
        except sqlite3.OperationalError:
            pass

    for col, default in [
        ("credits", "0"), ("credits_spent", "0"), ("perfect_day_streak", "0"),
        ("raids_completed", "0"), ("xp_boost_active", "0"),
        ("streak_shield_active", "0"), ("active_theme", "'default'"),
        ("prestige_level", "0"),
        ("daily_challenge_date", "''"), ("daily_challenge_idx", "0"),
        ("daily_challenge_done", "0"), ("challenges_completed", "0"),
        ("owned_themes", "'[]'"),
    ]:
        try:
            c.execute(f"ALTER TABLE player ADD COLUMN {col} DEFAULT {default}")
        except sqlite3.OperationalError:
            pass

    # Journal table
    c.execute("""CREATE TABLE IF NOT EXISTS journal (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        entry_date TEXT NOT NULL,
        entry_type TEXT NOT NULL,
        message TEXT NOT NULL
    )""")

    for col, default in [("credits_earned", "0")]:
        try:
            c.execute(f"ALTER TABLE completions ADD COLUMN {col} INTEGER DEFAULT {default}")
        except sqlite3.OperationalError:
            pass

    conn.commit()
    conn.close()


# ── Mission CRUD ────────────────────────────────────────

def create_mission(name, description, schedule_type, schedule_data=None,
                   xp_reward=15, category="none", chain_parent_id=None, chain_order=0,
                   target_count=None):
    conn = get_db()
    c = conn.cursor()
    c.execute(
        """INSERT INTO missions (name, description, schedule_type, schedule_data,
           xp_reward, category, chain_parent_id, chain_order, target_count, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (name, description, schedule_type, json.dumps(schedule_data or {}),
         xp_reward, category, chain_parent_id, chain_order, target_count,
         datetime.now().isoformat()),
    )
    mid = c.lastrowid
    conn.commit()
    conn.close()
    return mid


def get_all_missions(include_archived=False):
    conn = get_db()
    q = "SELECT * FROM missions ORDER BY sort_order, id"
    if not include_archived:
        q = "SELECT * FROM missions WHERE archived = 0 ORDER BY sort_order, id"
    rows = conn.execute(q).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_missions_by_type(schedule_type):
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM missions WHERE schedule_type = ? AND archived = 0 ORDER BY sort_order, id",
        (schedule_type,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def archive_mission(mission_id):
    conn = get_db()
    conn.execute("UPDATE missions SET archived = 1 WHERE id = ?", (mission_id,))
    conn.commit()
    conn.close()


def delete_mission(mission_id):
    conn = get_db()
    conn.execute("DELETE FROM completions WHERE mission_id = ?", (mission_id,))
    # Unlink children from chain
    conn.execute("UPDATE missions SET chain_parent_id = NULL WHERE chain_parent_id = ?", (mission_id,))
    conn.execute("DELETE FROM missions WHERE id = ?", (mission_id,))
    conn.commit()
    conn.close()


def get_chain_children(parent_id):
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM missions WHERE chain_parent_id = ? AND archived = 0 ORDER BY chain_order",
        (parent_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_sub_completion_count(parent_id):
    """Count total completions of ALL sub-missions linked to this parent."""
    conn = get_db()
    row = conn.execute(
        """SELECT COUNT(*) as cnt FROM completions c
           JOIN missions m ON c.mission_id = m.id
           WHERE m.chain_parent_id = ? AND m.archived = 0""",
        (parent_id,),
    ).fetchone()
    conn.close()
    return row["cnt"] if row else 0


def get_long_term_missions():
    """Get all active long_term missions (potential parents for sub-missions)."""
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM missions WHERE schedule_type = 'long_term' AND archived = 0 ORDER BY id",
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_mission_by_id(mission_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM missions WHERE id = ?", (mission_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_next_chain_mission(parent_id):
    """Get next uncompleted mission in a chain."""
    children = get_chain_children(parent_id)
    for child in children:
        if not is_mission_completed_ever(child["id"]):
            return child
    return None


# ── Completions ─────────────────────────────────────────

def complete_mission(mission_id, xp_earned, credits_earned=0, streak_bonus=1.0):
    conn = get_db()
    conn.execute(
        "INSERT INTO completions (mission_id, completed_at, xp_earned, credits_earned, streak_bonus) VALUES (?, ?, ?, ?, ?)",
        (mission_id, datetime.now().isoformat(), xp_earned, credits_earned, streak_bonus),
    )
    conn.commit()
    conn.close()


def is_mission_completed_today(mission_id):
    conn = get_db()
    today = date.today().isoformat()
    row = conn.execute(
        "SELECT COUNT(*) as cnt FROM completions WHERE mission_id = ? AND completed_at LIKE ?",
        (mission_id, f"{today}%"),
    ).fetchone()
    conn.close()
    return row["cnt"] > 0


def is_mission_completed_this_week(mission_id):
    conn = get_db()
    start = (date.today() - timedelta(days=date.today().weekday())).isoformat()
    row = conn.execute(
        "SELECT COUNT(*) as cnt FROM completions WHERE mission_id = ? AND completed_at >= ?",
        (mission_id, start),
    ).fetchone()
    conn.close()
    return row["cnt"] > 0


def is_mission_completed_this_month(mission_id):
    conn = get_db()
    start = date.today().replace(day=1).isoformat()
    row = conn.execute(
        "SELECT COUNT(*) as cnt FROM completions WHERE mission_id = ? AND completed_at >= ?",
        (mission_id, start),
    ).fetchone()
    conn.close()
    return row["cnt"] > 0


def is_mission_completed_ever(mission_id):
    conn = get_db()
    row = conn.execute(
        "SELECT COUNT(*) as cnt FROM completions WHERE mission_id = ?", (mission_id,),
    ).fetchone()
    conn.close()
    return row["cnt"] > 0


def get_todays_missions():
    missions = get_all_missions()
    due = []
    for m in missions:
        stype = m["schedule_type"]
        mid = m["id"]

        # Sub-missions: show them normally based on their own schedule
        # (don't skip chain children anymore — they appear as regular missions)

        if stype == "daily":
            m["_completed"] = is_mission_completed_today(mid)
            due.append(m)
        elif stype == "weekly":
            data = json.loads(m["schedule_data"]) if m["schedule_data"] else {}
            if date.today().weekday() == data.get("weekday", 0):
                m["_completed"] = is_mission_completed_this_week(mid)
                due.append(m)
        elif stype == "monthly":
            data = json.loads(m["schedule_data"]) if m["schedule_data"] else {}
            if date.today().day == data.get("month_day", 1):
                m["_completed"] = is_mission_completed_this_month(mid)
                due.append(m)
        elif stype == "one_time":
            if not is_mission_completed_ever(mid):
                m["_completed"] = False
                due.append(m)
        elif stype == "long_term":
            target = m.get("target_count")
            if target and target > 0:
                # Has sub-missions — check progress
                progress = get_sub_completion_count(mid)
                m["_sub_progress"] = progress
                m["_sub_target"] = target
                if progress >= target:
                    # Auto-complete if not already done
                    if not is_mission_completed_ever(mid):
                        m["_completed"] = False
                        m["_auto_ready"] = True
                    else:
                        m["_completed"] = True
                else:
                    m["_completed"] = False
                due.append(m)
            else:
                # No target — manual long-term mission
                if not is_mission_completed_ever(mid):
                    m["_completed"] = False
                    due.append(m)

    return due


def get_completion_count_today():
    conn = get_db()
    today = date.today().isoformat()
    row = conn.execute(
        "SELECT COUNT(*) as cnt FROM completions WHERE completed_at LIKE ?",
        (f"{today}%",),
    ).fetchone()
    conn.close()
    return row["cnt"]


def get_completion_stats():
    conn = get_db()
    today = date.today()
    start_week = (today - timedelta(days=today.weekday())).isoformat()
    start_month = today.replace(day=1).isoformat()

    today_cnt = conn.execute(
        "SELECT COUNT(*) as cnt FROM completions WHERE completed_at LIKE ?",
        (f"{today.isoformat()}%",),
    ).fetchone()["cnt"]

    week_cnt = conn.execute(
        "SELECT COUNT(*) as cnt FROM completions WHERE completed_at >= ?", (start_week,),
    ).fetchone()["cnt"]

    month_cnt = conn.execute(
        "SELECT COUNT(*) as cnt FROM completions WHERE completed_at >= ?", (start_month,),
    ).fetchone()["cnt"]

    total_cnt = conn.execute("SELECT COUNT(*) as cnt FROM completions").fetchone()["cnt"]
    total_xp = conn.execute("SELECT COALESCE(SUM(xp_earned),0) as t FROM completions").fetchone()["t"]

    week_data = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        cnt = conn.execute(
            "SELECT COUNT(*) as cnt FROM completions WHERE completed_at LIKE ?",
            (f"{d.isoformat()}%",),
        ).fetchone()["cnt"]
        week_data.append({"date": d, "count": cnt})

    conn.close()
    return {
        "today": today_cnt, "week": week_cnt, "month": month_cnt,
        "total": total_cnt, "total_xp": total_xp, "week_data": week_data,
    }


def log_daily_status(missions_due, missions_done):
    conn = get_db()
    today = date.today().isoformat()
    perfect = 1 if missions_due > 0 and missions_done >= missions_due else 0
    conn.execute(
        "INSERT OR REPLACE INTO daily_log (log_date, missions_due, missions_done, perfect) VALUES (?,?,?,?)",
        (today, missions_due, missions_done, perfect),
    )
    conn.commit()
    conn.close()
    return perfect


def get_perfect_day_streak():
    conn = get_db()
    today = date.today()
    streak = 0
    for i in range(365):
        d = (today - timedelta(days=i)).isoformat()
        row = conn.execute("SELECT perfect FROM daily_log WHERE log_date = ?", (d,)).fetchone()
        if row and row["perfect"]:
            streak += 1
        else:
            break
    conn.close()
    return streak


# ── Player ──────────────────────────────────────────────

def get_player():
    conn = get_db()
    row = conn.execute("SELECT * FROM player WHERE id = 1").fetchone()
    conn.close()
    return dict(row) if row else None


def update_player(**kwargs):
    conn = get_db()
    sets = ", ".join(f"{k} = ?" for k in kwargs)
    conn.execute(f"UPDATE player SET {sets} WHERE id = 1", list(kwargs.values()))
    conn.commit()
    conn.close()


def update_streak():
    player = get_player()
    today = date.today()
    last_active = player.get("last_active_date")
    if last_active:
        last_date = date.fromisoformat(last_active)
        diff = (today - last_date).days
        if diff == 0:
            return
        elif diff == 1:
            new_streak = player["current_streak"] + 1
            best = max(player["best_streak"], new_streak)
            update_player(current_streak=new_streak, best_streak=best, last_active_date=today.isoformat())
        else:
            # Check streak shield
            shield = player.get("streak_shield_active", 0)
            if shield and diff == 2:
                update_player(streak_shield_active=0, last_active_date=today.isoformat())
            else:
                update_player(current_streak=1, last_active_date=today.isoformat(), streak_shield_active=0)
    else:
        update_player(current_streak=1, last_active_date=today.isoformat())


def add_xp(amount):
    player = get_player()
    new_xp = player["total_xp"] + amount
    new_total = player["total_missions_completed"] + 1
    update_player(total_xp=new_xp, total_missions_completed=new_total)
    update_streak()
    return new_xp


def add_credits(amount):
    player = get_player()
    new_credits = player.get("credits", 0) + amount
    update_player(credits=new_credits)
    return new_credits


def spend_credits(amount):
    player = get_player()
    current = player.get("credits", 0)
    if current < amount:
        return False
    spent = player.get("credits_spent", 0) + amount
    update_player(credits=current - amount, credits_spent=spent)
    return True


def increment_raids():
    player = get_player()
    update_player(raids_completed=player.get("raids_completed", 0) + 1)


# ── Achievements ────────────────────────────────────────

def get_unlocked_achievements():
    conn = get_db()
    rows = conn.execute("SELECT * FROM achievements").fetchall()
    conn.close()
    return {r["id"]: dict(r) for r in rows}


def unlock_achievement(achievement_id, xp_awarded=0):
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO achievements (id, unlocked_at, xp_awarded) VALUES (?, ?, ?)",
            (achievement_id, datetime.now().isoformat(), xp_awarded),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        pass  # Already unlocked
    conn.close()


# ── Reset ───────────────────────────────────────────────

def reset_all():
    conn = get_db()
    conn.execute("DELETE FROM completions")
    conn.execute("DELETE FROM missions")
    conn.execute("DELETE FROM achievements")
    conn.execute("DELETE FROM daily_log")
    conn.execute("DELETE FROM journal")
    conn.execute("DELETE FROM player")
    conn.execute(
        "INSERT INTO player (id, total_xp, credits, credits_spent, current_streak, best_streak, "
        "perfect_day_streak, total_missions_completed, raids_completed, "
        "xp_boost_active, streak_shield_active, active_theme, owned_themes, "
        "prestige_level, daily_challenge_date, daily_challenge_idx, daily_challenge_done, "
        "challenges_completed, created_at, last_active_date) "
        "VALUES (1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'default', '[]', "
        "0, '', 0, 0, 0, ?, ?)",
        (datetime.now().isoformat(), date.today().isoformat()),
    )
    conn.commit()
    conn.close()


# ── Backup ──────────────────────────────────────────────

def auto_backup(keep=7):
    if not os.path.exists(DB_PATH):
        return
    os.makedirs(BACKUP_DIR, exist_ok=True)
    today_str = date.today().isoformat()
    backup_path = os.path.join(BACKUP_DIR, f"netrunner_{today_str}.db")
    if not os.path.exists(backup_path):
        shutil.copy2(DB_PATH, backup_path)
    # Cleanup old backups
    backups = sorted(glob.glob(os.path.join(BACKUP_DIR, "netrunner_*.db")))
    while len(backups) > keep:
        os.remove(backups.pop(0))


# ── CSV Export ──────────────────────────────────────────

def export_csv(filepath=None):
    if filepath is None:
        filepath = os.path.join(os.path.dirname(DB_PATH), "netrunner_export.csv")
    conn = get_db()
    rows = conn.execute(
        """SELECT c.completed_at, m.name, m.schedule_type, m.category,
                  c.xp_earned, c.credits_earned, c.streak_bonus
           FROM completions c JOIN missions m ON c.mission_id = m.id
           ORDER BY c.completed_at"""
    ).fetchall()
    conn.close()
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Date", "Mission", "Type", "Categorie", "XP", "Credits", "Streak_Bonus"])
        for r in rows:
            writer.writerow([r["completed_at"], r["name"], r["schedule_type"],
                             r["category"], r["xp_earned"], r["credits_earned"], r["streak_bonus"]])
    return filepath


# ── Journal ─────────────────────────────────────────────

def add_journal_entry(entry_type, message):
    conn = get_db()
    conn.execute(
        "INSERT INTO journal (entry_date, entry_type, message) VALUES (?, ?, ?)",
        (datetime.now().isoformat(), entry_type, message),
    )
    conn.commit()
    conn.close()


def get_journal_entries(limit=50):
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM journal ORDER BY id DESC LIMIT ?", (limit,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Daily Challenge ─────────────────────────────────────

def get_daily_challenge_state():
    player = get_player()
    today = date.today().isoformat()
    return {
        "date": player.get("daily_challenge_date", ""),
        "idx": player.get("daily_challenge_idx", 0),
        "done": player.get("daily_challenge_done", 0),
        "is_today": player.get("daily_challenge_date", "") == today,
    }


def set_daily_challenge(idx):
    update_player(
        daily_challenge_date=date.today().isoformat(),
        daily_challenge_idx=idx,
        daily_challenge_done=0,
    )


def complete_daily_challenge():
    player = get_player()
    count = player.get("challenges_completed", 0) + 1
    update_player(daily_challenge_done=1, challenges_completed=count)


# ── Category Counts ─────────────────────────────────────

def get_category_completion_counts():
    """Return dict of category -> completion count."""
    conn = get_db()
    rows = conn.execute(
        """SELECT m.category, COUNT(*) as cnt FROM completions c
           JOIN missions m ON c.mission_id = m.id
           GROUP BY m.category"""
    ).fetchall()
    conn.close()
    return {r["category"]: r["cnt"] for r in rows}


# ── Active Days ─────────────────────────────────────────

def get_days_active():
    """Count distinct days with at least one completion."""
    conn = get_db()
    row = conn.execute(
        "SELECT COUNT(DISTINCT date(completed_at)) as cnt FROM completions"
    ).fetchone()
    conn.close()
    return row["cnt"] if row else 0


# ── Prestige ────────────────────────────────────────────

def get_prestige_level():
    player = get_player()
    return player.get("prestige_level", 0)


def do_prestige():
    """Reset XP and missions but keep prestige level and achievements."""
    player = get_player()
    new_level = player.get("prestige_level", 0) + 1
    conn = get_db()
    conn.execute("DELETE FROM completions")
    conn.execute("DELETE FROM daily_log")
    conn.execute(
        "UPDATE player SET total_xp = 0, credits = 0, current_streak = 0, "
        "total_missions_completed = 0, raids_completed = 0, prestige_level = ?, "
        "daily_challenge_done = 0, created_at = ?, last_active_date = ? WHERE id = 1",
        (new_level, datetime.now().isoformat(), date.today().isoformat()),
    )
    conn.commit()
    conn.close()
    add_journal_entry("prestige", f"PRESTIGE LEVEL {new_level} ATTEINT")
    return new_level
