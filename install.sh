#!/usr/bin/env bash
set -e

SRC="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="$HOME/.local/share/meteor"
BIN="$HOME/.local/bin/meteor"
DESKTOP="$HOME/.local/share/applications/meteor.desktop"
ICON="$HOME/.local/share/icons/hicolor/256x256/apps/meteor.png"
OLD_IDS=(tuxpad soundpad_linux)

if [ "$1" = "--uninstall" ]; then
    pkill -f "python3 -m meteor" 2>/dev/null || true
    rm -rf "$APP_DIR" "$BIN" "$DESKTOP" "$ICON" "$HOME/.config/autostart/meteor.desktop"
    for OLD in "${OLD_IDS[@]}"; do
        [ -L "$HOME/.local/bin/$OLD" ] && rm -f "$HOME/.local/bin/$OLD"
    done
    echo "Meteor removed. Your settings are kept in ~/.config/meteor"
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
cp -r "$SRC/src/meteor" "$APP_DIR/"
find "$APP_DIR" -name "__pycache__" -type d -prune -exec rm -rf {} +

cat > "$BIN" <<EOF
#!/bin/sh
PYTHONPATH="$APP_DIR\${PYTHONPATH:+:\$PYTHONPATH}" exec python3 -m meteor "\$@"
EOF
chmod 755 "$BIN"

install -Dm644 "$SRC/data/meteor.png" "$ICON"
sed "s|^Exec=.*|Exec=$BIN|" "$SRC/data/meteor.desktop" > "$DESKTOP"

# Meteor was called Soundpad_Linux and then TuxPad before. The old command stays as a link, so hotkeys that use it keep working.
for OLD in "${OLD_IDS[@]}"; do
    if [ -d "$HOME/.local/share/$OLD" ] || [ -L "$HOME/.local/bin/$OLD" ]; then
        rm -rf "$HOME/.local/share/$OLD" "$HOME/.local/share/applications/$OLD.desktop" \
            "$HOME/.local/share/icons/hicolor/256x256/apps/$OLD.png" "$HOME/.local/bin/$OLD"
        ln -s "$BIN" "$HOME/.local/bin/$OLD"
        echo "Replaced $OLD. Meteor takes over its settings on the first start."
    fi
done
update-desktop-database "$(dirname "$DESKTOP")" 2>/dev/null || true

echo
echo "Done! Start Meteor from your application menu or with: meteor"
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) echo "Note: ~/.local/bin is not in your PATH – use the full path $BIN for hotkeys." ;;
esac
