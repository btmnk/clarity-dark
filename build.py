#!/usr/bin/env python3
"""Generate the Clarity Dark theme into dist/ from the Layan sources in base/."""

import configparser
import gzip
import json
import math
import re
import shutil
import sys
from pathlib import Path

# ---------------------------------------------------------------- palette ----
# A palette is three colors in palettes/<name>.conf. Everything else is derived
# in OKLCH, which changes lightness without shifting the perceived hue.
ROOT = Path(__file__).resolve().parent
BASE, DIST = ROOT / "base", ROOT / "dist"
DEFAULT_PALETTE = "wine"


def load_palette(name: str) -> dict:
    path = ROOT / "palettes" / f"{name}.conf"
    if not path.is_file():
        available = ", ".join(sorted(p.stem for p in path.parent.glob("*.conf")))
        sys.exit(f"no palette '{name}'. available: {available}")
    found = dict(re.findall(r"^(\w+)\s*=\s*(#[0-9a-fA-F]{6})\b", path.read_text(), re.M))
    if missing := {"base", "accent", "cta"} - found.keys():
        sys.exit(f"{path}: missing or invalid: {', '.join(sorted(missing))}")
    return {k: v.lower() for k, v in found.items()}


def to_oklch(color: str):
    r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    r, g, b = (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in (r, g, b))
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    A = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    B = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return L, math.hypot(A, B), math.atan2(B, A)


def from_oklch(L, C, H) -> str:
    A, B = C * math.cos(H), C * math.sin(H)
    l = (L + 0.3963377774 * A + 0.2158037573 * B) ** 3
    m = (L - 0.1055613458 * A - 0.0638541728 * B) ** 3
    s = (L - 0.0894841775 * A - 1.2914855480 * B) ** 3
    rgb_ = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
    out = "#"
    for x in rgb_:
        x = min(max(x, 0), 1)
        x = 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055
        out += f"{round(x * 255):02x}"
    return out


def derive(base: str, accent: str, cta: str) -> dict:
    bl, bc, bh = to_oklch(base)
    al, ac, ah = to_oklch(accent)
    cl, cc, ch = to_oklch(cta)
    stone = lambda lift: from_oklch(bl + lift, bc, bh)
    grey = lambda L: from_oklch(L, min(bc, 0.015), bh)
    return {
        "window":    base,
        "view":      stone(0.025),
        "view_alt":  stone(0.040),
        "pressed":   stone(0.040),
        "popup":     stone(0.048),
        "surface":   stone(0.070),
        "hover":     stone(0.110),
        "text":      grey(0.870),
        "muted":     grey(0.640),
        "disabled":  grey(0.460),
        "accent":    accent,
        "accent_hover": from_oklch(al + 0.06, ac, ah),
        "accent_press": from_oklch(al - 0.07, ac, ah),
        "highlight": from_oklch(min(al, 0.52), ac, ah),  # behind white text
        "selected":  from_oklch(bl + 0.125, ac * 0.55, ah),
        "cta":       cta,
        "cta_hover": from_oklch(cl + 0.05, cc, ch),
        "negative":  "#c9656c",
        "neutral":   "#c49a62",
        "positive":  "#6fa287",
    }


P: dict = {}
RECOLOR: dict = {}


def use_palette(name: str):
    P.update(derive(**{k: v for k, v in load_palette(name).items()
                       if k in ("base", "accent", "cta")}))
    # Layan's hardcoded colors -> ours. White and black are left alone (masks, shadows).
    groups = {
        "window": "31313a 2d2d34 25252d 19191f 1e1e1e 26272a 2b2b2b 2f2f2f 383c4a",
        "view": "323232 343031 343938 34343b 36383e",
        "popup": "3c3c46",
        "surface": "424242 44454b",
        "hover": "4f5055 57585d",
        "accent": "5657f5 7c4dff",
        "accent_hover": "b74aff 716ffb",
        "accent_press": "4648fb",
        "text": "dfdfdf eaeaea",
        "muted": "c0e3ff b2b2b2 b3b3b3",
    }
    RECOLOR.update({f"#{h}": P[k] for k, hs in groups.items() for h in hs.split()})


# ---------------------------------------------------------------- spacing ----
LAYOUT_SPACING = 7
LAYOUT_MARGIN = 9
RADIUS = 6

NAME = "ClarityDark"
TITLE = "Clarity Dark"

HEX = re.compile(r"#[0-9a-fA-F]{6}\b")


def recolor(svg: str) -> str:
    return HEX.sub(lambda m: RECOLOR.get(m[0].lower(), m[0]), svg)


