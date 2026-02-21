"""
NETRUNNER // MISSION CTRL v2.1
UI Renderer — Cyberpunk drawing primitives & components
"""

import pygame
import math
import time
from config import *

# ── Active Theme ────────────────────────────────────────
_active_theme = "default"


def set_active_theme(theme_key):
    global _active_theme
    _active_theme = theme_key if theme_key in THEMES else "default"


def get_accent():
    """Return (accent1, accent2, accent3) for the active theme."""
    t = THEMES.get(_active_theme, THEMES["default"])
    return t["accent1"], t["accent2"], t["accent3"]


def accent1():
    return get_accent()[0]


def dim_color(color, factor=0.45):
    return tuple(int(c * factor) for c in color)


def init_fonts():
    pygame.font.init()
    mono = "FreeMono"
    sans = "FreeSans"
    return {
        "title":     pygame.font.SysFont(mono, 28, bold=True),
        "header":    pygame.font.SysFont(mono, 22, bold=True),
        "body":      pygame.font.SysFont(sans, 18),
        "body_bold": pygame.font.SysFont(sans, 18, bold=True),
        "small":     pygame.font.SysFont(sans, 15),
        "small_bold":pygame.font.SysFont(sans, 15, bold=True),
        "tiny":      pygame.font.SysFont(mono, 13),
        "tab":       pygame.font.SysFont(sans, 14, bold=True),
        "big":       pygame.font.SysFont(mono, 36, bold=True),
        "huge":      pygame.font.SysFont(mono, 48, bold=True),
        "mega":      pygame.font.SysFont(mono, 72, bold=True),
        "kb":        pygame.font.SysFont(sans, 20, bold=True),
        "clock":     pygame.font.SysFont(mono, 96, bold=True),
        "clock_date":pygame.font.SysFont(mono, 28, bold=True),
    }


FONTS = None


def get_fonts():
    global FONTS
    if FONTS is None:
        FONTS = init_fonts()
    return FONTS


# ── Drawing Primitives ──────────────────────────────────

def draw_glow_rect(surface, color, rect, width=1, glow_radius=3):
    r = pygame.Rect(rect)
    for i in range(glow_radius, 0, -1):
        alpha = max(10, 40 - i * 12)
        glow_surf = pygame.Surface((r.width + i * 2, r.height + i * 2), pygame.SRCALPHA)
        pygame.draw.rect(glow_surf, (*color[:3], alpha), glow_surf.get_rect(), width=1)
        surface.blit(glow_surf, (r.x - i, r.y - i))
    pygame.draw.rect(surface, color, r, width)


def draw_panel(surface, rect, border_color=CYAN_DIM, fill=PANEL_BG, glow=False):
    r = pygame.Rect(rect)
    bg_surf = pygame.Surface((r.width, r.height), pygame.SRCALPHA)
    bg_surf.fill((*fill, 220))
    surface.blit(bg_surf, r.topleft)
    if glow:
        draw_glow_rect(surface, border_color, r, width=1, glow_radius=4)
    else:
        pygame.draw.rect(surface, border_color, r, 1)
    corner_len = 8
    for corner in [(r.topleft, (1, 1)), (r.topright, (-1, 1)),
                   (r.bottomleft, (1, -1)), (r.bottomright, (-1, -1))]:
        pos, (dx, dy) = corner
        x, y = pos[0] - (0 if dx > 0 else 1), pos[1] - (0 if dy > 0 else 1)
        pygame.draw.line(surface, border_color, (x, y), (x + corner_len * dx, y), 2)
        pygame.draw.line(surface, border_color, (x, y), (x, y + corner_len * dy), 2)


def draw_scanlines(surface, alpha=15):
    scanline_surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    for y in range(0, SCREEN_HEIGHT, 3):
        pygame.draw.line(scanline_surf, (0, 0, 0, alpha), (0, y), (SCREEN_WIDTH, y))
    surface.blit(scanline_surf, (0, 0))


