#!/bin/bash
# ═══════════════════════════════════════════════════════════
#  NETRUNNER // MISSION CTRL v2.2 — Installation Script
# ═══════════════════════════════════════════════════════════
set -e
echo ""
echo "╔══════════════════════════════════════════════════╗"
echo "║   NETRUNNER // MISSION CTRL v2.2 — INSTALLER    ║"
echo "╚══════════════════════════════════════════════════╝"
echo ""

echo "[1/6] Mise a jour des paquets..."
sudo apt-get update -qq

echo "[2/6] Installation des dependances..."
sudo apt-get install -y -qq \
    python3 python3-pip python3-pygame python3-dev \
    libsdl2-dev libsdl2-image-dev libsdl2-mixer-dev libsdl2-ttf-dev \
    fonts-freefont-ttf fonts-dejavu-core unclutter

echo "[3/6] Configuration..."
INSTALL_DIR="$HOME/netrunner"
chmod +x "$INSTALL_DIR/main.py" 2>/dev/null || true
chmod +x "$INSTALL_DIR/launch.sh" 2>/dev/null || true
chmod +x "$INSTALL_DIR/virtual_kb.py" 2>/dev/null || true
mkdir -p "$INSTALL_DIR/backups"

echo "[4/6] Configuration uinput (ecran tactile sans clavier)..."
# Allow user to access /dev/uinput without sudo
sudo modprobe uinput
if ! grep -q "uinput" /etc/modules 2>/dev/null; then
    echo "uinput" | sudo tee -a /etc/modules > /dev/null
fi
# Create udev rule for uinput access
sudo tee /etc/udev/rules.d/99-uinput.rules > /dev/null << UDEV
KERNEL=="uinput", MODE="0660", GROUP="input", OPTIONS+="static_node=uinput"
UDEV
sudo usermod -aG input "$USER" 2>/dev/null || true
sudo udevadm control --reload-rules 2>/dev/null || true
echo "  uinput configure pour l'utilisateur $USER"

echo "[5/6] Service systemd..."
read -p "  Configurer le demarrage automatique? (o/n): " autostart
if [[ "$autostart" == "o" || "$autostart" == "O" ]]; then
    sudo tee /etc/systemd/system/netrunner.service > /dev/null << EOF
[Unit]
Description=NETRUNNER Mission Tracker v2.2
After=graphical.target

[Service]
Type=simple
User=$USER
Environment=DISPLAY=:0
Environment=SDL_VIDEODRIVER=x11
Environment=SDL_MOUSE_TOUCH_EVENTS=1
Environment=SDL_TOUCH_MOUSE_EVENTS=1
WorkingDirectory=$INSTALL_DIR
ExecStartPre=/bin/sleep 5
ExecStart=/bin/bash $INSTALL_DIR/launch.sh
Restart=on-failure
RestartSec=5

[Install]
WantedBy=graphical.target
EOF
    sudo systemctl daemon-reload
    sudo systemctl enable netrunner.service
    echo "  Service active (utilise launch.sh avec clavier virtuel)."
fi

echo "[6/6] Optimisations Pi Zero 2 W..."
grep -q "gpu_mem=128" /boot/config.txt 2>/dev/null || echo "gpu_mem=128" | sudo tee -a /boot/config.txt > /dev/null
xset s off 2>/dev/null || true
xset -dpms 2>/dev/null || true

echo ""
echo "╔══════════════════════════════════════════════════╗"
echo "║          INSTALLATION v2.2 TERMINEE              ║"
echo "╠══════════════════════════════════════════════════╣"
echo "║  Lancer:  cd ~/netrunner && ./launch.sh          ║"
echo "║  ou:      DISPLAY=:0 ./launch.sh                 ║"
echo "║  Quitter: Echap | Plein ecran: F11               ║"
echo "╠══════════════════════════════════════════════════╣"
echo "║  IMPORTANT: Redemarrer le Pi pour appliquer      ║"
echo "║  les permissions uinput (ecran tactile)          ║"
echo "╚══════════════════════════════════════════════════╝"