def rgb(c: str) -> str:
    return ",".join(str(int(c[i:i + 2], 16)) for i in (1, 3, 5))


def ini() -> configparser.ConfigParser:
    c = configparser.ConfigParser(interpolation=None, delimiters=("=",), strict=False)
    c.optionxform = str
    return c


def save_ini(c, path: Path):
    with path.open("w") as f:
        c.write(f, space_around_delimiters=False)


# -------------------------------------------------- generated SVG elements ----
def nine_slice(element: str, state: str, fill: str, border: str | None = None) -> str:
    """A flat rounded rectangle, split into the 9 pieces Kvantum expects."""
    r, m = RADIUS, 20
    p = f"{element}-{state}"
    out = []

    def shape(part, d, line):
        body = f'<path d="{d}" fill="{fill}"/>'
        if border and line:
            body += f'<path d="{line}" fill="none" stroke="{border}"/>'
        out.append(f'<g id="{p}{part}">{body}</g>')

    a, b, z = r, r + m, 2 * r + m
    h = 0.5
    shape("", f"M{a} {a}h{m}v{m}h-{m}z", None)
    shape("-top", f"M{a} 0h{m}v{r}h-{m}z", f"M{a} {h}h{m}")
    shape("-bottom", f"M{a} {b}h{m}v{r}h-{m}z", f"M{a} {z-h}h{m}")
    shape("-left", f"M0 {a}h{r}v{m}h-{r}z", f"M{h} {a}v{m}")
    shape("-right", f"M{b} {a}h{r}v{m}h-{r}z", f"M{z-h} {a}v{m}")
    q = r - h
    shape("-topleft", f"M{r} {r}H0A{r} {r} 0 0 1 {r} 0z", f"M{h} {r}A{q} {q} 0 0 1 {r} {h}")
    shape("-topright", f"M{b} {r}V0A{r} {r} 0 0 1 {z} {r}z", f"M{b} {h}A{q} {q} 0 0 1 {z-h} {r}")
    shape("-bottomright", f"M{b} {b}H{z}A{r} {r} 0 0 1 {b} {z}z", f"M{z-h} {b}A{q} {q} 0 0 1 {b} {z-h}")
    shape("-bottomleft", f"M{r} {b}V{z}A{r} {r} 0 0 1 0 {b}z", f"M{r} {z-h}A{q} {q} 0 0 1 {h} {b}")
    return "".join(out)


STATES = ("normal", "focused", "pressed", "toggled")


def element_set(name, fills, borders=(None,) * 4):
    return "".join(nine_slice(name, s, f, b) for s, f, b in zip(STATES, fills, borders))


def remove_ids(svg: str, prefixes) -> str:
    """Rename Layan's elements out of the way so the generated ones win."""
    pat = "|".join(map(re.escape, prefixes))
    states = "|".join(STATES)
    return re.sub(
        rf'id="((?:{pat})-(?:{states})(?:-(?:top|bottom|left|right|topleft|topright|bottomleft|bottomright))?)"',
        r'id="layan-unused-\1"', svg)


