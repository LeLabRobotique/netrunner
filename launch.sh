#!/bin/bash
# NETRUNNER // MISSION CTRL v2.2 — Launch
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# ── Screen saver off ──
xset s off 2>/dev/null || true
xset -dpms 2>/dev/null || true
unclutter -idle 3 &>/dev/null &

# ── SDL environment ──
if [ -z "$DISPLAY" ]; then
    export SDL_VIDEODRIVER=kmsdrm
    export SDL_FBDEV=/dev/fb0
else
    export SDL_VIDEODRIVER=x11
fi

# Force SDL to convert touch events to mouse events
export SDL_MOUSE_TOUCH_EVENTS=1
export SDL_TOUCH_MOUSE_EVENTS=1
export SDL_VIDEO_ALLOW_SCREENBLANK=0

# ── Virtual keyboard (fixes touch without physical keyboard) ──
# SDL2 on RPi won't init touch input if no keyboard is detected at boot.
VKB_PID=""
if [ -e /dev/uinput ]; then
    echo "[NETRUNNER] Creating virtual keyboard..."
    # Try without sudo first (if udev rule is in place), fallback to sudo
    python3 "$SCRIPT_DIR/virtual_kb.py" &>/dev/null &
    VKB_PID=$!
    sleep 0.3
    # Check if it's still running (might have failed without permissions)
    if ! kill -0 $VKB_PID 2>/dev/null; then
        echo "[NETRUNNER] Retrying with sudo..."
        sudo python3 "$SCRIPT_DIR/virtual_kb.py" &>/dev/null &
        VKB_PID=$!
        sleep 0.3
    fi
    echo "[NETRUNNER] Virtual keyboard ready (PID $VKB_PID)"
else
    echo "[NETRUNNER] Warning: /dev/uinput not found, touch may not work without keyboard"
    echo "[NETRUNNER] Run: sudo modprobe uinput"
fi

# ── Launch app ──
cd "$SCRIPT_DIR"
python3 main.py "$@"
EXIT_CODE=$?

# ── Cleanup ──
if [ -n "$VKB_PID" ]; then
    kill $VKB_PID 2>/dev/null
    wait $VKB_PID 2>/dev/null
fi
exit $EXIT_CODE