def draw_progress_bar(surface, rect, progress, color=CYAN, bg_color=DARK_GRAY, show_segments=True):
    r = pygame.Rect(rect)
    pygame.draw.rect(surface, bg_color, r)
    fill_w = int(r.width * max(0, min(1, progress)))
    if fill_w > 0:
        pygame.draw.rect(surface, color, (r.x, r.y, fill_w, r.height))
    if show_segments:
        for i in range(1, 20):
            sx = r.x + int(r.width * i / 20)
            pygame.draw.line(surface, DARK_BG, (sx, r.y), (sx, r.y + r.height), 1)
    pygame.draw.rect(surface, color, r, 1)


def draw_text(surface, text, pos, font_key="body", color=WHITE, anchor="topleft", max_width=None):
    fonts = get_fonts()
    font = fonts.get(font_key, fonts["body"])
    render_text = str(text)
    if max_width:
        while font.size(render_text)[0] > max_width and len(render_text) > 3:
            render_text = render_text[:-4] + "..."
    text_surf = font.render(render_text, True, color)
    text_rect = text_surf.get_rect(**{anchor: pos})
    surface.blit(text_surf, text_rect)
    return text_rect


def draw_glitch_text(surface, text, pos, font_key="title", color=CYAN, offset=2):
    fonts = get_fonts()
    font = fonts.get(font_key, fonts["title"])
    r_surf = font.render(text, True, (255, 0, 0))
    r_surf.set_alpha(80)
    surface.blit(r_surf, (pos[0] - offset, pos[1]))
    b_surf = font.render(text, True, (0, 50, 255))
    b_surf.set_alpha(80)
    surface.blit(b_surf, (pos[0] + offset, pos[1] + 1))
    surface.blit(font.render(text, True, color), pos)


def draw_button(surface, rect, text, color=CYAN, active=False, font_key="body_bold"):
    r = pygame.Rect(rect)
    if active:
        pygame.draw.rect(surface, color, r)
        draw_text(surface, text, r.center, font_key=font_key, color=BLACK, anchor="center")
    else:
        pygame.draw.rect(surface, DARK_SURFACE, r)
        pygame.draw.rect(surface, color, r, 1)
        draw_text(surface, text, r.center, font_key=font_key, color=color, anchor="center")
    return r


def draw_checkbox(surface, pos, checked, color=CYAN, size=28):
    r = pygame.Rect(pos[0], pos[1], size, size)
    if checked:
        pygame.draw.rect(surface, color, r)
        cx, cy = r.center
        pygame.draw.lines(surface, BLACK, False,
                          [(cx - 7, cy), (cx - 2, cy + 6), (cx + 8, cy - 6)], 3)
    else:
        pygame.draw.rect(surface, DARK_SURFACE, r)
        pygame.draw.rect(surface, color, r, 2)
    return r


def draw_xp_popup(surface, text, center, t, color=YELLOW):
    if t >= 1.0:
        return
    fonts = get_fonts()
    alpha = int(255 * (1.0 - t))
    y_offset = int(-40 * t)
    text_surf = fonts["header"].render(text, True, color)
    text_surf.set_alpha(alpha)
    rect = text_surf.get_rect(center=(center[0], center[1] + y_offset))
    surface.blit(text_surf, rect)


def draw_pulsing_border(surface, rect, color, t):
    """Draw a pulsing border for overdue indicators."""
    alpha = int(80 + 80 * math.sin(t * 4))
    r = pygame.Rect(rect)
    pulse_surf = pygame.Surface((r.width + 4, r.height + 4), pygame.SRCALPHA)
    pygame.draw.rect(pulse_surf, (*color[:3], alpha), pulse_surf.get_rect(), 2)
    surface.blit(pulse_surf, (r.x - 2, r.y - 2))


# ── Top Bar & Nav ───────────────────────────────────────

