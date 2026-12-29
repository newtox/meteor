#!/usr/bin/env bash
set -e

SRC="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="$HOME/.local/share/tuxpad"
BIN="$HOME/.local/bin/tuxpad"
DESKTOP="$HOME/.local/share/applications/tuxpad.desktop"
ICON="$HOME/.local/share/icons/hicolor/256x256/apps/tuxpad.png"
OLD_BIN="$HOME/.local/bin/soundpad_linux"

if [ "$1" = "--uninstall" ]; then
    pkill -f "python3 -m tuxpad" 2>/dev/null || true
    rm -rf "$APP_DIR" "$BIN" "$DESKTOP" "$ICON" "$HOME/.config/autostart/tuxpad.desktop"
    [ -L "$OLD_BIN" ] && rm -f "$OLD_BIN"
    echo "TuxPad removed. Your settings are kept in ~/.config/tuxpad"
    exit 0
fi

pkgs=()
command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null || pkgs+=(ffmpeg)
command -v pactl  >/dev/null && command -v pacat   >/dev/null || pkgs+=(pulseaudio-utils)
command -v pw-cat >/dev/null && command -v pw-link >/dev/null && command -v pw-dump >/dev/null || pkgs+=(pipewire-utils)
python3 -c "import PySide6" 2>/dev/null || pkgs+=(python3-pyside6)
python3 -c "import jeepney" 2>/dev/null || pkgs+=(python3-jeepney)

if [ ${#pkgs[@]} -gt 0 ]; then
    echo "Missing packages: ${pkgs[*]}"
    if command -v dnf >/dev/null; then
        sudo dnf install -y "${pkgs[@]}"
    else
        echo "Please install these packages with your package manager and run this script again."
        exit 1
    fi
    if ! python3 -c "import PySide6" 2>/dev/null; then
        python3 -m pip install --user PySide6-Essentials
    fi
fi

rm -rf "$APP_DIR"
mkdir -p "$APP_DIR" "$(dirname "$BIN")" "$(dirname "$DESKTOP")"
cp -r "$SRC/src/tuxpad" "$APP_DIR/"
find "$APP_DIR" -name "__pycache__" -type d -prune -exec rm -rf {} +

cat > "$BIN" <<EOF
#!/bin/sh
PYTHONPATH="$APP_DIR\${PYTHONPATH:+:\$PYTHONPATH}" exec python3 -m tuxpad "\$@"
EOF
chmod 755 "$BIN"

install -Dm644 "$SRC/data/tuxpad.png" "$ICON"
sed "s|^Exec=.*|Exec=$BIN|" "$SRC/data/tuxpad.desktop" > "$DESKTOP"

# TuxPad was called Soundpad_Linux before. The old command stays as a link, so hotkeys that use it keep working.
if [ -d "$HOME/.local/share/soundpad_linux" ]; then
    rm -rf "$HOME/.local/share/soundpad_linux" "$HOME/.local/share/applications/soundpad_linux.desktop" \
        "$HOME/.local/share/icons/hicolor/256x256/apps/soundpad_linux.png" "$OLD_BIN"
    ln -s "$BIN" "$OLD_BIN"
    echo "Replaced Soundpad_Linux. TuxPad takes over your sounds and settings on its first start."
fi
update-desktop-database "$(dirname "$DESKTOP")" 2>/dev/null || true

echo
echo "Done! Start TuxPad from your application menu or with: tuxpad"
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) echo "Note: ~/.local/bin is not in your PATH – use the full path $BIN for hotkeys." ;;
esac