def build_kvantum():
    out = DIST / "Kvantum" / NAME
    out.mkdir(parents=True)

    svg = recolor((BASE / "kvantum/LayanSolidDark.svg").read_text())
    none = "transparent"
    custom = {
        "button": (P["surface"], P["hover"], P["pressed"], P["hover"]),
        "lineedit": (P["surface"],) * 4,
        "combo": (P["surface"], P["hover"], P["hover"], P["hover"]),
        "itemview": (none, P["surface"], P["selected"], P["selected"]),
        "menuitem": (none, P["hover"], P["hover"], P["hover"]),
        "menubaritem": (none, P["surface"], P["hover"], P["hover"]),
        "header": (P["view"], P["surface"], P["surface"], P["view"]),
    }
    svg = remove_ids(svg, custom)
    svg = svg.replace('id="header-separator"', 'id="layan-unused-header-separator"')
    svg = re.sub(r'id="(splitter-(?:grip-)?(?:normal|focused|pressed)0?)"', r'id="layan-unused-\1"', svg)
    # Kvantum paints the default (CTA) button with this single, stateless element
    extra = nine_slice("button", "default", P["cta"])
    for name, fills in custom.items():
        borders = (None, P["accent"], P["accent"], None) if name == "lineedit" else (None,) * 4
        extra += element_set(name, fills, borders)
    # invisible stand-ins, otherwise Kvantum falls back to drawing its own lines
    for i in ("header-separator", "splitter-normal", "splitter-grip-normal",
              "splitter-grip-focused", "splitter-grip-pressed"):
        extra += f'<rect id="{i}" width="4" height="4" fill="#000" fill-opacity="0"/>'
    svg = svg.replace("</svg>", extra + "</svg>")
    (out / f"{NAME}.svg").write_text(svg)

    c = ini()
    c.read(BASE / "kvantum/LayanSolidDark.kvconfig")

    def put(section, **kv):
        for k, v in kv.items():
            c[section][k.replace("__", ".")] = str(v)

    c["%General"].update({
        "author": "Based on Layan by Vince Liuice and KvAdapta by Tsu Jan",
        "comment": "Minimal granite dark theme",
        "layout_spacing": str(LAYOUT_SPACING),
        "layout_margin": str(LAYOUT_MARGIN),
        "splitter_width": "6",
        "tree_branch_line": "false",
        "toolbar_item_spacing": "4",
        "toolbar_interior_spacing": "4",
        "scroll_width": "8",
    })
    c["GeneralColors"].update({
        "window.color": P["window"], "base.color": P["view"], "alt.base.color": P["view_alt"],
        "button.color": P["surface"], "light.color": P["hover"], "mid.light.color": P["surface"],
        "dark.color": P["window"], "mid.color": P["surface"],
        "highlight.color": P["highlight"], "inactive.highlight.color": P["selected"],
        "text.color": P["text"], "window.text.color": P["text"], "button.text.color": P["text"],
        "disabled.text.color": P["disabled"], "tooltip.text.color": P["text"],
        "link.color": P["accent"], "link.visited.color": P["muted"],
    })
    for s in c.sections():
        for k, v in c[s].items():
            if v.lower() == "#dfdfdf":
                c[s][k] = P["text"]
    c["Hacks"]["normal_default_pushbutton"] = "false"

    frame = dict(frame__top=RADIUS, frame__bottom=RADIUS, frame__left=RADIUS, frame__right=RADIUS)
    put("PanelButtonCommand", **frame, text__margin__top=3, text__margin__bottom=3,
        text__margin__left=8, text__margin__right=8)
    put("LineEdit", **frame, interior="true", text__margin__top=2, text__margin__bottom=2,
        text__margin__left=4, text__margin__right=4)
    put("ComboBox", **frame, interior="true", text__margin__left=4, text__margin__right=4)
    put("IndicatorSpinBox", frame="false", interior="false")
    put("ItemView", **frame, text__margin__top=3, text__margin__bottom=3,
        text__margin__left=6, text__margin__right=6)
    put("MenuItem", **frame, text__margin__top=2, text__margin__bottom=2,
        text__margin__left=10, text__margin__right=10)
    put("MenuBarItem", **frame, text__margin__left=6, text__margin__right=6,
        text__margin__top=1, text__margin__bottom=1)
    put("Tab", text__margin__left=14, text__margin__right=14,
        text__margin__top=5, text__margin__bottom=5)
    put("HeaderSection", frame__top=4, frame__bottom=4, frame__left=6, frame__right=6)
    put("Toolbar", frame__bottom=0)
    for s in ("GenericFrame", "TabFrame", "TabBarFrame", "Dock"):
        put(s, frame="false")
    put("TabFrame", interior="false")
    put("Focus", frame="false")
    save_ini(c, out / f"{NAME}.kvconfig")


def build_colors():
    out = DIST / "color-schemes"
    out.mkdir(parents=True)
    c = ini()
    c.read(BASE / "Layan.colors")
    bg = {
        "Button": ("surface", "hover"), "Complementary": ("window", "view"),
        "Header": ("window", "view"), "Header][Inactive": ("window", "view"),
        "Selection": ("highlight", "selected"), "Tooltip": ("popup", "surface"),
        "View": ("view", "view_alt"), "Window": ("window", "view"),
    }
    for name, (normal, alternate) in bg.items():
        s = c[f"Colors:{name}"]
        selection = name == "Selection"
        fg = lambda k: "255,255,255" if selection else rgb(P[k])
        s.update({
            "BackgroundNormal": rgb(P[normal]), "BackgroundAlternate": rgb(P[alternate]),
            "DecorationFocus": rgb(P["accent"]), "DecorationHover": rgb(P["accent"]),
            "ForegroundNormal": fg("text"), "ForegroundInactive": fg("muted"),
            "ForegroundActive": fg("accent"), "ForegroundLink": fg("accent"),
            "ForegroundVisited": fg("muted"), "ForegroundNegative": fg("negative"),
            "ForegroundNeutral": fg("neutral"), "ForegroundPositive": fg("positive"),
        })
    c["ColorEffects:Inactive"]["ChangeSelectionColor"] = "false"
    c["General"].update({"ColorScheme": NAME, "Name": TITLE, "AccentColor": rgb(P["highlight"])})
    c["KDE"].update({"contrast": "0", "frameContrast": "0"})
    c["WM"].update({
        "activeBackground": rgb(P["window"]), "activeBlend": rgb(P["window"]),
        "activeForeground": rgb(P["text"]), "inactiveBackground": rgb(P["window"]),
        "inactiveBlend": rgb(P["window"]), "inactiveForeground": rgb(P["muted"]),
    })
    save_ini(c, out / f"{NAME}.colors")


