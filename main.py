#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════╗
║          NETRUNNER // MISSION CTRL v2.0                      ║
╚══════════════════════════════════════════════════════════════╝
"""

import sys
import os
import struct
import threading
import glob
import fcntl

import pygame
import json
import time
import math
import random
import sqlite3
from datetime import datetime, date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import *
from ui_renderer import (
    get_fonts, draw_panel, draw_scanlines, draw_progress_bar,
    draw_text, draw_glitch_text, draw_button, draw_checkbox,
    draw_xp_popup, draw_pulsing_border, draw_top_bar,
    draw_nav_bar, draw_glow_rect, VirtualKeyboard,
    set_active_theme, dim_color,
)
import database as db
import game_engine as ge
import sounds


# ══════════════════════════════════════════════════════════════
# Direct /dev/input touchscreen reader — bypasses SDL2 entirely
# Fixes: RPi touchscreen not working without physical keyboard
# Uses a queue (not pygame.event.post) to avoid double events
# ══════════════════════════════════════════════════════════════

INPUT_EVENT_SIZE = struct.calcsize("llHHi")
EVIOCGABS = lambda axis: 0x80184540 + axis
EVIOCGNAME = lambda length: 0x80004506 + (length << 16)

import collections
_touch_queue = collections.deque(maxlen=64)


def _find_touchscreen():
    """Scan /dev/input/event* for a touchscreen device."""
    for path in sorted(glob.glob("/dev/input/event*")):
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            # Check device name
            buf = bytearray(256)
            try:
                fcntl.ioctl(fd, EVIOCGNAME(256), buf)
                name = buf.split(b'\x00')[0].decode('utf-8', errors='replace')
            except Exception:
                name = ""
            # Check if device has ABS_X(0) + ABS_Y(1) or MT_X(0x35) + MT_Y(0x36)
            axes = {}
            for axis_id, label in [(0x35, "mt_x"), (0x36, "mt_y"), (0, "x"), (1, "y")]:
                try:
                    info = bytearray(20)
                    fcntl.ioctl(fd, EVIOCGABS(axis_id), info)
                    val, lo, hi, _fz, _fl = struct.unpack("iiiii", info)
                    axes[label] = (lo, hi)
                except Exception:
                    pass
            os.close(fd)

            if "mt_x" in axes and "mt_y" in axes:
                return path, axes["mt_x"], axes["mt_y"]
            elif "x" in axes and "y" in axes:
                return path, axes["x"], axes["y"]
        except (PermissionError, OSError):
            continue
    return None, None, None


def _touch_thread(dev_path, x_range, y_range, screen_w, screen_h):
    """Background thread: read raw events, put in queue."""
    x_min, x_max = x_range
    y_min, y_max = y_range
    x_span = max(x_max - x_min, 1)
    y_span = max(y_max - y_min, 1)
    cur_x, cur_y = 0, 0
    touching = False
    pending_down = False  # Wait for SYN before posting down

    while True:
        try:
            fd = os.open(dev_path, os.O_RDONLY)
        except Exception:
            time.sleep(3)
            continue
        try:
            while True:
                data = os.read(fd, INPUT_EVENT_SIZE)
                if len(data) < INPUT_EVENT_SIZE:
                    continue
                _s, _us, etype, code, value = struct.unpack("llHHi", data)

                if etype == 3:  # EV_ABS
                    if code in (0, 0x35):   # ABS_X or MT_X
                        cur_x = int((value - x_min) / x_span * screen_w)
                        cur_x = max(0, min(screen_w - 1, cur_x))
                    elif code in (1, 0x36): # ABS_Y or MT_Y
                        cur_y = int((value - y_min) / y_span * screen_h)
                        cur_y = max(0, min(screen_h - 1, cur_y))
                    elif code == 0x39:      # ABS_MT_TRACKING_ID
                        if value >= 0 and not touching:
                            touching = True
                            pending_down = True
                        elif value < 0 and touching:
                            touching = False
                            pending_down = False
                            _touch_queue.append(("up", cur_x, cur_y))

                elif etype == 1 and code == 0x14a:  # BTN_TOUCH
                    if value == 1 and not touching:
                        touching = True
                        pending_down = True
                    elif value == 0 and touching:
                        touching = False
                        pending_down = False
                        _touch_queue.append(("up", cur_x, cur_y))

                elif etype == 0:  # EV_SYN
                    if pending_down:
                        pending_down = False
                        _touch_queue.append(("down", cur_x, cur_y))
                    elif touching:
                        _touch_queue.append(("move", cur_x, cur_y))

        except OSError:
            pass
        except Exception as e:
            print(f"[touch] Error: {e}")
        finally:
            try:
                os.close(fd)
            except Exception:
                pass
            time.sleep(1)


def start_touch_reader(screen_w, screen_h):
    """Start direct touch input reader. Safe no-op if no touchscreen found."""
    dev_path, x_range, y_range = _find_touchscreen()
    if dev_path is None:
        print("[touch] No touchscreen found, skipping direct reader")
        return
    print(f"[touch] Starting direct reader on {dev_path}")
    t = threading.Thread(target=_touch_thread,
                         args=(dev_path, x_range, y_range, screen_w, screen_h),
                         daemon=True)
    t.start()


class NetrunnerApp:
    def __init__(self):
        pygame.init()
        try:
            info = pygame.display.Info()
            if info.current_w <= 1024:
                self.screen = pygame.display.set_mode(
                    (SCREEN_WIDTH, SCREEN_HEIGHT), pygame.FULLSCREEN)
            else:
                self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        except Exception:
            self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))

        # Start direct touchscreen reader (bypasses SDL input)
        start_touch_reader(SCREEN_WIDTH, SCREEN_HEIGHT)
        self._last_direct_touch = 0

        pygame.display.set_caption(APP_TITLE)
        self.clock = pygame.time.Clock()
        self.running = True

        # Sound
        sounds.init_sounds()

        # State
        self.current_screen = "dashboard"
        self.fonts = get_fonts()
        self.keyboard = VirtualKeyboard()
        self.scroll_offset = 0
        self.max_scroll = 0
        self.touch_start_y = None
        self.is_scrolling = False

        # Animations
        self.xp_popups = []
        self.glitch_timer = 0
        self.boot_animation = True
        self.boot_start = time.time()
        self.flash_alpha = 0
        self.anim_time = 0.0

        # Rank-up animation
        self.rank_up_active = False
        self.rank_up_name = ""
        self.rank_up_start = 0

        # Achievement popup queue
        self.achievement_queue = []
        self.achievement_display_start = 0

        # Mission creation
        self.new_mission = self._default_new_mission()
        self.editing_field = None
        self.mission_filter = "all"

        # Focus session (Raid)
        self.raid_active = False
        self.raid_duration = 25
        self.raid_name = "DEEP_FOCUS"
        self.raid_bonus_xp = 30
        self.raid_start_time = 0
        self.raid_missions_done = 0
        self.raid_paused = False
        self.raid_focus_mission = None
        self.raid_selecting_mission = False

        # Idle clock
        self.last_interaction = time.time()
        self.idle_mode = False

        # Stats sub-screens
        self.show_shop = False
        self.show_achievements = False
        self._show_tools = False
        self._show_journal = False
        self._show_family = False

        # Confirm dialog
        self.confirm_dialog = None

        # Cache
        self._player_cache = None
        self._player_cache_time = 0
        self._missions_cache = None
        self._missions_cache_time = 0

        # Profiles (MUST be last — _select_profile resets state)
        db.migrate_single_to_profiles()
        self.profiles = db.get_all_profiles()
        self.active_profile = None
        self.profile_screen = False
        self.creating_profile = False
        self.new_profile_name = ""
        self.new_profile_color = 0

        if len(self.profiles) == 1:
            self._select_profile(self.profiles[0]["id"])
            self.profile_screen = False
        elif len(self.profiles) > 1:
            self.profile_screen = True
        else:
            self.profile_screen = True
            self.creating_profile = True

    def _default_new_mission(self):
        return {
            "name": "", "description": "", "schedule_type": "daily",
            "weekday": 0, "month_day": 1, "xp_reward": 15,
            "category": "none", "chain_parent_id": None, "target_count": 0,
        }

    def get_player_summary(self):
        now = time.time()
        if self._player_cache is None or now - self._player_cache_time > 1.0:
            self._player_cache = ge.get_player_summary()
            self._player_cache_time = now
            set_active_theme(self._player_cache.get("active_theme", "default"))
        return self._player_cache

    def invalidate_cache(self):
        self._player_cache = None
        self._missions_cache = None

    def _select_profile(self, pid):
        db.set_active_profile(pid)
        db.init_db()
        db.auto_backup()
        self.active_profile = pid
        self.profiles = db.get_all_profiles()
        self.invalidate_cache()
        # Reset all app state
        self.current_screen = "dashboard"
        self.scroll_offset = 0
        self.show_shop = False
        self.show_achievements = False
        self._show_tools = False
        self._show_journal = False
        self._show_family = False
        self.raid_active = False
        self.raid_selecting_mission = False
        self.keyboard.visible = False
        self.confirm_dialog = None

    def _switch_to_profile_select(self):
        self.profiles = db.get_all_profiles()
        self.profile_screen = True
        self.creating_profile = False
        self.keyboard.visible = False
        self.confirm_dialog = None
        self.raid_active = False
        self.raid_selecting_mission = False
        self.scroll_offset = 0
        self.show_shop = False
        self.show_achievements = False
        self._show_tools = False
        self._show_journal = False
        self._show_family = False
        self.current_screen = "dashboard"
        self.invalidate_cache()

    def get_today_missions(self):
        now = time.time()
        if self._missions_cache is None or now - self._missions_cache_time > 0.5:
            self._missions_cache = db.get_todays_missions()
            self._missions_cache_time = now
        return self._missions_cache

    # ── Main Loop ───────────────────────────────────────

    def run(self):
        while self.running:
            self.handle_events()
            self.update()
            self.draw()
            self.clock.tick(FPS)
        pygame.quit()
        sys.exit()

    def handle_events(self):
        # Drain direct touch queue first (dedup with SDL events)
        now = time.time()
        sdl_had_mousedown = False

        # Process direct touch events
        while _touch_queue:
            try:
                evt_type, tx, ty = _touch_queue.popleft()
            except IndexError:
                break
            if evt_type == "down":
                self.last_interaction = now
                if self.idle_mode:
                    self.idle_mode = False
                    continue
                self._last_direct_touch = now
                self.handle_touch((tx, ty))
                self.touch_start_y = ty
                self.is_scrolling = False
            elif evt_type == "move":
                if self.touch_start_y is not None:
                    dy = ty - self.touch_start_y
                    if abs(dy) > 10:
                        self.is_scrolling = True
                        self.scroll_offset = max(0, min(self.max_scroll, self.scroll_offset - dy))
                        self.touch_start_y = ty
            elif evt_type == "up":
                self.touch_start_y = None
                self.is_scrolling = False

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

            elif event.type == pygame.KEYDOWN:
                self.last_interaction = time.time()
                if self.idle_mode:
                    self.idle_mode = False
                    continue
                # Virtual keyboard takes priority when visible
                if self.keyboard.visible:
                    if event.key == pygame.K_ESCAPE:
                        self.keyboard.cancel()
                        continue
                    if self.keyboard.handle_hw_key(event):
                        continue
                # Profile creation direct typing (when virtual keyboard NOT open)
                if self.profile_screen and self.creating_profile:
                    if event.key == pygame.K_RETURN and self.new_profile_name.strip():
                        self._create_profile_action()
                        continue
                    elif event.key == pygame.K_BACKSPACE:
                        self.new_profile_name = self.new_profile_name[:-1]
                        continue
                    elif event.key == pygame.K_ESCAPE:
                        if self.profiles:
                            self.creating_profile = False
                        continue
                # USB keyboard to virtual keyboard
                if event.key == pygame.K_ESCAPE:
                    if self.confirm_dialog:
                        self.confirm_dialog = None
                    elif self.profile_screen and self.creating_profile:
                        if self.profiles:
                            self.creating_profile = False
                    elif self.profile_screen:
                        if self.active_profile:
                            self.profile_screen = False
                        else:
                            self.running = False
                    elif self.rank_up_active:
                        self.rank_up_active = False
                    else:
                        self.running = False
                elif event.key == pygame.K_F11:
                    pygame.display.toggle_fullscreen()

            elif event.type == pygame.TEXTINPUT:
                self.last_interaction = time.time()
                if self.keyboard.visible:
                    self.keyboard.handle_hw_key(event)
                    continue
                if self.profile_screen and self.creating_profile:
                    if len(self.new_profile_name) < 12:
                        self.new_profile_name += event.text
                    continue

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    # Skip if direct touch already handled this tap
                    if now - getattr(self, '_last_direct_touch', 0) < 0.1:
                        continue
                    self.last_interaction = time.time()
                    if self.idle_mode:
                        self.idle_mode = False
                        continue
                    self.handle_touch(event.pos)
                    self.touch_start_y = event.pos[1]
                    self.is_scrolling = False

            elif event.type == pygame.MOUSEMOTION:
                if now - getattr(self, '_last_direct_touch', 0) < 0.1:
                    continue
                if self.touch_start_y is not None and event.buttons[0]:
                    dy = event.pos[1] - self.touch_start_y
                    if abs(dy) > 10:
                        self.is_scrolling = True
                        self.scroll_offset = max(0, min(self.max_scroll, self.scroll_offset - dy))
                        self.touch_start_y = event.pos[1]

            elif event.type == pygame.MOUSEBUTTONUP:
                if now - getattr(self, '_last_direct_touch', 0) < 0.1:
                    continue
                self.touch_start_y = None
                self.is_scrolling = False

    def handle_touch(self, pos):
        # Confirm dialog takes priority everywhere
        if self.confirm_dialog:
            self._handle_confirm_touch(pos)
            return

        # Keyboard takes priority when visible (including on profile screen)
        if self.keyboard.visible:
            if self.keyboard.handle_touch(pos):
                return

        if self.profile_screen:
            self._handle_profile_touch(pos)
            return

        if self.boot_animation:
            self.boot_animation = False
            return

        if self.rank_up_active:
            self.rank_up_active = False
            return

        if self.achievement_queue:
            self.achievement_queue.pop(0)
            return

        # Nav bar
        nav_y = SCREEN_HEIGHT - NAV_BAR_HEIGHT
        if pos[1] >= nav_y:
            btn_w = SCREEN_WIDTH // len(SCREENS)
            idx = pos[0] // btn_w
            if 0 <= idx < len(SCREENS):
                new_screen = SCREENS[idx]
                if new_screen != self.current_screen:
                    self.current_screen = new_screen
                    self.scroll_offset = 0
                    self.show_shop = False
                    self.show_achievements = False
                    self.invalidate_cache()
                    sounds.play("click", 0.3)
            return

        if not self.is_scrolling:
            handler = {
                "dashboard": self._handle_dashboard_touch,
                "missions": self._handle_missions_touch,
                "add_mission": self._handle_add_mission_touch,
                "raid": self._handle_raid_touch,
                "stats": self._handle_stats_touch,
            }.get(self.current_screen)
            if handler:
                handler(pos)

    def update(self):
        now = time.time()
        self.anim_time = now
        self.glitch_timer = (self.glitch_timer + 1) % 300
        self.xp_popups = [(t, c, s) for t, c, s in self.xp_popups if now - s < 1.5]
        if self.flash_alpha > 0:
            self.flash_alpha = max(0, self.flash_alpha - 8)

        # Idle check (not on profile screen)
        if not self.idle_mode and not self.raid_active and not self.profile_screen:
            if now - self.last_interaction > IDLE_TIMEOUT:
                self.idle_mode = True

        # Raid timer tick
        if self.raid_active and not self.raid_paused:
            elapsed = now - self.raid_start_time
            remaining = self.raid_duration * 60 - elapsed
            if remaining <= 0:
                self._end_raid(completed=True)

    def draw(self):
        self.screen.fill(DARK_BG)

        if self.profile_screen:
            self._draw_profile_screen()
            if self.keyboard.visible:
                self.keyboard.draw(self.screen)
            if self.confirm_dialog:
                self._draw_confirm_dialog()
        elif self.idle_mode:
            self._draw_idle_clock()
        elif self.boot_animation:
            self._draw_boot_screen()
        elif self.rank_up_active:
            self._draw_rank_up()
        else:
            player = self.get_player_summary()
            current_time = datetime.now()
            draw_top_bar(self.screen, player, current_time)

            drawer = {
                "dashboard": self._draw_dashboard,
                "missions": self._draw_missions,
                "add_mission": self._draw_add_mission,
                "raid": self._draw_raid,
                "stats": self._draw_stats,
            }.get(self.current_screen)
            if drawer:
                if self.current_screen in ("dashboard", "missions", "stats", "raid"):
                    drawer(player)
                else:
                    drawer()

            draw_nav_bar(self.screen, self.current_screen)

            if self.keyboard.visible:
                self.keyboard.draw(self.screen)
            if self.confirm_dialog:
                self._draw_confirm_dialog()
            if self.achievement_queue:
                self._draw_achievement_popup()

            now = time.time()
            for text, center, start in self.xp_popups:
                draw_xp_popup(self.screen, text, center, (now - start) / 1.5)

            if self.flash_alpha > 0:
                fs = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
                fs.fill((0, 255, 244, self.flash_alpha))
                self.screen.blit(fs, (0, 0))

            draw_scanlines(self.screen, alpha=12)
            if self.glitch_timer < 3:
                self._draw_glitch_effect()

        pygame.display.flip()

    # ── Idle Clock ──────────────────────────────────────

    def _draw_idle_clock(self):
        from ui_renderer import get_accent, dim_color
        a1, a2, a3 = get_accent()
        a1_dim = dim_color(a1)

        now = datetime.now()
        t = time.time()

        # Subtle background grid in theme color
        r1, g1, b1 = a1
        for x in range(0, SCREEN_WIDTH, 40):
            alpha = int(15 + 5 * math.sin(t * 0.5 + x * 0.1))
            pygame.draw.line(self.screen, (int(r1 * alpha / 255), int(g1 * alpha / 255), int(b1 * alpha / 255)),
                             (x, 0), (x, SCREEN_HEIGHT))
        for y in range(0, SCREEN_HEIGHT, 40):
            alpha = int(15 + 5 * math.sin(t * 0.3 + y * 0.1))
            pygame.draw.line(self.screen, (int(r1 * alpha / 255), int(g1 * alpha / 255), int(b1 * alpha / 255)),
                             (0, y), (SCREEN_WIDTH, y))

        # Time in theme accent
        time_str = now.strftime("%H:%M")
        sec_str = now.strftime(":%S")
        fonts = get_fonts()
        time_surf = fonts["clock"].render(time_str, True, a1)
        tr = time_surf.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 30))
        # Glow
        glow = fonts["clock"].render(time_str, True, a1)
        glow.set_alpha(30)
        self.screen.blit(glow, (tr.x - 3, tr.y - 2))
        self.screen.blit(glow, (tr.x + 3, tr.y + 2))
        self.screen.blit(time_surf, tr)
        draw_text(self.screen, sec_str, (tr.right + 5, tr.y + 30),
                  font_key="big", color=a1_dim)

        # Date
        date_str = now.strftime("%A %d %B %Y").upper()
        draw_text(self.screen, date_str, (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 50),
                  font_key="clock_date", color=GRAY, anchor="center")

        # Player status line
        player = self.get_player_summary()
        draw_text(self.screen, f"@{player['handle']}  //  [ {player['rank_name']} ]  //  STREAK: {player['streak']}j  //  XP: {player['total_xp']}",
                  (SCREEN_WIDTH // 2, SCREEN_HEIGHT - 40),
                  font_key="small", color=a1_dim, anchor="center")

        # Pending missions warning
        missions = self.get_today_missions()
        pending = sum(1 for m in missions if not m.get("_completed"))
        if pending > 0:
            pulse = int(180 + 75 * math.sin(t * 3))
            r2, g2, b2 = a3
            color = (min(255, int(r2 * pulse / 255)), min(255, int(g2 * pulse / 255)), min(255, int(b2 * pulse / 255)))
            draw_text(self.screen, f"!! {pending} MISSION{'S' if pending > 1 else ''} EN ATTENTE !!",
                      (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 90),
                      font_key="body_bold", color=color, anchor="center")

        draw_scanlines(self.screen, alpha=8)

    # ── Boot Screen ─────────────────────────────────────

    def _draw_boot_screen(self):
        elapsed = time.time() - self.boot_start
        if elapsed > 3.5:
            self.boot_animation = False
            sounds.play("boot", 0.4)
            return

        lines = [
            (0.0, "BIOS v2.077 ... OK", CYAN_DIM),
            (0.3, "NEURAL LINK ... ESTABLISHED", CYAN_DIM),
            (0.6, "LOADING MISSION DATABASE ...", CYAN_DIM),
            (0.9, "SOUND MODULE ... ONLINE", CYAN_DIM),
            (1.2, "ICE COUNTERMEASURES ... ACTIVE", CYAN_DIM),
            (1.5, "ACHIEVEMENT ENGINE ... LOADED", CYAN_DIM),
            (1.8, "CREDIT SYSTEM ... SYNCED", CYAN_DIM),
            (2.1, "──────────────────────────────────────", CYAN_DIM),
            (2.4, "  NETRUNNER // MISSION CTRL v2.0", CYAN),
            (2.7, "  SYSTEME OPERATIONNEL", MAGENTA),
            (3.0, "  [ TOUCHER POUR CONTINUER ]", YELLOW),
        ]
        y = 50
        for delay, text, color in lines:
            if elapsed >= delay:
                if "v2.0" in text:
                    draw_glitch_text(self.screen, text, (80, y), font_key="title", color=color)
                else:
                    draw_text(self.screen, text, (80, y), font_key="small", color=color)
            y += 24
        if int(elapsed * 3) % 2:
            draw_text(self.screen, "_", (80, y), font_key="small", color=CYAN)
        draw_scanlines(self.screen, alpha=20)

    # ── Rank-Up Animation ───────────────────────────────

    def _draw_rank_up(self):
        elapsed = time.time() - self.rank_up_start
        if elapsed > 4.0:
            self.rank_up_active = False
            return

        # Dramatic background
        for i in range(20):
            angle = (elapsed * 2 + i * 0.3) % (2 * math.pi)
            length = 100 + 200 * (elapsed / 4.0)
            cx, cy = SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2
            x1 = cx + int(math.cos(angle) * 50)
            y1 = cy + int(math.sin(angle) * 50)
            x2 = cx + int(math.cos(angle) * length)
            y2 = cy + int(math.sin(angle) * length)
            alpha = max(10, int(60 * (1 - elapsed / 4)))
            color = CYAN if i % 2 == 0 else MAGENTA
            pygame.draw.line(self.screen, color, (x1, y1), (x2, y2), 2)

        # Glitch bars
        if elapsed < 2:
            for _ in range(3):
                gy = random.randint(0, SCREEN_HEIGHT)
                gw = random.randint(100, SCREEN_WIDTH)
                gx = random.randint(0, SCREEN_WIDTH - gw)
                pygame.draw.rect(self.screen, CYAN_DIM, (gx, gy, gw, 3))

        # Text
        if elapsed > 0.5:
            draw_text(self.screen, ">> RANG SUPERIEUR ATTEINT <<",
                      (SCREEN_WIDTH // 2, 180), font_key="header", color=YELLOW, anchor="center")

        if elapsed > 1.0:
            draw_glitch_text(self.screen, self.rank_up_name,
                             (SCREEN_WIDTH // 2 - len(self.rank_up_name) * 12, 230),
                             font_key="huge", color=MAGENTA)

        if elapsed > 2.0:
            draw_text(self.screen, "[ TOUCHER POUR CONTINUER ]",
                      (SCREEN_WIDTH // 2, 400), font_key="body", color=GRAY, anchor="center")

        draw_scanlines(self.screen, alpha=20)

    # ── Achievement Popup ───────────────────────────────

    def _draw_achievement_popup(self):
        if not self.achievement_queue:
            return
        ach_id = self.achievement_queue[0]
        ach = ACHIEVEMENTS.get(ach_id, {})

        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 120))
        self.screen.blit(overlay, (0, 0))

        dw, dh = 450, 140
        dx = (SCREEN_WIDTH - dw) // 2
        dy = (SCREEN_HEIGHT - dh) // 2
        draw_panel(self.screen, (dx, dy, dw, dh), border_color=YELLOW, glow=True, fill=DARK_BG)

        draw_text(self.screen, ">> ACHIEVEMENT UNLOCKED <<",
                  (SCREEN_WIDTH // 2, dy + 12), font_key="body_bold", color=YELLOW, anchor="center")
        draw_text(self.screen, f"[ {ach.get('icon', '!')} ] {ach.get('name', ach_id)}",
                  (SCREEN_WIDTH // 2, dy + 40), font_key="header", color=CYAN, anchor="center")
        draw_text(self.screen, ach.get("desc", ""),
                  (SCREEN_WIDTH // 2, dy + 72), font_key="body", color=WHITE, anchor="center")
        xp = ach.get("xp", 0)
        if xp > 0:
            draw_text(self.screen, f"+{xp} XP BONUS",
                      (SCREEN_WIDTH // 2, dy + 98), font_key="body_bold", color=YELLOW, anchor="center")
        draw_text(self.screen, "[ TOUCHER ]",
                  (SCREEN_WIDTH // 2, dy + dh - 18), font_key="tiny", color=GRAY, anchor="center")

    # ── Profile Selection ─────────────────────────────────

    def _draw_profile_screen(self):
        t = time.time()
        # Background grid
        for x in range(0, SCREEN_WIDTH, 40):
            alpha = int(15 + 5 * math.sin(t * 0.5 + x * 0.1))
            pygame.draw.line(self.screen, (0, alpha, alpha), (x, 0), (x, SCREEN_HEIGHT))

        draw_text(self.screen, APP_TITLE, (SCREEN_WIDTH // 2, 30),
                  font_key="title", color=CYAN, anchor="center")
        draw_text(self.screen, "MISSION CTRL", (SCREEN_WIDTH // 2, 65),
                  font_key="body", color=GRAY, anchor="center")

        if self.creating_profile:
            self._draw_create_profile()
            draw_scanlines(self.screen, alpha=12)
            return

        draw_text(self.screen, "QUI JOUE?", (SCREEN_WIDTH // 2, 100),
                  font_key="header", color=YELLOW, anchor="center")

        # Player cards
        self._profile_rects = []
        self._profile_delete_rects = []
        profiles = self.profiles

        if not profiles:
            draw_text(self.screen, "Aucun joueur — cree un profil!",
                      (SCREEN_WIDTH // 2, 200), font_key="body", color=GRAY, anchor="center")
        else:
            cols = min(len(profiles), 4)
            card_w = min(180, (SCREEN_WIDTH - 40 - max(cols - 1, 0) * 15) // max(cols, 1))
            card_h = 180
            total_w = cols * card_w + max(cols - 1, 0) * 15
            start_x = (SCREEN_WIDTH - total_w) // 2
            start_y = 140

            for i, p in enumerate(profiles):
                row = i // 4
                col = i % 4
                cx = start_x + col * (card_w + 15)
                cy = start_y + row * (card_h + 15)
                r = pygame.Rect(cx, cy, card_w, card_h)

                color = PROFILE_COLORS[p.get("color_idx", 0) % len(PROFILE_COLORS)]
                draw_panel(self.screen, r, border_color=color, glow=True)

                # Delete button (small X top-right)
                del_r = pygame.Rect(r.right - 24, r.y + 4, 20, 20)
                pygame.draw.rect(self.screen, (80, 0, 0), del_r)
                draw_text(self.screen, "X", del_r.center, font_key="small", color=RED, anchor="center")
                self._profile_delete_rects.append((p["id"], del_r))

                # Avatar circle with initial
                center_x = r.centerx
                avatar_y = cy + 45
                pygame.draw.circle(self.screen, color, (center_x, avatar_y), 30)
                pygame.draw.circle(self.screen, dim_color(color, 0.3), (center_x, avatar_y), 30, 2)
                initial = p["name"][0].upper() if p["name"] else "?"
                draw_text(self.screen, initial, (center_x, avatar_y),
                          font_key="header", color=DARK_BG, anchor="center")

                # Name
                draw_text(self.screen, p["name"].upper(), (center_x, cy + 85),
                          font_key="body_bold", color=WHITE, anchor="center")

                # Quick stats
                stats = self._get_profile_quick_stats(p)
                if stats:
                    draw_text(self.screen, f"XP: {stats['xp']}", (center_x, cy + 108),
                              font_key="small", color=color, anchor="center")
                    draw_text(self.screen, f"Serie: {stats['streak']}j", (center_x, cy + 125),
                              font_key="small", color=YELLOW, anchor="center")
                    draw_text(self.screen, stats["rank"], (center_x, cy + 142),
                              font_key="small", color=MAGENTA, anchor="center")

                self._profile_rects.append((p["id"], r))

        # Add new button
        if len(profiles) > 0:
            btn_y = 140 + ((len(profiles) - 1) // 4 + 1) * 195 + 10
        else:
            btn_y = 200

        if len(profiles) < 8:
            self._add_profile_btn = draw_button(
                self.screen, (SCREEN_WIDTH // 2 - 130, btn_y, 260, 42),
                "+ NOUVEAU JOUEUR", color=GREEN, font_key="body_bold")
        else:
            self._add_profile_btn = None

        draw_scanlines(self.screen, alpha=12)

    def _get_profile_quick_stats(self, profile):
        db_path = db.get_profile_db_path(profile["id"])
        if not db_path or not os.path.exists(db_path):
            return None
        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM player WHERE id = 1").fetchone()
            conn.close()
            if row:
                xp = row["total_xp"]
                rank = ge.get_rank(xp)
                return {
                    "xp": xp,
                    "streak": row["current_streak"],
                    "rank": rank[1],
                }
        except Exception:
            pass
        return None

    def _draw_create_profile(self):
        y = 120
        draw_text(self.screen, "CREER UN PROFIL", (SCREEN_WIDTH // 2, y),
                  font_key="header", color=GREEN, anchor="center")
        y += 45

        # Name input
        draw_text(self.screen, "NOM:", (SCREEN_WIDTH // 2 - 200, y),
                  font_key="body_bold", color=CYAN)
        y += 25
        name_r = pygame.Rect(SCREEN_WIDTH // 2 - 200, y, 400, 38)
        pygame.draw.rect(self.screen, DARK_SURFACE, name_r)
        pygame.draw.rect(self.screen, CYAN, name_r, 2)
        display_name = self.new_profile_name or "Entrer un nom..."
        nc = WHITE if self.new_profile_name else DARK_GRAY
        draw_text(self.screen, display_name, (name_r.x + 12, name_r.y + 9),
                  font_key="body_bold", color=nc)
        # Blinking cursor
        if int(time.time() * 2) % 2 and self.new_profile_name:
            tw = len(self.new_profile_name) * 10 + 12
            pygame.draw.rect(self.screen, CYAN, (name_r.x + tw, name_r.y + 8, 2, 22))
        self._profile_name_rect = name_r
        y += 55

        # Color selection
        draw_text(self.screen, "COULEUR:", (SCREEN_WIDTH // 2 - 200, y),
                  font_key="body_bold", color=MAGENTA)
        y += 28
        self._profile_color_rects = []
        for i, color in enumerate(PROFILE_COLORS):
            cx = SCREEN_WIDTH // 2 - 180 + i * 50
            cr = pygame.Rect(cx, y, 40, 40)
            pygame.draw.circle(self.screen, color, cr.center, 18)
            if i == self.new_profile_color:
                pygame.draw.circle(self.screen, WHITE, cr.center, 21, 2)
            self._profile_color_rects.append((i, cr))
        y += 60

        # Preview
        color = PROFILE_COLORS[self.new_profile_color]
        preview_name = self.new_profile_name.upper() or "JOUEUR"
        pygame.draw.circle(self.screen, color, (SCREEN_WIDTH // 2, y + 20), 25)
        initial = preview_name[0] if preview_name else "?"
        draw_text(self.screen, initial, (SCREEN_WIDTH // 2, y + 20),
                  font_key="header", color=DARK_BG, anchor="center")
        draw_text(self.screen, preview_name, (SCREEN_WIDTH // 2, y + 55),
                  font_key="body_bold", color=WHITE, anchor="center")
        y += 90

        # Buttons
        can_create = len(self.new_profile_name.strip()) >= 1
        self._create_btn = draw_button(
            self.screen, (SCREEN_WIDTH // 2 - 205, y, 200, 40),
            "CREER", color=GREEN if can_create else DARK_GRAY,
            active=can_create, font_key="body_bold")
        self._cancel_create_btn = draw_button(
            self.screen, (SCREEN_WIDTH // 2 + 5, y, 200, 40),
            "ANNULER", color=RED, font_key="body_bold") if self.profiles else None

        # Virtual keyboard hint
        draw_text(self.screen, "Utilise le clavier USB pour taper le nom",
                  (SCREEN_WIDTH // 2, y + 55), font_key="small", color=GRAY, anchor="center")

    def _handle_profile_touch(self, pos):
        # Virtual keyboard active (for profile name)
        if self.keyboard.visible:
            if self.keyboard.handle_touch(pos):
                return
            return

        if self.creating_profile:
            # Color selection
            if hasattr(self, "_profile_color_rects"):
                for i, cr in self._profile_color_rects:
                    if cr.collidepoint(pos):
                        self.new_profile_color = i
                        sounds.play("click", 0.2)
                        return
            # Create button
            if hasattr(self, "_create_btn") and self._create_btn and self._create_btn.collidepoint(pos):
                if self.new_profile_name.strip():
                    self._create_profile_action()
                return
            # Cancel
            if hasattr(self, "_cancel_create_btn") and self._cancel_create_btn and self._cancel_create_btn.collidepoint(pos):
                self.creating_profile = False
                return
            # Name field — show virtual keyboard
            if hasattr(self, "_profile_name_rect") and self._profile_name_rect.collidepoint(pos):
                self.keyboard.show(self.new_profile_name, self._on_profile_name_done)
                return
            return

        # Delete profile
        if hasattr(self, "_profile_delete_rects"):
            for pid, dr in self._profile_delete_rects:
                if dr.collidepoint(pos):
                    # Don't delete the currently active profile while in it
                    pname = ""
                    for p in self.profiles:
                        if p["id"] == pid:
                            pname = p["name"]
                    self.confirm_dialog = {
                        "message": f"SUPPRIMER {pname.upper()} ?",
                        "callback": lambda p=pid: self._delete_profile_action(p),
                    }
                    return

        # Profile selection
        if hasattr(self, "_profile_rects"):
            for pid, r in self._profile_rects:
                if r.collidepoint(pos):
                    self._select_profile(pid)
                    self.profile_screen = False
                    self.boot_animation = True
                    self.boot_start = time.time()
                    sounds.play("boot", 0.5)
                    return

        # Add new button
        if hasattr(self, "_add_profile_btn") and self._add_profile_btn and self._add_profile_btn.collidepoint(pos):
            self.creating_profile = True
            self.new_profile_name = ""
            self.new_profile_color = len(self.profiles) % len(PROFILE_COLORS)
            sounds.play("click", 0.3)

    def _on_profile_name_done(self, text):
        self.new_profile_name = text
        # If name is valid, auto-focus stays on create screen
        if text.strip():
            pass  # User can now tap "CREER"

    def _on_profile_name_cancel(self):
        pass  # Keep whatever was typed

    def _create_profile_action(self):
        name = self.new_profile_name.strip()
        if not name:
            return
        profile = db.create_profile(name, self.new_profile_color)
        self._select_profile(profile["id"])
        self.profile_screen = False
        self.creating_profile = False
        self.boot_animation = True
        self.boot_start = time.time()
        sounds.play("rank_up", 0.6)

    def _delete_profile_action(self, pid):
        db.delete_profile(pid)
        self.profiles = db.get_all_profiles()
        self.confirm_dialog = None
        sounds.play("error", 0.3)
        # If we deleted the active profile, go back to selection
        if pid == self.active_profile:
            self.active_profile = None
            if self.profiles:
                self._select_profile(self.profiles[0]["id"])
            else:
                self.creating_profile = True

    # ── Family Leaderboard ───────────────────────────────

    def _draw_family_leaderboard(self, y):
        draw_text(self.screen, "CLASSEMENT FAMILIAL", (15, y), font_key="header", color=YELLOW)
        y += 30

        # Explanation
        draw_text(self.screen, "Base sur le taux de completion (% de TES missions faites)",
                  (15, y), font_key="small", color=GRAY)
        y += 25

        board = db.get_family_leaderboard()
        if not board:
            draw_text(self.screen, "Aucune donnee disponible",
                      (SCREEN_WIDTH // 2, y + 40), font_key="body", color=GRAY, anchor="center")
            return

        # Header row
        draw_text(self.screen, "JOUEUR", (15, y), font_key="small_bold", color=CYAN)
        draw_text(self.screen, "AUJOURD'HUI", (340, y), font_key="small_bold", color=GREEN)
        draw_text(self.screen, "SEMAINE", (510, y), font_key="small_bold", color=MAGENTA)
        draw_text(self.screen, "SERIE", (650, y), font_key="small_bold", color=YELLOW)
        draw_text(self.screen, "XP", (750, y), font_key="small_bold", color=CYAN)
        y += 25

        content_area = pygame.Rect(0, y, SCREEN_WIDTH, CONTENT_HEIGHT - (y - CONTENT_Y))
        clip = self.screen.get_clip()
        self.screen.set_clip(content_area)

        item_h = 50
        self.max_scroll = max(0, len(board) * item_h - content_area.height + 10)

        for i, entry in enumerate(board):
            ey = y + i * item_h - self.scroll_offset
            if ey < y - item_h or ey > CONTENT_Y + CONTENT_HEIGHT:
                continue

            color = PROFILE_COLORS[entry.get("color_idx", 0) % len(PROFILE_COLORS)]
            r = pygame.Rect(15, ey, SCREEN_WIDTH - 30, item_h - 4)

            # Only the active player gets a highlighted border
            is_active = entry["id"] == self.active_profile
            if is_active:
                draw_panel(self.screen, r, border_color=color, glow=True, fill=(15, 25, 20))
            else:
                draw_panel(self.screen, r, border_color=DARK_GRAY)

            # Rank medal
            medal = {0: "1er", 1: "2e", 2: "3e"}.get(i, f"{i+1}e")
            medal_c = YELLOW if i == 0 else GRAY if i == 1 else ORANGE if i == 2 else DARK_GRAY
            draw_text(self.screen, medal, (r.x + 8, ey + 6), font_key="body_bold", color=medal_c)

            # Avatar
            pygame.draw.circle(self.screen, color, (r.x + 65, ey + item_h // 2 - 2), 14)
            initial = entry["name"][0].upper()
            draw_text(self.screen, initial, (r.x + 65, ey + item_h // 2 - 2),
                      font_key="small_bold", color=DARK_BG, anchor="center")

            # Name
            draw_text(self.screen, entry["name"].upper(), (r.x + 88, ey + 6),
                      font_key="body_bold", color=WHITE)
            draw_text(self.screen, f"{entry['today_done']}/{entry['today_total']} missions",
                      (r.x + 88, ey + 26), font_key="small", color=GRAY)

            # Today rate
            rate = entry["today_rate"]
            rate_c = GREEN if rate >= 80 else YELLOW if rate >= 50 else RED
            draw_text(self.screen, f"{rate:.0f}%", (380, ey + 12),
                      font_key="header", color=rate_c)

            # Week rate
            wrate = entry["week_rate"]
            wrate_c = GREEN if wrate >= 70 else YELLOW if wrate >= 40 else GRAY
            draw_text(self.screen, f"{wrate:.0f}%", (530, ey + 12),
                      font_key="body_bold", color=wrate_c)

            # Streak
            draw_text(self.screen, f"{entry['streak']}j", (660, ey + 12),
                      font_key="body_bold", color=YELLOW)

            # XP
            draw_text(self.screen, f"{entry['total_xp']}", (750, ey + 12),
                      font_key="small", color=CYAN)

        self.screen.set_clip(clip)

        # Switch profile button at bottom
        btn_y = CONTENT_Y + CONTENT_HEIGHT - 40
        self._switch_profile_btn = draw_button(
            self.screen, (SCREEN_WIDTH // 2 - 150, btn_y, 300, 36),
            "CHANGER DE JOUEUR", color=MAGENTA, font_key="body_bold")

    # ── Dashboard ───────────────────────────────────────

    def _draw_dashboard(self, player):
        y = CONTENT_Y + 5
        missions = self.get_today_missions()

        draw_glitch_text(self.screen, "MISSIONS DU JOUR", (15, y), font_key="header", color=CYAN)
        pending = sum(1 for m in missions if not m.get("_completed"))
        total = len(missions)
        status_color = GREEN if pending == 0 and total > 0 else YELLOW if pending > 0 else GRAY
        draw_text(self.screen, f"{total - pending}/{total} COMPLETEES",
                  (SCREEN_WIDTH - 15, y + 3), font_key="small_bold", color=status_color, anchor="topright")
        y += 35

        progress = (total - pending) / total if total > 0 else 0
        draw_progress_bar(self.screen, (15, y, SCREEN_WIDTH - 30, 10), progress,
                          color=GREEN if progress >= 1.0 else CYAN)
        y += 16

        # Seasonal event + Daily challenge bar (compact, side by side)
        season = player.get("season")
        challenge, ch_done = ge.get_todays_challenge()

        # Left: seasonal event
        if season:
            sp_w = SCREEN_WIDTH // 2 - 20
            sp_r = pygame.Rect(15, y, sp_w, 28)
            draw_panel(self.screen, sp_r, border_color=MAGENTA_DIM, fill=DARK_SURFACE)
            draw_text(self.screen, f"{season['name']}: {season['desc']}",
                      (sp_r.x + 8, y + 6), font_key="small", color=MAGENTA, max_width=sp_w - 16)

        # Right: daily challenge
        ch_w = SCREEN_WIDTH // 2 - 20
        ch_x = SCREEN_WIDTH // 2 + 5
        ch_r = pygame.Rect(ch_x, y, ch_w, 28)
        ch_color = GREEN if ch_done else YELLOW
        draw_panel(self.screen, ch_r, border_color=ch_color if not ch_done else GREEN_DIM,
                   fill=(15, 25, 20) if ch_done else DARK_SURFACE)
        ch_text = f"DEFI: {challenge['desc']}"
        if ch_done:
            ch_text = "DEFI COMPLETE!"
        draw_text(self.screen, ch_text, (ch_r.x + 8, y + 6),
                  font_key="small", color=ch_color, max_width=ch_w - 16)
        self._challenge_rect = ch_r if not ch_done else None
        y += 34

        if not missions:
            draw_panel(self.screen, (15, y, SCREEN_WIDTH - 30, 80), border_color=DARK_GRAY)
            draw_text(self.screen, "AUCUNE MISSION ACTIVE AUJOURD'HUI",
                      (SCREEN_WIDTH // 2, y + 25), font_key="body", color=GRAY, anchor="center")
            draw_text(self.screen, "Ajoute des missions via l'onglet NOUVEAU",
                      (SCREEN_WIDTH // 2, y + 50), font_key="small", color=DARK_GRAY, anchor="center")
            self._mission_rects = []
            return

        self._mission_rects = []
        content_area = pygame.Rect(0, y, SCREEN_WIDTH, CONTENT_HEIGHT - (y - CONTENT_Y) - 25)
        clip = self.screen.get_clip()
        self.screen.set_clip(content_area)

        item_h = 65
        self.max_scroll = max(0, len(missions) * item_h - content_area.height + 10)

        for i, mission in enumerate(missions):
            my = y + i * item_h - self.scroll_offset
            if my < y - item_h or my > CONTENT_Y + CONTENT_HEIGHT:
                continue

            completed = mission.get("_completed", False)
            cat = CATEGORIES.get(mission.get("category", "none"), CATEGORIES["none"])
            stype = mission["schedule_type"]
            type_color = {"daily": CYAN, "weekly": MAGENTA, "monthly": YELLOW,
                          "one_time": GREEN, "long_term": RED}.get(stype, GRAY)

            border_color = GREEN_DIM if completed else type_color
            fill = (15, 25, 20) if completed else PANEL_BG
            panel_rect = pygame.Rect(15, my, SCREEN_WIDTH - 30, item_h - 4)
            draw_panel(self.screen, panel_rect, border_color=border_color, fill=fill,
                       glow=not completed)

            # Pulsing border for overdue (skip tracked long-term — they auto-complete)
            has_target = stype == "long_term" and mission.get("target_count")
            if not completed and not has_target:
                draw_pulsing_border(self.screen, panel_rect, RED, self.anim_time)

            # Category indicator
            pygame.draw.rect(self.screen, cat["color"], (panel_rect.x, panel_rect.y, 4, panel_rect.height))

            # Checkbox or progress indicator
            is_tracked_lt = stype == "long_term" and mission.get("_sub_target")
            if is_tracked_lt:
                # Show progress fraction instead of checkbox
                prog = mission.get("_sub_progress", 0)
                tgt = mission.get("_sub_target", 1)
                prog_color = YELLOW if prog < tgt else GREEN
                draw_text(self.screen, f"{prog}/{tgt}", (25, my + 14),
                          font_key="small_bold", color=prog_color)
                cb_rect = pygame.Rect(25, my + 12, 35, 20)
            else:
                cb_rect = draw_checkbox(self.screen, (25, my + 15), completed,
                                         color=GREEN if completed else CYAN)

            name_color = GREEN if completed else WHITE
            draw_text(self.screen, mission["name"], (65, my + 8),
                      font_key="body_bold", color=name_color, max_width=SCREEN_WIDTH - 200)

            badge = SCHEDULE_LABELS.get(stype, stype)
            cat_label = cat["label"]

            # Sub-mission indicator
            parent_id = mission.get("chain_parent_id")
            if parent_id:
                parent = db.get_mission_by_id(parent_id)
                pname = parent["name"][:15] if parent else "?"
                draw_text(self.screen, f"{badge}  {cat_label}  >> {pname}",
                          (65, my + 32), font_key="small", color=ORANGE)
            elif stype == "long_term" and mission.get("_sub_progress") is not None:
                prog = mission["_sub_progress"]
                tgt = mission["_sub_target"]
                draw_text(self.screen, f"{badge}  {cat_label}  [{prog}/{tgt}]",
                          (65, my + 32), font_key="small", color=YELLOW)
                # Mini progress bar
                bar_x = 65
                bar_y = my + 50
                bar_w = SCREEN_WIDTH - 160
                bar_h = 6
                pct = min(1.0, prog / tgt) if tgt > 0 else 0
                pygame.draw.rect(self.screen, DARK_GRAY, (bar_x, bar_y, bar_w, bar_h))
                if pct > 0:
                    pygame.draw.rect(self.screen, YELLOW, (bar_x, bar_y, int(bar_w * pct), bar_h))
            else:
                draw_text(self.screen, f"{badge}  {cat_label}",
                          (65, my + 32), font_key="small", color=type_color)

            xp = mission.get("xp_reward", 15)
            xp_color = YELLOW if not completed else GREEN_DIM
            draw_text(self.screen, f"+{xp} XP", (SCREEN_WIDTH - 80, my + 18),
                      font_key="small_bold", color=xp_color)

            self._mission_rects.append((mission, cb_rect, panel_rect))

        self.screen.set_clip(clip)

        quotes = [
            ">> Le code ne ment jamais.",
            ">> Chaque mission te rapproche du sommet.",
            ">> Les donnees sont le nouveau pouvoir.",
            ">> Hack ta productivite.",
            ">> Le reseau n'attend pas.",
            ">> Deviens le signal, pas le bruit.",
            ">> La persistence est le meilleur exploit.",
            ">> Compile tes habitudes, deploy tes reves.",
        ]
        qi = datetime.now().timetuple().tm_yday % len(quotes)
        draw_text(self.screen, quotes[qi],
                  (SCREEN_WIDTH // 2, CONTENT_Y + CONTENT_HEIGHT - 5),
                  font_key="tiny", color=CYAN_DIM, anchor="center")

    def _handle_dashboard_touch(self, pos):
        # Daily challenge
        if hasattr(self, "_challenge_rect") and self._challenge_rect and self._challenge_rect.collidepoint(pos):
            result = ge.complete_daily_challenge_action()
            if result:
                self.invalidate_cache()
                sounds.play("achievement", 0.6)
                self.xp_popups.append((f"DEFI! +{result['xp']} XP +{result['credits']}$",
                                       self._challenge_rect.center, time.time()))
                self._challenge_rect = None
                self.flash_alpha = 30
            return
        if not hasattr(self, "_mission_rects"):
            return
        for mission, cb_rect, panel_rect in self._mission_rects:
            if panel_rect.collidepoint(pos) and not mission.get("_completed"):
                # Block manual completion of long-term missions with sub-mission targets
                if mission["schedule_type"] == "long_term" and mission.get("target_count"):
                    return
                self._complete_mission(mission, panel_rect.center)
                return

    def _complete_mission(self, mission, center):
        result = ge.complete_mission_action(mission)
        self.invalidate_cache()
        sounds.play("complete", 0.5)

        text = f"+{result['xp_earned']} XP"
        if result["multiplier"] > 1.0:
            text += f" (x{result['multiplier']:.1f})"
        self.xp_popups.append((text, center, time.time()))

        cr = result.get("credits_earned", 0)
        if cr > 0:
            self.xp_popups.append((f"+{cr} $", (center[0], center[1] + 30), time.time()))

        self.flash_alpha = 40

        if result["ranked_up"]:
            self.rank_up_active = True
            self.rank_up_name = result["new_rank"][1]
            self.rank_up_start = time.time()
            sounds.play("rank_up", 0.7)
            db.add_journal_entry("rank_up", f"Rang {result['new_rank'][1]} atteint!")

        for ach_id in result.get("new_achievements", []):
            self.achievement_queue.append(ach_id)
            sounds.play("achievement", 0.6)
            ach = ACHIEVEMENTS.get(ach_id, {})
            db.add_journal_entry("achievement", f"Badge {ach.get('name', ach_id)} debloque!")

        # Log streak milestones
        player = self.get_player_summary()
        if player["streak"] in (3, 7, 14, 30, 60, 100):
            db.add_journal_entry("streak", f"Serie de {player['streak']} jours!")

        if self.raid_active:
            self.raid_missions_done += 1

        # Parent long-term mission auto-completed?
        pc = result.get("parent_completed")
        if pc:
            self.xp_popups.append((f"MISSION COMPLETE: {pc['name']}", (SCREEN_WIDTH // 2, 100), time.time()))
            self.xp_popups.append((f"+{pc['xp_earned']} XP", (SCREEN_WIDTH // 2, 130), time.time()))
            sounds.play("rank_up", 0.5)
            db.add_journal_entry("mission", f"Mission long terme terminee: {pc['name']}")

    # ── Missions List ───────────────────────────────────

    def _draw_missions(self, player):
        y = CONTENT_Y + 5
        filters = ["all"] + SCHEDULE_TYPES
        filter_labels = {"all": "TOUT", **SCHEDULE_LABELS}
        tab_w = (SCREEN_WIDTH - 20) // len(filters)
        self._filter_rects = []

        for i, f in enumerate(filters):
            tx = 10 + i * tab_w
            r = pygame.Rect(tx, y, tab_w - 2, 34)
            is_active = self.mission_filter == f
            color = CYAN if is_active else GRAY
            if is_active:
                pygame.draw.rect(self.screen, CYAN_DIM, r)
                pygame.draw.rect(self.screen, CYAN, r, 1)
            else:
                pygame.draw.rect(self.screen, DARK_SURFACE, r)
                pygame.draw.rect(self.screen, DARK_GRAY, r, 1)
            draw_text(self.screen, filter_labels.get(f, f), r.center,
                      font_key="tab", color=color, anchor="center")
            self._filter_rects.append((f, r))
        y += 42

        missions = db.get_all_missions() if self.mission_filter == "all" else db.get_missions_by_type(self.mission_filter)

        if not missions:
            draw_text(self.screen, "AUCUNE MISSION DANS CETTE CATEGORIE",
                      (SCREEN_WIDTH // 2, y + 60), font_key="body", color=GRAY, anchor="center")
            self._all_mission_rects = []
            return

        self._all_mission_rects = []
        content_area = pygame.Rect(0, y, SCREEN_WIDTH, CONTENT_HEIGHT - (y - CONTENT_Y))
        clip = self.screen.get_clip()
        self.screen.set_clip(content_area)

        item_h = 55
        self.max_scroll = max(0, len(missions) * item_h - content_area.height + 10)

        for i, mission in enumerate(missions):
            my = y + i * item_h - self.scroll_offset
            if my < y - item_h or my > CONTENT_Y + CONTENT_HEIGHT:
                continue

            stype = mission["schedule_type"]
            type_color = {"daily": CYAN, "weekly": MAGENTA, "monthly": YELLOW,
                          "one_time": GREEN, "long_term": RED}.get(stype, GRAY)
            cat = CATEGORIES.get(mission.get("category", "none"), CATEGORIES["none"])

            panel_rect = pygame.Rect(15, my, SCREEN_WIDTH - 30, item_h - 4)
            draw_panel(self.screen, panel_rect, border_color=type_color)
            pygame.draw.rect(self.screen, cat["color"], (panel_rect.x, panel_rect.y, 4, panel_rect.height))

            draw_text(self.screen, mission['name'], (30, my + 6),
                      font_key="body_bold", color=WHITE, max_width=SCREEN_WIDTH - 190)

            schedule_text = SCHEDULE_LABELS.get(stype, stype)
            data = json.loads(mission["schedule_data"]) if mission["schedule_data"] else {}
            if stype == "weekly" and "weekday" in data:
                schedule_text += f" — {WEEKDAYS[data['weekday']]}"
            elif stype == "monthly" and "month_day" in data:
                schedule_text += f" — Jour {data['month_day']}"

            # Sub-mission / parent indicators
            parent_id = mission.get("chain_parent_id")
            target = mission.get("target_count")
            if parent_id:
                parent = db.get_mission_by_id(parent_id)
                pname = parent["name"][:18] if parent else "?"
                draw_text(self.screen, schedule_text, (30, my + 28), font_key="tiny", color=type_color)
                draw_text(self.screen, f">> {pname}", (30 + len(schedule_text) * 7 + 10, my + 28),
                          font_key="tiny", color=ORANGE)
            elif stype == "long_term" and target and target > 0:
                progress = db.get_sub_completion_count(mission["id"])
                draw_text(self.screen, f"{schedule_text}  [{progress}/{target}]",
                          (30, my + 28), font_key="tiny", color=YELLOW)
            else:
                draw_text(self.screen, schedule_text, (30, my + 28), font_key="tiny", color=type_color)
                draw_text(self.screen, cat["label"], (30 + len(schedule_text) * 7 + 15, my + 28),
                          font_key="tiny", color=cat["color"])

            draw_text(self.screen, f"+{mission['xp_reward']} XP",
                      (SCREEN_WIDTH - 120, my + 8), font_key="body_bold", color=YELLOW)

            del_rect = pygame.Rect(SCREEN_WIDTH - 65, my + 8, 35, 35)
            pygame.draw.rect(self.screen, RED_DIM, del_rect)
            pygame.draw.rect(self.screen, RED, del_rect, 1)
            draw_text(self.screen, "X", del_rect.center, font_key="body_bold", color=RED, anchor="center")
            self._all_mission_rects.append((mission, panel_rect, del_rect))

        self.screen.set_clip(clip)

    def _handle_missions_touch(self, pos):
        if hasattr(self, "_filter_rects"):
            for f, r in self._filter_rects:
                if r.collidepoint(pos):
                    self.mission_filter = f
                    self.scroll_offset = 0
                    sounds.play("click", 0.2)
                    return
        if hasattr(self, "_all_mission_rects"):
            for mission, panel_rect, del_rect in self._all_mission_rects:
                if del_rect.collidepoint(pos):
                    self.confirm_dialog = {
                        "message": f"SUPPRIMER '{mission['name']}' ?",
                        "callback": lambda mid=mission["id"]: self._delete_mission(mid),
                    }
                    return

    def _delete_mission(self, mid):
        db.delete_mission(mid)
        self.invalidate_cache()

    # ── Add Mission ─────────────────────────────────────

    def _draw_add_mission(self):
        y = CONTENT_Y + 5
        draw_glitch_text(self.screen, "NOUVELLE MISSION", (15, y), font_key="header", color=MAGENTA)
        y += 35

        # Name
        draw_text(self.screen, "NOM:", (15, y), font_key="body_bold", color=CYAN)
        y += 18
        name_rect = pygame.Rect(15, y, SCREEN_WIDTH - 30, 34)
        pygame.draw.rect(self.screen, DARK_SURFACE, name_rect)
        pygame.draw.rect(self.screen, CYAN if self.editing_field == "name" else PANEL_BORDER, name_rect, 1)
        nt = self.new_mission["name"] or "Toucher pour entrer..."
        nc = WHITE if self.new_mission["name"] else DARK_GRAY
        draw_text(self.screen, nt, (name_rect.x + 8, name_rect.y + 8), font_key="body", color=nc, max_width=name_rect.width - 16)
        self._name_rect = name_rect
        y += 42

        # Schedule type
        draw_text(self.screen, "TYPE:", (15, y), font_key="body_bold", color=CYAN)
        y += 18
        self._schedule_rects = []
        btn_w = (SCREEN_WIDTH - 30 - 4 * 5) // 5
        for i, stype in enumerate(SCHEDULE_TYPES):
            bx = 15 + i * (btn_w + 5)
            r = pygame.Rect(bx, y, btn_w, 35)
            color = {"daily": CYAN, "weekly": MAGENTA, "monthly": YELLOW,
                     "one_time": GREEN, "long_term": RED}.get(stype, GRAY)
            draw_button(self.screen, r, SCHEDULE_LABELS[stype], color=color,
                        active=self.new_mission["schedule_type"] == stype, font_key="tab")
            self._schedule_rects.append((stype, r))
        y += 40

        # Schedule options
        stype = self.new_mission["schedule_type"]
        if stype == "weekly":
            draw_text(self.screen, "JOUR:", (15, y), font_key="body_bold", color=MAGENTA)
            y += 18
            self._weekday_rects = []
            dw = (SCREEN_WIDTH - 30 - 6 * 5) // 7
            for i, day in enumerate(WEEKDAYS):
                r = pygame.Rect(15 + i * (dw + 5), y, dw, 33)
                draw_button(self.screen, r, day, color=MAGENTA,
                            active=self.new_mission["weekday"] == i, font_key="tab")
                self._weekday_rects.append((i, r))
            y += 42
        elif stype == "monthly":
            draw_text(self.screen, f"JOUR DU MOIS: {self.new_mission['month_day']}", (15, y),
                      font_key="body_bold", color=YELLOW)
            y += 18
            self._month_minus = draw_button(self.screen, (15, y, 55, 30), "-", color=YELLOW, font_key="body_bold")
            draw_text(self.screen, str(self.new_mission["month_day"]), (90, y + 6), font_key="body_bold", color=WHITE)
            self._month_plus = draw_button(self.screen, (125, y, 55, 30), "+", color=YELLOW, font_key="body_bold")
            y += 42
        else:
            self._weekday_rects = []
            y += 2

        # Category - 2 rows, full labels
        draw_text(self.screen, "CATEGORIE:", (15, y), font_key="body_bold", color=PURPLE)
        y += 18
        self._cat_rects = []
        cats = list(CATEGORIES.keys())
        cols = 5
        cw = (SCREEN_WIDTH - 30 - (cols - 1) * 5) // cols
        for i, ck in enumerate(cats):
            cat = CATEGORIES[ck]
            row = i // cols
            col = i % cols
            rx = 15 + col * (cw + 5)
            ry = y + row * 33
            r = pygame.Rect(rx, ry, cw, 30)
            draw_button(self.screen, r, cat["label"], color=cat["color"],
                        active=self.new_mission["category"] == ck, font_key="tab")
            self._cat_rects.append((ck, r))
        num_rows = (len(cats) + cols - 1) // cols
        y += num_rows * 33 + 6

        # XP
        draw_text(self.screen, "XP:", (15, y), font_key="body_bold", color=YELLOW)
        y += 18
        xp_opts = [10, 15, 25, 40, 60, 100]
        self._xp_rects = []
        xw = (SCREEN_WIDTH - 30 - 5 * 5) // 6
        for i, xp in enumerate(xp_opts):
            r = pygame.Rect(15 + i * (xw + 5), y, xw, 33)
            draw_button(self.screen, r, str(xp), color=YELLOW,
                        active=self.new_mission["xp_reward"] == xp, font_key="small_bold")
            self._xp_rects.append((xp, r))
        y += 42

        # Sub-mission link (only for non-long_term missions)
        stype = self.new_mission["schedule_type"]
        if stype != "long_term":
            long_terms = db.get_long_term_missions()
            if long_terms:
                draw_text(self.screen, "SOUS-MISSION DE:", (15, y), font_key="body_bold", color=ORANGE)
                parent_id = self.new_mission.get("chain_parent_id")
                parent_name = "Aucune"
                if parent_id:
                    for lt in long_terms:
                        if lt["id"] == parent_id:
                            parent_name = lt["name"][:20]
                draw_text(self.screen, parent_name, (220, y + 2), font_key="small", color=ORANGE)
                self._chain_btn = draw_button(self.screen, (SCREEN_WIDTH - 180, y - 3, 160, 26),
                                               "CHOISIR", color=ORANGE, font_key="tab")
                y += 32
            else:
                self._chain_btn = None
        else:
            self._chain_btn = None
            # Target count for long-term missions
            draw_text(self.screen, "OBJECTIF (sous-missions):", (15, y), font_key="body_bold", color=ORANGE)
            target = self.new_mission.get("target_count", 0) or 0
            target_text = f"{target}" if target > 0 else "Manuel"
            draw_text(self.screen, target_text, (340, y + 2), font_key="body_bold", color=YELLOW)
            self._target_minus = draw_button(self.screen, (440, y - 2, 35, 28), "-", color=RED, font_key="body_bold")
            self._target_plus = draw_button(self.screen, (480, y - 2, 35, 28), "+", color=GREEN, font_key="body_bold")
            y += 32

        # Create button
        can_create = len(self.new_mission["name"].strip()) > 0
        create_color = GREEN if can_create else DARK_GRAY
        self._create_btn = draw_button(self.screen, (SCREEN_WIDTH // 2 - 150, y, 300, 42),
                                        ">> CREER LA MISSION <<", color=create_color,
                                        active=can_create, font_key="body_bold")

    def _handle_add_mission_touch(self, pos):
        if hasattr(self, "_name_rect") and self._name_rect.collidepoint(pos):
            self.editing_field = "name"
            self.keyboard.show(self.new_mission["name"],
                               callback=lambda t: self._set_field("name", t))
            return
        if hasattr(self, "_schedule_rects"):
            for stype, r in self._schedule_rects:
                if r.collidepoint(pos):
                    self.new_mission["schedule_type"] = stype
                    self.new_mission["xp_reward"] = XP_REWARDS.get(stype, 15)
                    sounds.play("click", 0.2)
                    return
        if hasattr(self, "_weekday_rects"):
            for d, r in self._weekday_rects:
                if r.collidepoint(pos):
                    self.new_mission["weekday"] = d
                    return
        if self.new_mission["schedule_type"] == "monthly":
            if hasattr(self, "_month_minus") and self._month_minus.collidepoint(pos):
                self.new_mission["month_day"] = max(1, self.new_mission["month_day"] - 1)
                return
            if hasattr(self, "_month_plus") and self._month_plus.collidepoint(pos):
                self.new_mission["month_day"] = min(28, self.new_mission["month_day"] + 1)
                return
        if hasattr(self, "_cat_rects"):
            for ck, r in self._cat_rects:
                if r.collidepoint(pos):
                    self.new_mission["category"] = ck
                    return
        if hasattr(self, "_xp_rects"):
            for xp, r in self._xp_rects:
                if r.collidepoint(pos):
                    self.new_mission["xp_reward"] = xp
                    return
        if hasattr(self, "_chain_btn") and self._chain_btn and self._chain_btn.collidepoint(pos):
            self._show_chain_picker()
            return
        # Target count buttons for long-term
        if self.new_mission["schedule_type"] == "long_term":
            if hasattr(self, "_target_minus") and self._target_minus.collidepoint(pos):
                cur = self.new_mission.get("target_count", 0) or 0
                self.new_mission["target_count"] = max(0, cur - 1)
                sounds.play("click", 0.2)
                return
            if hasattr(self, "_target_plus") and self._target_plus.collidepoint(pos):
                cur = self.new_mission.get("target_count", 0) or 0
                self.new_mission["target_count"] = cur + 1
                sounds.play("click", 0.2)
                return
        if hasattr(self, "_create_btn") and self._create_btn.collidepoint(pos):
            if self.new_mission["name"].strip():
                self._create_mission()

    def _set_field(self, field, text):
        self.new_mission[field] = text
        self.editing_field = None

    def _show_chain_picker(self):
        long_terms = db.get_long_term_missions()
        if not long_terms:
            return
        # Cycle through long-term missions as parent
        current = self.new_mission.get("chain_parent_id")
        ids = [None] + [m["id"] for m in long_terms]
        idx = 0
        if current in ids:
            idx = (ids.index(current) + 1) % len(ids)
        self.new_mission["chain_parent_id"] = ids[idx]
        sounds.play("click", 0.2)

    def _create_mission(self):
        nm = self.new_mission
        schedule_data = {}
        if nm["schedule_type"] == "weekly":
            schedule_data["weekday"] = nm["weekday"]
        elif nm["schedule_type"] == "monthly":
            schedule_data["month_day"] = nm["month_day"]

        target = nm.get("target_count", 0) or None
        if nm["schedule_type"] != "long_term":
            target = None  # Only long_term missions can have targets

        db.create_mission(
            name=nm["name"].strip(), description=nm.get("description", ""),
            schedule_type=nm["schedule_type"], schedule_data=schedule_data,
            xp_reward=nm["xp_reward"], category=nm["category"],
            chain_parent_id=nm.get("chain_parent_id"), chain_order=0,
            target_count=target,
        )
        self.new_mission = self._default_new_mission()
        self.invalidate_cache()
        self.flash_alpha = 30
        sounds.play("complete", 0.4)
        self.current_screen = "dashboard"

    # ── Focus Session (Raid) ───────────────────────────────

    def _draw_raid(self, player):
        y = CONTENT_Y + 5

        if self.raid_active:
            self._draw_raid_active(player, y)
            return

        if self.raid_selecting_mission:
            self._draw_raid_mission_select(y)
            return

        draw_glitch_text(self.screen, "FOCUS SESSION", (15, y), font_key="header", color=RED)
        draw_text(self.screen, "Choisis une mission, lance le chrono, reste concentre.",
                  (15, y + 30), font_key="small", color=GRAY)
        y += 60

        # Duration selection
        draw_text(self.screen, "DUREE DE LA SESSION:", (15, y), font_key="body_bold", color=CYAN)
        y += 25
        self._raid_btns = []
        for i, (mins, name, bonus_xp) in enumerate(RAID_DURATIONS):
            ry = y + i * 58
            r = pygame.Rect(50, ry, SCREEN_WIDTH - 100, 50)
            draw_panel(self.screen, r, border_color=RED, glow=True)

            draw_text(self.screen, name, (r.x + 15, ry + 5), font_key="header", color=RED)
            draw_text(self.screen, f"{mins} minutes de focus", (r.x + 15, ry + 28),
                      font_key="small", color=GRAY)
            draw_text(self.screen, f"+{bonus_xp} XP", (r.right - 15, ry + 14),
                      font_key="body_bold", color=YELLOW, anchor="topright")
            self._raid_btns.append((mins, name, bonus_xp, r))

        # Stats
        raids = player.get("raids_completed", 0)
        draw_text(self.screen, f"SESSIONS COMPLETEES: {raids}",
                  (SCREEN_WIDTH // 2, CONTENT_Y + CONTENT_HEIGHT - 10),
                  font_key="small", color=GRAY, anchor="center")

    def _draw_raid_mission_select(self, y):
        """Pick which mission to focus on."""
        draw_glitch_text(self.screen, "CHOISIR UNE MISSION", (15, y), font_key="header", color=YELLOW)
        draw_text(self.screen, f"Session: {self.raid_name} ({self.raid_duration} min)",
                  (15, y + 30), font_key="small", color=GRAY)
        y += 55

        # Option: focus libre (no specific mission)
        free_r = pygame.Rect(15, y, SCREEN_WIDTH - 30, 42)
        draw_panel(self.screen, free_r, border_color=CYAN, glow=True)
        draw_text(self.screen, "SESSION LIBRE — pas de mission specifique",
                  (free_r.x + 15, y + 11), font_key="body_bold", color=CYAN)
        self._raid_free_btn = free_r
        y += 52

        draw_text(self.screen, "OU CHOISIS UNE MISSION:", (15, y), font_key="body_bold", color=YELLOW)
        y += 22

        # List today's missions
        missions = self.get_today_missions()
        pending = [m for m in missions if not m.get("_completed")]
        all_missions = db.get_all_missions()
        # Also add non-due missions (long term, etc.)
        shown_ids = {m["id"] for m in pending}
        for m in all_missions:
            if m["id"] not in shown_ids and not m.get("archived"):
                pending.append(m)

        self._raid_mission_btns = []
        content_area = pygame.Rect(0, y, SCREEN_WIDTH, CONTENT_HEIGHT - (y - CONTENT_Y))
        clip = self.screen.get_clip()
        self.screen.set_clip(content_area)

        item_h = 45
        self.max_scroll = max(0, len(pending) * item_h - content_area.height + 10)

        for i, m in enumerate(pending):
            my = y + i * item_h - self.scroll_offset
            if my < y - item_h or my > CONTENT_Y + CONTENT_HEIGHT:
                continue
            cat = CATEGORIES.get(m.get("category", "none"), CATEGORIES["none"])
            r = pygame.Rect(15, my, SCREEN_WIDTH - 30, item_h - 4)
            draw_panel(self.screen, r, border_color=cat["color"])
            pygame.draw.rect(self.screen, cat["color"], (r.x, r.y, 4, r.height))
            draw_text(self.screen, m["name"], (30, my + 5), font_key="body_bold",
                      color=WHITE, max_width=SCREEN_WIDTH - 120)
            draw_text(self.screen, cat["label"], (30, my + 25), font_key="tiny", color=cat["color"])
            draw_text(self.screen, f"+{m['xp_reward']} XP", (r.right - 80, my + 12),
                      font_key="body_bold", color=YELLOW)
            self._raid_mission_btns.append((m, r))

        self.screen.set_clip(clip)

        if not pending:
            draw_text(self.screen, "Aucune mission disponible",
                      (SCREEN_WIDTH // 2, y + 40), font_key="body", color=GRAY, anchor="center")

    def _draw_raid_active(self, player, y):
        now = time.time()
        elapsed = now - self.raid_start_time
        total_secs = self.raid_duration * 60
        remaining = max(0, total_secs - elapsed)

        mins = int(remaining // 60)
        secs = int(remaining % 60)

        # Session name
        draw_glitch_text(self.screen, f"FOCUS: {self.raid_name}", (15, y),
                         font_key="header", color=RED)
        y += 42

        # Focused mission info
        if self.raid_focus_mission:
            fm = self.raid_focus_mission
            cat = CATEGORIES.get(fm.get("category", "none"), CATEGORIES["none"])
            focus_panel = pygame.Rect(50, y, SCREEN_WIDTH - 100, 38)
            draw_panel(self.screen, focus_panel, border_color=cat["color"], glow=True)
            pygame.draw.rect(self.screen, cat["color"], (focus_panel.x, focus_panel.y, 4, focus_panel.height))
            draw_text(self.screen, f"OBJECTIF: {fm['name']}", (focus_panel.x + 15, y + 9),
                      font_key="body_bold", color=WHITE, max_width=focus_panel.width - 30)
        else:
            draw_text(self.screen, "SESSION LIBRE — concentre-toi!",
                      (SCREEN_WIDTH // 2, y + 10), font_key="body", color=CYAN, anchor="center")
        y += 50

        # Big timer
        time_str = f"{mins:02d}:{secs:02d}"
        urgency_color = RED if remaining < 60 else YELLOW if remaining < 180 else CYAN
        draw_text(self.screen, time_str, (SCREEN_WIDTH // 2, y + 15),
                  font_key="huge", color=urgency_color, anchor="center")
        y += 80

        # Progress bar
        progress = elapsed / total_secs if total_secs > 0 else 0
        draw_progress_bar(self.screen, (50, y, SCREEN_WIDTH - 100, 14), progress,
                          color=urgency_color)
        y += 30

        # Stats during session
        draw_text(self.screen, f"MISSIONS FAITES: {self.raid_missions_done}",
                  (SCREEN_WIDTH // 2, y), font_key="body_bold", color=GREEN, anchor="center")
        y += 28

        draw_text(self.screen, f"BONUS A LA FIN: +{self.raid_bonus_xp} XP",
                  (SCREEN_WIDTH // 2, y), font_key="body", color=YELLOW, anchor="center")
        y += 20

        # Tip
        draw_text(self.screen, "Va sur ACCUEIL pour cocher tes missions pendant la session",
                  (SCREEN_WIDTH // 2, y + 5), font_key="tiny", color=DARK_GRAY, anchor="center")
        y += 30

        # Complete early + Abort
        btn_y = min(y, CONTENT_Y + CONTENT_HEIGHT - 50)
        self._raid_done_btn = draw_button(self.screen,
                                           (SCREEN_WIDTH // 2 - 210, btn_y, 200, 38),
                                           "TERMINER", color=GREEN, active=True, font_key="body_bold")
        self._raid_abort_btn = draw_button(self.screen,
                                            (SCREEN_WIDTH // 2 + 10, btn_y, 200, 38),
                                            "ABANDONNER", color=RED, font_key="body_bold")

        # Pulse border when < 60s
        if remaining < 60:
            pulse = int(20 * math.sin(now * 6))
            bs = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            pygame.draw.rect(bs, (*RED[:3], 30 + pulse), (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), 4)
            self.screen.blit(bs, (0, 0))

    def _handle_raid_touch(self, pos):
        if self.raid_active:
            if hasattr(self, "_raid_done_btn") and self._raid_done_btn.collidepoint(pos):
                self._end_raid(completed=True)
                return
            if hasattr(self, "_raid_abort_btn") and self._raid_abort_btn.collidepoint(pos):
                self.confirm_dialog = {
                    "message": "ABANDONNER LA SESSION ?",
                    "callback": lambda: self._end_raid(completed=False),
                }
            return

        if self.raid_selecting_mission:
            # Free session button
            if hasattr(self, "_raid_free_btn") and self._raid_free_btn.collidepoint(pos):
                self.raid_focus_mission = None
                self._start_raid_session()
                return
            # Mission buttons
            if hasattr(self, "_raid_mission_btns"):
                for m, r in self._raid_mission_btns:
                    if r.collidepoint(pos):
                        self.raid_focus_mission = m
                        self._start_raid_session()
                        return
            return

        # Duration selection
        if hasattr(self, "_raid_btns"):
            for mins, name, bonus_xp, r in self._raid_btns:
                if r.collidepoint(pos):
                    self.raid_duration = mins
                    self.raid_name = name
                    self.raid_bonus_xp = bonus_xp
                    self.raid_selecting_mission = True
                    self.scroll_offset = 0
                    sounds.play("click", 0.3)
                    return

    def _start_raid_session(self):
        self.raid_selecting_mission = False
        self.raid_active = True
        self.raid_start_time = time.time()
        self.raid_missions_done = 0
        self.raid_paused = False
        sounds.play("raid_start", 0.6)

    def _end_raid(self, completed=False):
        self.raid_active = False
        self.raid_selecting_mission = False
        if completed:
            xp = self.raid_bonus_xp
            # Extra XP if focused mission was completed during session
            if self.raid_focus_mission and self.raid_missions_done > 0:
                xp = int(xp * 1.5)
            if self.raid_missions_done > 0 or self.raid_focus_mission is None:
                db.add_xp(xp)
                db.add_credits(xp // 2)
                db.increment_raids()
                self.invalidate_cache()
                sounds.play("raid_end", 0.7)
                self.xp_popups.append((f"SESSION TERMINEE! +{xp} XP",
                                       (SCREEN_WIDTH // 2, 300), time.time()))
                ge.check_achievements()
                fname = self.raid_focus_mission["name"] if self.raid_focus_mission else "libre"
                db.add_journal_entry("focus", f"Session {self.raid_name} ({fname}) +{xp} XP")
            else:
                # Focused mission not completed but session done — partial credit
                partial = self.raid_bonus_xp // 3
                db.add_xp(partial)
                db.increment_raids()
                self.invalidate_cache()
                sounds.play("complete", 0.5)
                self.xp_popups.append((f"SESSION OK — +{partial} XP (partiel)",
                                       (SCREEN_WIDTH // 2, 300), time.time()))
                ge.check_achievements()
        else:
            sounds.play("error", 0.3)
        self.raid_focus_mission = None

    # ── Stats Screen ────────────────────────────────────

    def _draw_stats(self, player):
        y = CONTENT_Y + 5

        # Sub-nav
        sub_tabs = [("stats", "STATS"), ("family", "FAMILLE"), ("shop", "BOUTIQUE"), ("ach", "BADGES"), ("journal", "JOURNAL"), ("tools", "OUTILS")]
        tw = (SCREEN_WIDTH - 20) // len(sub_tabs)
        self._sub_tabs = []
        current_sub = "family" if getattr(self, "_show_family", False) else "shop" if self.show_shop else "ach" if self.show_achievements else "journal" if getattr(self, "_show_journal", False) else "tools" if getattr(self, "_show_tools", False) else "stats"
        for i, (key, label) in enumerate(sub_tabs):
            r = pygame.Rect(10 + i * tw, y, tw - 2, 32)
            active = current_sub == key
            c = CYAN if active else GRAY
            if active:
                pygame.draw.rect(self.screen, CYAN_DIM, r)
            else:
                pygame.draw.rect(self.screen, DARK_SURFACE, r)
            pygame.draw.rect(self.screen, c, r, 1)
            draw_text(self.screen, label, r.center, font_key="tab", color=c, anchor="center")
            self._sub_tabs.append((key, r))
        y += 40

        if self.show_shop:
            self._draw_shop(player, y)
        elif getattr(self, "_show_family", False):
            self._draw_family_leaderboard(y)
        elif self.show_achievements:
            self._draw_achievements_list(y)
        elif getattr(self, "_show_journal", False):
            self._draw_journal(y)
        elif getattr(self, "_show_tools", False):
            self._draw_tools(player, y)
        else:
            self._draw_stats_main(player, y)

    def _draw_stats_main(self, player, y):
        # Rank card
        rp = pygame.Rect(15, y, SCREEN_WIDTH // 2 - 25, 110)
        draw_panel(self.screen, rp, border_color=MAGENTA, glow=True)
        draw_text(self.screen, "RANG", (rp.x + 12, y + 6), font_key="tiny", color=MAGENTA)
        draw_text(self.screen, player["rank_name"], (rp.x + 12, y + 22), font_key="header", color=MAGENTA)
        draw_text(self.screen, f"XP: {player['total_xp']}", (rp.x + 12, y + 50), font_key="body_bold", color=CYAN)
        nxt = player.get("next_rank_name")
        if nxt:
            draw_text(self.screen, f"Prochain: {nxt}", (rp.x + 12, y + 72), font_key="small", color=GRAY)
            draw_progress_bar(self.screen, (rp.x + 12, y + 92, rp.width - 24, 8), player["xp_progress"], color=MAGENTA)

        # Streak card
        sp = pygame.Rect(SCREEN_WIDTH // 2 + 10, y, SCREEN_WIDTH // 2 - 25, 110)
        draw_panel(self.screen, sp, border_color=YELLOW, glow=player["streak"] >= 3)
        draw_text(self.screen, "SERIE", (sp.x + 12, y + 6), font_key="tiny", color=YELLOW)
        sc = YELLOW if player["streak"] >= 7 else CYAN if player["streak"] >= 3 else WHITE
        draw_text(self.screen, f"{player['streak']} JOURS", (sp.x + 12, y + 22), font_key="header", color=sc)
        draw_text(self.screen, f"Meilleure: {player['best_streak']}j", (sp.x + 12, y + 50), font_key="body", color=GRAY)
        mult = player["multiplier"]
        draw_text(self.screen, f"Multi: x{mult:.1f}", (sp.x + 12, y + 72), font_key="body_bold",
                  color=YELLOW if mult > 1.0 else GRAY)
        nms = player.get("next_streak_milestone")
        if nms:
            draw_text(self.screen, f"Prochain bonus: {nms}j", (sp.x + 12, y + 92), font_key="small", color=DARK_GRAY)
        y += 120

        # Stat boxes
        stats = player["stats"]
        boxes = [
            ("AUJOURD'HUI", str(stats["today"]), CYAN),
            ("SEMAINE", str(stats["week"]), MAGENTA),
            ("MOIS", str(stats["month"]), YELLOW),
            ("TOTAL", str(stats["total"]), GREEN),
        ]
        bw = (SCREEN_WIDTH - 30 - 3 * 8) // 4
        for i, (label, value, color) in enumerate(boxes):
            bx = 15 + i * (bw + 8)
            br = pygame.Rect(bx, y, bw, 60)
            draw_panel(self.screen, br, border_color=color)
            draw_text(self.screen, label, (br.centerx, y + 6), font_key="tiny", color=color, anchor="center")
            draw_text(self.screen, value, (br.centerx, y + 26), font_key="big", color=WHITE, anchor="center")
        y += 70

        # Week graph
        draw_text(self.screen, "ACTIVITE (7 JOURS)", (15, y), font_key="body_bold", color=CYAN)
        y += 18
        wd = stats.get("week_data", [])
        if wd:
            gr = pygame.Rect(15, y, SCREEN_WIDTH - 30, 85)
            draw_panel(self.screen, gr, border_color=PANEL_BORDER)
            mx = max((d["count"] for d in wd), default=1) or 1
            bw2 = (gr.width - 40) // 7
            for i, dd in enumerate(wd):
                bx = gr.x + 20 + i * bw2
                cnt = dd["count"]
                bh = int((cnt / mx) * 50) if mx > 0 else 0
                bh = max(bh, 2)
                by = gr.y + gr.height - 22 - bh
                c = CYAN if cnt > 0 else DARK_GRAY
                pygame.draw.rect(self.screen, c, (bx + 5, by, bw2 - 10, bh))
                draw_text(self.screen, WEEKDAYS[dd["date"].weekday()],
                          (bx + bw2 // 2, gr.y + gr.height - 16), font_key="tiny", color=GRAY, anchor="center")
                if cnt > 0:
                    draw_text(self.screen, str(cnt), (bx + bw2 // 2, by - 12),
                              font_key="tiny", color=CYAN, anchor="center")

    def _draw_shop(self, player, y):
        credits = player.get("credits", 0)
        active_theme = player.get("active_theme", "default")
        owned_themes = json.loads(player.get("owned_themes", "[]") or "[]")
        draw_text(self.screen, f"CREDITS: ${credits}", (15, y),
                  font_key="header", color=YELLOW)
        y += 32

        self._shop_btns = []

        # Build item list: utilities + default theme + unlockable themes
        items = [
            ("streak_shield", "STREAK SHIELD", "Protege ta serie 1 jour", CYAN, 50, "util"),
            ("xp_boost_2x", "XP BOOST x2", "Double XP prochaine mission", GREEN, 75, "util"),
            ("theme_default", "THEME: DEFAUT", "Theme de base", CYAN, 0, "theme"),
        ]
        for theme_key, tdata in THEMES.items():
            if theme_key == "default":
                continue
            cost = tdata["cost"]
            color = tdata["accent1"]
            items.append((f"theme_{theme_key}", f"THEME: {tdata['label']}", "", color, cost, "theme"))

        content_area = pygame.Rect(0, y, SCREEN_WIDTH, CONTENT_HEIGHT - (y - CONTENT_Y))
        clip = self.screen.get_clip()
        self.screen.set_clip(content_area)

        item_h = 46
        self.max_scroll = max(0, len(items) * item_h - content_area.height + 10)

        for i, (key, name, desc, color, cost, itype) in enumerate(items):
            iy = y + i * item_h - self.scroll_offset
            if iy < y - item_h or iy > CONTENT_Y + CONTENT_HEIGHT:
                continue
            r = pygame.Rect(15, iy, SCREEN_WIDTH - 30, item_h - 4)
            is_theme = itype == "theme"
            theme_id = key.replace("theme_", "") if is_theme else ""
            is_equipped = is_theme and active_theme == theme_id
            is_owned = is_theme and (theme_id == "default" or theme_id in owned_themes)
            can_buy = not is_equipped and (is_owned or credits >= cost)

            if is_equipped:
                draw_panel(self.screen, r, border_color=color, glow=True, fill=(15, 25, 20))
            elif is_owned and is_theme:
                draw_panel(self.screen, r, border_color=color)
            else:
                draw_panel(self.screen, r, border_color=color if can_buy else DARK_GRAY)

            # Color preview swatch for themes
            if is_theme and theme_id != "default":
                tdata_item = THEMES.get(theme_id, {})
                if tdata_item:
                    sw_x = r.x + 8
                    for ci, ck in enumerate(["accent1", "accent2", "accent3"]):
                        sw_c = tdata_item.get(ck, GRAY)
                        pygame.draw.rect(self.screen, sw_c, (sw_x + ci * 18, iy + 6, 14, 14))
                    draw_text(self.screen, name, (sw_x + 60, iy + 5), font_key="body_bold",
                              color=color if can_buy or is_equipped else GRAY, max_width=r.width - 200)
            else:
                draw_text(self.screen, name, (r.x + 12, iy + 5), font_key="body_bold",
                          color=color if can_buy or is_equipped else GRAY)
            if desc:
                draw_text(self.screen, desc, (r.x + 12, iy + 26), font_key="small", color=GRAY)

            if is_equipped:
                draw_text(self.screen, "ACTIF", (r.right - 60, iy + 12),
                          font_key="small_bold", color=GREEN)
            elif is_owned and is_theme:
                # Owned but not active — show free activate button
                buy_r = draw_button(self.screen, (r.right - 100, iy + 7, 85, 28),
                                     "EQUIPER", color=GREEN, active=True, font_key="small_bold")
                self._shop_btns.append((key, buy_r, True))
            else:
                buy_r = draw_button(self.screen, (r.right - 100, iy + 7, 85, 28),
                                     f"${cost}", color=YELLOW if can_buy else DARK_GRAY,
                                     active=can_buy, font_key="small_bold")
                self._shop_btns.append((key, buy_r, can_buy))

        self.screen.set_clip(clip)

    def _draw_achievements_list(self, y):
        unlocked = db.get_unlocked_achievements()
        draw_text(self.screen, f"BADGES: {len(unlocked)}/{len(ACHIEVEMENTS)}", (15, y),
                  font_key="header", color=YELLOW)
        y += 32

        content_area = pygame.Rect(0, y, SCREEN_WIDTH, CONTENT_HEIGHT - (y - CONTENT_Y))
        clip = self.screen.get_clip()
        self.screen.set_clip(content_area)

        item_h = 42
        items = list(ACHIEVEMENTS.items())
        self.max_scroll = max(0, len(items) * item_h - content_area.height + 10)

        for i, (aid, ach) in enumerate(items):
            ay = y + i * item_h - self.scroll_offset
            if ay < y - item_h or ay > CONTENT_Y + CONTENT_HEIGHT:
                continue
            is_unlocked = aid in unlocked
            r = pygame.Rect(15, ay, SCREEN_WIDTH - 30, item_h - 4)
            bc = YELLOW if is_unlocked else DARK_GRAY
            draw_panel(self.screen, r, border_color=bc, fill=PANEL_BG if is_unlocked else DARK_SURFACE)
            icon = ach.get("icon", "?")
            name = ach.get("name", aid)
            desc = ach.get("desc", "")
            draw_text(self.screen, f"[{icon}] {name}", (r.x + 10, ay + 3),
                      font_key="body_bold", color=YELLOW if is_unlocked else DARK_GRAY)
            draw_text(self.screen, desc, (r.x + 10, ay + 22),
                      font_key="tiny", color=GRAY if is_unlocked else DARK_GRAY)
            if is_unlocked:
                draw_text(self.screen, "OK", (r.right - 35, ay + 10),
                          font_key="body_bold", color=GREEN)

        self.screen.set_clip(clip)

    def _draw_tools(self, player, y):
        draw_text(self.screen, "OUTILS SYSTEME", (15, y), font_key="header", color=CYAN)
        y += 35

        self._tool_btns = {}

        # Prestige
        prestige = player.get("prestige_level", 0)
        can_prestige = player.get("can_prestige", False)
        pr = pygame.Rect(15, y, SCREEN_WIDTH - 30, 65)
        draw_panel(self.screen, pr, border_color=MAGENTA if can_prestige else DARK_GRAY,
                   glow=can_prestige)
        from config import PRESTIGE_BONUSES
        plabel = PRESTIGE_BONUSES.get(prestige, {}).get("label", "---") if prestige > 0 else "---"
        draw_text(self.screen, f"PRESTIGE: NIVEAU {prestige}  [{plabel}]",
                  (pr.x + 12, y + 6), font_key="body_bold", color=MAGENTA)
        if can_prestige:
            draw_text(self.screen, "NEURAL_APEX atteint! Tu peux prestige pour un bonus XP permanent.",
                      (pr.x + 12, y + 28), font_key="small", color=WHITE)
            pbtn = draw_button(self.screen, (pr.right - 180, y + 28, 165, 28),
                               ">> PRESTIGE <<", color=MAGENTA, active=True, font_key="body_bold")
            self._tool_btns["prestige"] = pbtn
        else:
            draw_text(self.screen, "Atteins NEURAL_APEX (10000 XP) pour debloquer le Prestige.",
                      (pr.x + 12, y + 28), font_key="small", color=GRAY)
            next_bonus = PRESTIGE_BONUSES.get(prestige + 1, {})
            if next_bonus:
                draw_text(self.screen, f"Prochain bonus: {next_bonus.get('label', '')} — XP x{next_bonus.get('perm_xp_mult', 1.0)}",
                          (pr.x + 12, y + 46), font_key="small", color=CYAN_DIM)
        y += 75

        # Export CSV
        r = draw_button(self.screen, (15, y, SCREEN_WIDTH - 30, 40),
                         "EXPORTER CSV (stats completes)", color=CYAN, font_key="body_bold")
        self._tool_btns["csv"] = r
        y += 50

        # Backup now
        r = draw_button(self.screen, (15, y, SCREEN_WIDTH - 30, 40),
                         "BACKUP MAINTENANT", color=GREEN, font_key="body_bold")
        self._tool_btns["backup"] = r
        y += 50

        # Reset
        r = draw_button(self.screen, (15, y, (SCREEN_WIDTH - 40) // 2, 40),
                         ">> RESET TOTAL <<", color=RED, font_key="body_bold")
        self._tool_btns["reset"] = r

        # Shutdown
        r2 = draw_button(self.screen, ((SCREEN_WIDTH + 10) // 2, y, (SCREEN_WIDTH - 40) // 2, 40),
                          "ETEINDRE LE PI", color=ORANGE, font_key="body_bold")
        self._tool_btns["shutdown"] = r2
        y += 55

        created = player.get("created_at", "")
        if created:
            try:
                cd = datetime.fromisoformat(created).date()
                days = (date.today() - cd).days
                draw_text(self.screen, f"RUNNER ACTIF DEPUIS {days} JOURS",
                          (SCREEN_WIDTH // 2, y), font_key="small", color=CYAN_DIM, anchor="center")
            except (ValueError, TypeError):
                pass

    def _draw_journal(self, y):
        draw_text(self.screen, "JOURNAL DE BORD", (15, y), font_key="header", color=CYAN)
        y += 32

        entries = db.get_journal_entries(limit=40)
        if not entries:
            draw_text(self.screen, "Aucune entree — les evenements importants seront loggues ici.",
                      (SCREEN_WIDTH // 2, y + 40), font_key="body", color=GRAY, anchor="center")
            return

        content_area = pygame.Rect(0, y, SCREEN_WIDTH, CONTENT_HEIGHT - (y - CONTENT_Y))
        clip = self.screen.get_clip()
        self.screen.set_clip(content_area)

        item_h = 36
        self.max_scroll = max(0, len(entries) * item_h - content_area.height + 10)

        type_colors = {
            "rank_up": MAGENTA, "achievement": YELLOW, "prestige": RED,
            "challenge": GREEN, "streak": ORANGE, "focus": CYAN,
        }

        for i, entry in enumerate(entries):
            ey = y + i * item_h - self.scroll_offset
            if ey < y - item_h or ey > CONTENT_Y + CONTENT_HEIGHT:
                continue
            etype = entry.get("entry_type", "")
            color = type_colors.get(etype, GRAY)
            r = pygame.Rect(15, ey, SCREEN_WIDTH - 30, item_h - 3)
            draw_panel(self.screen, r, border_color=color, fill=DARK_SURFACE)
            try:
                dt = datetime.fromisoformat(entry["entry_date"])
                date_str = dt.strftime("%d/%m %H:%M")
            except (ValueError, TypeError):
                date_str = "???"
            draw_text(self.screen, date_str, (r.x + 8, ey + 4), font_key="small", color=color)
            draw_text(self.screen, entry.get("message", ""), (r.x + 110, ey + 4),
                      font_key="small", color=WHITE, max_width=r.width - 120)

        self.screen.set_clip(clip)

    def _handle_stats_touch(self, pos):
        # Sub-tabs
        if hasattr(self, "_sub_tabs"):
            for key, r in self._sub_tabs:
                if r.collidepoint(pos):
                    self.show_shop = (key == "shop")
                    self.show_achievements = (key == "ach")
                    self._show_tools = (key == "tools")
                    self._show_journal = (key == "journal")
                    self._show_family = (key == "family")
                    self.scroll_offset = 0
                    sounds.play("click", 0.2)
                    return

        # Family leaderboard - switch profile button
        if getattr(self, "_show_family", False):
            if hasattr(self, "_switch_profile_btn") and self._switch_profile_btn.collidepoint(pos):
                self._switch_to_profile_select()
                sounds.play("click", 0.3)
                return

        # Shop buttons
        if self.show_shop and hasattr(self, "_shop_btns"):
            for key, r, can_buy in self._shop_btns:
                if r.collidepoint(pos) and can_buy:
                    ok, msg = ge.buy_item(key)
                    if ok:
                        sounds.play("complete", 0.5)
                        self.invalidate_cache()
                        self.flash_alpha = 30
                    else:
                        sounds.play("error", 0.4)
                    return

        # Tools buttons
        if getattr(self, "_show_tools", False) and hasattr(self, "_tool_btns"):
            if "prestige" in self._tool_btns and self._tool_btns["prestige"].collidepoint(pos):
                self.confirm_dialog = {
                    "message": "PRESTIGE? XP et completions remis a zero, bonus permanent!",
                    "callback": self._do_prestige,
                }
                return
            if "csv" in self._tool_btns and self._tool_btns["csv"].collidepoint(pos):
                path = db.export_csv()
                self.xp_popups.append((f"CSV exporte!", (SCREEN_WIDTH // 2, 300), time.time()))
                sounds.play("complete", 0.4)
                return
            if "backup" in self._tool_btns and self._tool_btns["backup"].collidepoint(pos):
                db.auto_backup()
                self.xp_popups.append(("BACKUP OK", (SCREEN_WIDTH // 2, 300), time.time()))
                sounds.play("complete", 0.4)
                return
            if "reset" in self._tool_btns and self._tool_btns["reset"].collidepoint(pos):
                self.confirm_dialog = {
                    "message": "EFFACER TOUTES LES DONNEES ?",
                    "callback": self._do_reset,
                }
                return
            if "shutdown" in self._tool_btns and self._tool_btns["shutdown"].collidepoint(pos):
                self.confirm_dialog = {
                    "message": "ETEINDRE LE RASPBERRY PI ?",
                    "callback": self._do_shutdown,
                }
                return

    def _do_reset(self):
        db.reset_all()
        self.invalidate_cache()
        self.flash_alpha = 60
        self.current_screen = "dashboard"
        sounds.play("boot", 0.5)

    def _do_shutdown(self):
        db.auto_backup()
        self.screen.fill(DARK_BG)
        draw_text(self.screen, "SYSTEME EN ARRET...", (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2),
                  font_key="header", color=RED, anchor="center")
        draw_text(self.screen, "Aurevoir, Runner.", (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 35),
                  font_key="body", color=GRAY, anchor="center")
        pygame.display.flip()
        sounds.play("error", 0.5)
        import subprocess
        pygame.time.wait(2000)
        pygame.quit()
        subprocess.run(["sudo", "shutdown", "-h", "now"])

    def _do_prestige(self):
        new_level = db.do_prestige()
        self.invalidate_cache()
        self.flash_alpha = 80
        self.rank_up_active = True
        from config import PRESTIGE_BONUSES
        pdata = PRESTIGE_BONUSES.get(new_level, {})
        self.rank_up_name = f"PRESTIGE {new_level}: {pdata.get('label', 'CHROME')}"
        self.rank_up_start = time.time()
        sounds.play("rank_up", 0.8)
        self.current_screen = "dashboard"

    # ── Confirmation Dialog ─────────────────────────────

    def _draw_confirm_dialog(self):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        self.screen.blit(overlay, (0, 0))

        dw, dh = 420, 160
        dx = (SCREEN_WIDTH - dw) // 2
        dy = (SCREEN_HEIGHT - dh) // 2
        draw_panel(self.screen, (dx, dy, dw, dh), border_color=RED, glow=True, fill=DARK_BG)
        draw_text(self.screen, "CONFIRMATION", (dx + dw // 2, dy + 15),
                  font_key="body_bold", color=RED, anchor="center")
        draw_text(self.screen, self.confirm_dialog["message"],
                  (dx + dw // 2, dy + 50), font_key="body", color=WHITE,
                  anchor="center", max_width=dw - 40)
        self._confirm_yes = draw_button(self.screen, (dx + 30, dy + dh - 55, 160, 40),
                                         "CONFIRMER", color=RED, active=True, font_key="body_bold")
        self._confirm_no = draw_button(self.screen, (dx + dw - 190, dy + dh - 55, 160, 40),
                                        "ANNULER", color=CYAN, font_key="body_bold")

    def _handle_confirm_touch(self, pos):
        if hasattr(self, "_confirm_yes") and self._confirm_yes.collidepoint(pos):
            if self.confirm_dialog and self.confirm_dialog.get("callback"):
                self.confirm_dialog["callback"]()
            self.confirm_dialog = None
            self.invalidate_cache()
        elif hasattr(self, "_confirm_no") and self._confirm_no.collidepoint(pos):
            self.confirm_dialog = None

    # ── Effects ─────────────────────────────────────────

    def _draw_glitch_effect(self):
        if random.random() > 0.3:
            return
        h = random.randint(2, 8)
        gy = random.randint(0, SCREEN_HEIGHT - h)
        strip = self.screen.subsurface((0, gy, SCREEN_WIDTH, h)).copy()
        self.screen.blit(strip, (random.randint(-10, 10), gy))


if __name__ == "__main__":
    app = NetrunnerApp()
    app.run()