def draw_top_bar(surface, player_summary, current_time):
    a1, a2, a3 = get_accent()
    a1_dim = dim_color(a1)

    pygame.draw.rect(surface, PANEL_BG, (0, 0, SCREEN_WIDTH, TOP_BAR_HEIGHT))
    pygame.draw.line(surface, a1_dim, (0, TOP_BAR_HEIGHT), (SCREEN_WIDTH, TOP_BAR_HEIGHT), 1)

    time_str = current_time.strftime("%H:%M:%S")
    date_str = current_time.strftime("%Y.%m.%d")
    draw_text(surface, time_str, (12, 6), font_key="header", color=a1)
    draw_text(surface, date_str, (12, 33), font_key="small", color=GRAY)

    rank = player_summary["rank_name"]
    draw_text(surface, f"[ {rank} ]", (185, 6), font_key="small_bold", color=a2)
    draw_text(surface, f"@{player_summary['handle']}", (185, 26), font_key="small", color=GRAY)

    # XP bar
    xp_x = 370
    draw_text(surface, "XP", (xp_x, 6), font_key="tiny", color=a1_dim)
    draw_text(surface, f"{player_summary['total_xp']}", (xp_x + 25, 3), font_key="small_bold", color=a1)
    nxp = player_summary.get("next_rank_xp")
    if nxp:
        draw_text(surface, f"/ {nxp}", (xp_x + 25 + len(str(player_summary['total_xp'])) * 9, 3),
                  font_key="small", color=GRAY)
    draw_progress_bar(surface, (xp_x, 24, 220, 12), player_summary["xp_progress"], color=a1)

    # Credits
    cr = player_summary.get("credits", 0)
    draw_text(surface, f"${cr}", (620, 6), font_key="small_bold", color=a3)

    # Streak
    streak = player_summary["streak"]
    mult = player_summary["multiplier"]
    sx = 700
    flame_color = a3 if streak >= 7 else a2 if streak >= 3 else a1
    if streak > 0:
        pygame.draw.polygon(surface, flame_color, [(sx + 6, 5), (sx, 20), (sx + 12, 20)])
        draw_text(surface, f"{streak}j", (sx + 16, 4), font_key="small_bold", color=flame_color)
    else:
        draw_text(surface, "0j", (sx + 16, 4), font_key="small_bold", color=GRAY)
    if mult > 1.0:
        draw_text(surface, f"x{mult:.1f}", (sx, 26), font_key="small_bold", color=a3)

    # Indicators
    if player_summary.get("xp_boost_active"):
        draw_text(surface, "2X", (770, 6), font_key="small_bold", color=GREEN)
    if player_summary.get("streak_shield_active"):
        draw_text(surface, "SHIELD", (770, 26), font_key="tiny", color=a1)

    # Today
    stats = player_summary["stats"]
    draw_text(surface, f"TODAY: {stats['today']}", (SCREEN_WIDTH - 120, 6),
              font_key="small_bold", color=GREEN if stats["today"] > 0 else GRAY)
    draw_text(surface, f"TOTAL: {stats['total']}", (SCREEN_WIDTH - 120, 26),
              font_key="small", color=GRAY)


def draw_nav_bar(surface, active_screen):
    a1, a2, a3 = get_accent()
    a1_dim = dim_color(a1)
    nav_y = SCREEN_HEIGHT - NAV_BAR_HEIGHT
    pygame.draw.rect(surface, PANEL_BG, (0, nav_y, SCREEN_WIDTH, NAV_BAR_HEIGHT))
    pygame.draw.line(surface, a1_dim, (0, nav_y), (SCREEN_WIDTH, nav_y), 1)
    btn_width = SCREEN_WIDTH // len(SCREENS)
    rects = {}
    for i, screen in enumerate(SCREENS):
        x = i * btn_width
        r = pygame.Rect(x, nav_y + 2, btn_width, NAV_BAR_HEIGHT - 4)
        is_active = screen == active_screen
        color = a1 if is_active else GRAY
        if is_active:
            pygame.draw.rect(surface, a1, (x + 10, nav_y, btn_width - 20, 3))
        draw_text(surface, SCREEN_LABELS[screen], (r.centerx, r.centery + 2),
                  font_key="body_bold", color=color, anchor="center")
        rects[screen] = r
    return rects


# ── Virtual Keyboard (with USB keyboard support) ───────