def build_plasma():
    out = DIST / "plasma/desktoptheme" / NAME
    shutil.copytree(BASE / "plasma", out)
    for f in out.rglob("*"):
        if f.suffix == ".svg":
            f.write_text(recolor(f.read_text()))
        elif f.suffix == ".svgz":
            data = gzip.decompress(f.read_bytes()).decode()
            f.write_bytes(gzip.compress(recolor(data).encode(), mtime=0))
    # the separator element used between items in applets and menus
    line = ('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16">'
            '<rect id="horizontal-line" width="16" height="1" fill-opacity="0"/>'
            '<rect id="vertical-line" width="1" height="16" fill-opacity="0"/></svg>')
    (out / "widgets/line.svgz").write_bytes(gzip.compress(line.encode(), mtime=0))
    # applet headers/footers: no band, no rule
    (out / "widgets/plasmoidheading.svgz").write_bytes(gzip.compress(
        ('<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64">'
         + "".join(nine_slice(p, "center", "transparent").replace(f"{p}-center-", f"{p}-")
                   for p in ("header", "footer"))
         + "</svg>").encode(), mtime=0))
    shutil.copy(DIST / "color-schemes" / f"{NAME}.colors", out / "colors")
    (out / "metadata.json").write_text(json.dumps({"KPlugin": {
        "Id": NAME, "Name": TITLE, "Description": "Minimal granite dark theme, based on Layan",
        "License": "GPL-3.0", "Version": "0.1",
    }, "X-Plasma-API-Minimum-Version": "6.0"}, indent=2))


def build_aurorae():
    out = DIST / "aurorae/themes" / NAME
    shutil.copytree(BASE / "aurorae", out)
    for f in out.glob("*.svg"):
        f.write_text(recolor(f.read_text()))
    c = ini()
    c.read(out / "Layan-solidrc")
    (out / "Layan-solidrc").unlink()
    c["General"].update({
        "ActiveTextColor": rgb(P["text"]), "InactiveTextColor": rgb(P["muted"]),
        "UseTextShadow": "false",
    })
    c["Layout"].update({"TitleHeight": "22", "ButtonSpacing": "14"})
    save_ini(c, out / f"{NAME}rc")
    (out / "metadata.desktop").write_text(
        f"[Desktop Entry]\nName={TITLE}\nX-KDE-PluginInfo-Name={NAME}\n"
        "X-KDE-PluginInfo-License=GPL-3.0\n")


def build_global_theme():
    out = DIST / "plasma/look-and-feel" / f"local.{NAME}"
    (out / "contents").mkdir(parents=True)
    (out / "contents/defaults").write_text(f"""[kdeglobals][General]
ColorScheme={NAME}

[kdeglobals][Icons]
Theme=breeze-dark

[kdeglobals][KDE]
widgetStyle=kvantum-dark

[kwinrc][org.kde.kdecoration2]
library=org.kde.kwin.aurorae
theme=__aurorae__svg__{NAME}

[plasmarc][Theme]
name={NAME}
""")
    (out / "metadata.json").write_text(json.dumps({
        "KPackageStructure": "Plasma/LookAndFeel",
        "KPlugin": {"Id": f"local.{NAME}", "Name": TITLE,
                    "Description": "Minimal granite dark theme, based on Layan",
                    "License": "GPL-3.0", "Version": "0.1"},
        "X-Plasma-APIVersion": "2",
    }, indent=2))


if __name__ == "__main__":
    use_palette(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PALETTE)
    shutil.rmtree(DIST, ignore_errors=True)
    build_kvantum()
    build_colors()
    build_plasma()
    build_aurorae()
    build_global_theme()
    print(f"built {TITLE} -> {DIST}")
