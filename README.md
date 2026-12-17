# Clarity Dark

A minimal, granite-dark theme for KDE Plasma 6, based on [Layan](https://github.com/vinceliuice/Layan-kde).

| `wine` (default) | `turquoise` |
| --- | --- |
| ![Wine palette](preview.png) | ![Turquoise palette](preview-turquoise.png) |

Includes a Kvantum theme, color scheme, Plasma style, Aurorae window decoration and a global theme tying them together. Icons are Breeze Dark.

## Install

```sh
sudo pacman -S kvantum
./install.sh --apply             # default palette (wine)
./install.sh --apply turquoise   # any other palette
```

Without `--apply` the files are only copied. `--apply` saves your current settings to `~/.local/share/clarity-dark-backups/` first. To go back, pick your old theme in System Settings → Colors & Themes → Global Theme.

## Palettes

A palette is a file in `palettes/` with three colors:

```ini
base   = #08090e   # window background
accent = #6b8fb3   # selection, checkboxes, sliders, links, active tabs
cta    = #9d4355   # primary buttons
```

All surfaces, hover states, text greys and selection colors are derived from these. To make your own, copy one to `palettes/mine.conf`, edit it, and run `./install.sh --apply mine`.

Spacing and corner radius are `LAYOUT_SPACING`, `LAYOUT_MARGIN` and `RADIUS` in `build.py`.

## License

[GPL-3.0](LICENSE), same as Layan. Modified from Layan, December 2026. Upstream sources are in `base/` (commit `a0b6a49`), with its license and authors.
