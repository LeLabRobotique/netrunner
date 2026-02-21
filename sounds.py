"""
NETRUNNER // MISSION CTRL v2.0
Sound Engine — Procedural cyberpunk sound effects
"""

import math
import struct
import array

SAMPLE_RATE = 22050
SOUNDS = {}


def init_sounds():
    """Generate all sound effects. Call after pygame.mixer.init()."""
    try:
        import pygame.mixer
        pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1, buffer=512)
    except Exception:
        return

    global SOUNDS
    SOUNDS = {
        "complete":    _make_sound(_tone_complete),
        "click":       _make_sound(_tone_click),
        "rank_up":     _make_sound(_tone_rank_up),
        "achievement": _make_sound(_tone_achievement),
        "error":       _make_sound(_tone_error),
        "raid_start":  _make_sound(_tone_raid_start),
        "raid_end":    _make_sound(_tone_raid_end),
        "raid_tick":   _make_sound(_tone_tick),
        "boot":        _make_sound(_tone_boot),
    }


def play(name, volume=0.5):
    """Play a named sound effect."""
    snd = SOUNDS.get(name)
    if snd:
        try:
            snd.set_volume(volume)
            snd.play()
        except Exception:
            pass


def _make_sound(generator_func):
    """Create a pygame Sound from a generator function."""
    try:
        import pygame
        samples = generator_func()
        buf = array.array("h", samples)
        snd = pygame.mixer.Sound(buffer=buf)
        return snd
    except Exception:
        return None


def _sine(freq, duration, volume=0.5, sample_rate=SAMPLE_RATE):
    """Generate sine wave samples."""
    n = int(sample_rate * duration)
    samples = []
    for i in range(n):
        t = i / sample_rate
        val = volume * math.sin(2 * math.pi * freq * t)
        # Fade out last 10%
        fade_start = int(n * 0.9)
        if i > fade_start:
            val *= (n - i) / (n - fade_start)
        samples.append(int(val * 32767))
    return samples


def _square(freq, duration, volume=0.3, sample_rate=SAMPLE_RATE):
    """Generate square wave samples."""
    n = int(sample_rate * duration)
    samples = []
    for i in range(n):
        t = i / sample_rate
        val = volume * (1 if math.sin(2 * math.pi * freq * t) > 0 else -1)
        fade_start = int(n * 0.85)
        if i > fade_start:
            val *= (n - i) / (n - fade_start)
        samples.append(int(val * 32767))
    return samples


# ── Sound Generators ────────────────────────────────────

def _tone_complete():
    """Mission complete — ascending double beep."""
    return _sine(880, 0.08, 0.4) + [0]*500 + _sine(1320, 0.12, 0.45)


def _tone_click():
    """UI click — short tick."""
    return _square(1200, 0.03, 0.2)


def _tone_rank_up():
    """Rank up — triumphant ascending arpeggio."""
    s = []
    for freq in [440, 554, 659, 880, 1108]:
        s += _sine(freq, 0.1, 0.4)
        s += [0] * 300
    s += _sine(1320, 0.3, 0.5)
    return s


def _tone_achievement():
    """Achievement unlocked — sparkle arpeggio."""
    s = []
    for freq in [1320, 1568, 1760, 2093]:
        s += _sine(freq, 0.06, 0.35)
        s += [0] * 200
    return s


def _tone_error():
    """Error — low buzz."""
    return _square(220, 0.15, 0.3) + [0]*300 + _square(165, 0.2, 0.25)


def _tone_raid_start():
    """Raid start — alarm-like ascending."""
    s = []
    for i in range(4):
        freq = 600 + i * 200
        s += _square(freq, 0.08, 0.3)
        s += [0] * 400
    return s


def _tone_raid_end():
    """Raid complete — victory fanfare."""
    s = []
    for freq in [523, 659, 784, 1047]:
        s += _sine(freq, 0.15, 0.45)
        s += [0] * 300
    s += _sine(1047, 0.4, 0.5)
    return s


def _tone_tick():
    """Raid timer tick."""
    return _sine(1000, 0.02, 0.15)


def _tone_boot():
    """Boot sequence — modem-like."""
    s = []
    for freq in [300, 600, 900, 1200, 800, 400, 1500]:
        s += _square(freq, 0.05, 0.2)
        s += [0] * 200
    return s