class VirtualKeyboard:
    def __init__(self):
        self.visible = False
        self.shift = False
        self.key_rects = []
        self.callback = None
        self.target_text = ""
        self.cursor_visible = True
        self.cursor_timer = 0

    def show(self, initial_text="", callback=None):
        self.visible = True
        self.target_text = initial_text
        self.callback = callback
        self.shift = False
        # Enable text input for USB keyboard
        pygame.key.set_repeat(400, 50)

    def hide(self):
        self.visible = False
        if self.callback:
            self.callback(self.target_text)
            self.callback = None

    def cancel(self):
        self.visible = False
        self.callback = None

    def handle_hw_key(self, event):
        """Handle hardware (USB) keyboard events."""
        if not self.visible:
            return False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RETURN or event.key == pygame.K_KP_ENTER:
                self.hide()
                return True
            elif event.key == pygame.K_ESCAPE:
                self.cancel()
                return True
            elif event.key == pygame.K_BACKSPACE:
                self.target_text = self.target_text[:-1]
                return True
        elif event.type == pygame.TEXTINPUT:
            self.target_text += event.text
            return True
        return False

    def handle_touch(self, pos):
        if not self.visible:
            return False
        for key, rect in self.key_rects:
            if rect.collidepoint(pos):
                if key == "OK":
                    self.hide()
                elif key == "DEL":
                    self.target_text = self.target_text[:-1]
                elif key == "MAJ":
                    self.shift = not self.shift
                elif key == "ESP":
                    self.target_text += " "
                else:
                    char = key.upper() if self.shift else key.lower()
                    self.target_text += char
                    if self.shift:
                        self.shift = False
                return True
        return False

    def draw(self, surface):
        if not self.visible:
            return
        kb_height = 260
        kb_y = SCREEN_HEIGHT - kb_height
        bg_surf = pygame.Surface((SCREEN_WIDTH, kb_height), pygame.SRCALPHA)
        bg_surf.fill((*DARK_BG, 245))
        surface.blit(bg_surf, (0, kb_y))
        pygame.draw.line(surface, CYAN, (0, kb_y), (SCREEN_WIDTH, kb_y), 2)

        # Text field
        tf = pygame.Rect(10, kb_y + 5, SCREEN_WIDTH - 20, 35)
        pygame.draw.rect(surface, DARK_SURFACE, tf)
        pygame.draw.rect(surface, CYAN, tf, 1)
        self.cursor_timer = (self.cursor_timer + 1) % 30
        cursor = "|" if self.cursor_timer < 15 else ""
        draw_text(surface, self.target_text + cursor, (tf.x + 8, tf.y + 8),
                  font_key="body", color=CYAN, max_width=tf.width - 16)

        # Hint for USB keyboard
        draw_text(surface, "USB: tapez + ENTER | Tactile: touches ci-dessous",
                  (SCREEN_WIDTH // 2, kb_y + 44), font_key="tiny", color=DARK_GRAY, anchor="center")

        # Keys
        self.key_rects = []
        key_h = 36
        km = 3
        start_y = kb_y + 56

        for row_idx, row in enumerate(KB_ROWS):
            total = len(row)
            if row_idx == 4:
                widths = []
                remaining = SCREEN_WIDTH - 20
                for key in row:
                    if key == "ESP":
                        widths.append(0)
                    elif key == "OK":
                        widths.append(120)
                        remaining -= 125
                    else:
                        widths.append(60)
                        remaining -= 65
                widths[0] = max(remaining, 100)
            elif row_idx == 3:
                base_w = (SCREEN_WIDTH - 20 - 65 * 2 - (total - 1) * km) // (total - 2)
                widths = [65] + [base_w] * (total - 2) + [65]
            else:
                key_w = (SCREEN_WIDTH - 20 - (total - 1) * km) // total
                widths = [key_w] * total

            x = 10
            y = start_y + row_idx * (key_h + km)
            for i, key in enumerate(row):
                w = widths[i]
                r = pygame.Rect(x, y, w, key_h)
                if key in ("MAJ", "DEL"):
                    bg = MAGENTA_DIM if (key == "MAJ" and self.shift) else DARK_GRAY
                    border = MAGENTA
                elif key == "OK":
                    bg = CYAN_DIM
                    border = CYAN
                elif key == "ESP":
                    bg = DARK_SURFACE
                    border = GRAY
                else:
                    bg = DARK_SURFACE
                    border = PANEL_BORDER
                pygame.draw.rect(surface, bg, r)
                pygame.draw.rect(surface, border, r, 1)
                display_key = key
                if key == "ESP":
                    display_key = "ESPACE"
                elif len(key) == 1 and not self.shift:
                    display_key = key.lower()
                fk = "kb" if len(key) == 1 else "small_bold"
                draw_text(surface, display_key, r.center, font_key=fk, color=WHITE, anchor="center")
                self.key_rects.append((key, r))
                x += w + km
