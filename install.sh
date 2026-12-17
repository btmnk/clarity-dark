#!/usr/bin/env bash
# Install Clarity Dark for the current user.
#   ./install.sh [--apply] [palette]     palette = a file name from palettes/, default: wine
set -euo pipefail
cd "$(dirname "$0")"

apply=
palette=wine
for arg in "$@"; do
  case "$arg" in
    --apply) apply=1 ;;
    *) palette="$arg" ;;
  esac
done

data="${XDG_DATA_HOME:-$HOME/.local/share}"
config="${XDG_CONFIG_HOME:-$HOME/.config}"
name=ClarityDark

python3 build.py "$palette"

put() { # source dir, destination dir
  mkdir -p "$(dirname "$2")"
  rm -rf "$2"
  cp -r "$1" "$2"
}
put "dist/Kvantum/$name"                        "$config/Kvantum/$name"
put "dist/plasma/desktoptheme/$name"            "$data/plasma/desktoptheme/$name"
put "dist/plasma/look-and-feel/local.$name"     "$data/plasma/look-and-feel/local.$name"
put "dist/aurorae/themes/$name"                 "$data/aurorae/themes/$name"
mkdir -p "$data/color-schemes"
cp "dist/color-schemes/$name.colors" "$data/color-schemes/"
echo "Installed."

[[ -n "$apply" ]] || { echo "Run ./install.sh --apply to switch to it."; exit; }

if [[ ! -e /usr/lib/qt6/plugins/styles/libkvantum.so ]]; then
  echo "Kvantum is not installed. Run: sudo pacman -S kvantum" >&2
  exit 1
fi

backup="$data/clarity-dark-backups/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$backup"
for f in kdeglobals kwinrc plasmarc kcminputrc Kvantum/kvantum.kvconfig; do
  [[ -e "$config/$f" ]] && cp --parents -t "$backup" "$config/$f"
done
echo "Previous settings saved in $backup"

kwriteconfig6 --file "$config/Kvantum/kvantum.kvconfig" --group General --key theme "$name"
plasma-apply-lookandfeel --apply "local.$name"
# KDE apps and Kirigami draw their own separators; this turns them off
kwriteconfig6 --notify --file kdeglobals --group KDE --key frameContrast 0
echo "Applied. Restart open apps (or log out and in) to see it everywhere."
