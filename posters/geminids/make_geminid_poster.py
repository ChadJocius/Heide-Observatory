#!/usr/bin/env python3
"""Build "The Geminids" poster (18 x 24 in, portrait).

Where do the Geminids come from, and when should I look? Three bands, the same
three parts as the observatory's Geminid kiosk:
  1  A streak of light    what makes a meteor, drawn at actual size;
  2  A rock that sheds    3200 Phaethon's orbit crossing Earth's;
  3  When to look         the radiant's height through a December night.

Every number comes from geminids.json, the pair's shared data file (IMO Meteor
Shower Calendar, JPL Small-Body Database, and altitudes worked with astropy).
Nothing on the poster belongs to one year; the kiosk carries each year's peak
and Moon. No network access is needed:

    python3 make_geminid_poster.py build --version v01

Output goes to output/ (git-ignored): a print PDF with 0.125 in bleed and
embedded fonts, a 300 dpi PNG, and a small preview PNG. Type is EB Garamond;
colors and logo follow the Heide Observatory Style Guide, Version 1.0.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageFont

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "output"
DATA = HERE / "geminids.json"
FONTS = HERE.parent / "fonts" / "eb-garamond"
LOGOS = {
    "tile": HERE.parent / "assets" / "heide-observatory-logo-2026-black-on-white.png",
    "white": HERE.parent / "assets" / "heide-observatory-logo-2026-white-on-transparent.png",
}
KILOMETERS_PER_AU = 149_597_870.7
KILOMETERS_PER_MILE = 1.609344

TRIM_IN = (18.0, 24.0)
BLEED_IN = 0.125
MARGIN_IN = 0.75
GAP_IN = 0.5
CONTENT_IN = TRIM_IN[0] - 2 * MARGIN_IN
LEADING = 1.28
MIDNIGHT = "#0B1734"
WHITE = "#FFFFFF"
LIGHT_GRAY = "#E2E6F0"
LIGHT_INDIGO = "#80879F"


WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]


def load(path=None):
    return json.loads(Path(path or DATA).read_text())


def count(value):
    return f"{round(value):,}"


def clock(hour):
    """Local clock time from hours after midnight (may exceed 24)."""
    hour = hour % 24
    whole, minutes = int(hour), round((hour % 1) * 60)
    suffix = "am" if whole < 12 else "pm"
    shown = whole % 12 or 12
    return f"{shown}:{minutes:02d} {suffix}" if minutes else f"{shown} {suffix}"


def nearest(sky, hour):
    index = min(range(len(sky["hoursLocal"])), key=lambda i: abs(sky["hoursLocal"][i] - hour))
    return sky["radiantAltitudeDegrees"][index]


def share(altitude):
    """Share of the overhead rate with the radiant at this height (sine law)."""
    return max(0.0, math.sin(math.radians(altitude)))


def copy(data):
    """Every word on the poster; every number from the data file."""
    shower, grain, body, sky = data["shower"], data["grain"], data["phaethon"], data["sky"]
    speed = shower["entrySpeedKilometersPerSecond"]
    speed_mph = speed * 3600 / KILOMETERS_PER_MILE
    perseid = shower["perseidEntrySpeedKilometersPerSecond"]
    diameter = body["diameterKilometers"]
    perihelion = body["perihelionAU"]
    period_years = body["periodDays"] / 365.25
    miss = body["earthOrbitMinimumDistanceAU"] * KILOMETERS_PER_AU
    early, late = 19, 26
    ratio = share(nearest(sky, late)) / share(nearest(sky, early))
    rise = clock(round(sky["radiantRiseHourLocal"] * 2) / 2)
    highest = clock(round(sky["radiantHighestHourLocal"]))
    return {
        "title": "The Geminids",
        "question": "Where do the Geminids come from, and when should I look?",
        "intro": (f"Every year from {shower['activeFrom']} to {shower['activeTo']}, Earth "
                  "runs through a stream of rocky grains. Around December 14 it passes "
                  "through the thickest part, and the sky gives the most reliable of the "
                  "year’s great meteor showers."),
        "guess_note": "Make your guess before you read the answer.",
        "streak": {
            "heading": "1  A streak of light",
            "guess": "How big is the thing that makes a bright streak across the sky?",
            "answer": (f"Small: {grain['text']}. It meets the air at {speed} km per second "
                       f"(about {count(round(speed_mph, -3))} miles per hour) and glows "
                       f"about {grain['glowKilometers']} km ({grain['glowMiles']} miles) up. "
                       f"Perseids in August arrive at {perseid} km per second; Geminids are slower, "
                       "and their streaks last longer."),
            "note": ("Seen: the streak, its speed and its direction. Worked out: the size "
                     "of the grain, from how bright the streak is and how fast it moves."),
            "scale": "Shown at actual size",
        },
        "rock": {
            "heading": "2  A rock that sheds",
            "guess": "Most meteor showers come from comets. Does this one?",
            "answer": (f"No. The Geminids follow the path of 3200 Phaethon, a rocky asteroid "
                       f"about {diameter:.0f} km ({diameter / KILOMETERS_PER_MILE:.0f} miles) "
                       f"across. Every {period_years:.1f} years it swings in to "
                       "a seventh of Earth’s distance from the Sun "
                       f"({perihelion:.2f} AU). Its path passes within {miss / 1e6:.1f} million km of "
                       "Earth’s, at the point Earth reaches in mid-December."),
            "unsettled": ("Not yet settled: how a rock made the stream. Near the Sun, "
                          "Phaethon brightens, but the glow looks like gas, not dust."),
            "figure_note": ("Orbits seen from above, drawn from the elements in NASA’s "
                            "Small-Body Database. Phaethon’s orbit is tilted 22°; the "
                            "dashed part lies below Earth’s."),
        },
        "look": {
            "heading": "3  When to look from here",
            "guess": f"How many more meteors at {clock(late)} than at {clock(early)}?",
            "answer": (f"About {WORDS[round(ratio)]} times as many. Meteors seem to fly out from one "
                       f"spot in Gemini, the radiant. Here it rises about {rise} and stands "
                       f"{sky['radiantHighestDegrees']:.0f}° up at about {highest}. The "
                       "higher the radiant, the more meteors reach the sky above you."),
            "where": ("Look anywhere: meteors cross the whole sky, not just near the "
                      "radiant. Give your eyes 20 minutes in the dark, and dress for the "
                      "cold."),
            "rate": (f"At the peak, under a perfect sky with the radiant overhead, one "
                     f"person could count about {shower['zhr']} an hour. Under real skies, "
                     "fewer."),
            "figure_note": ("Height of the radiant above the horizon at the observatory "
                            "on a mid-December night (the shaded band is twilight). The "
                            "right-hand scale is the share of the overhead rate, the sine "
                            "of the height."),
        },
        "technical": (
            "How this was made. Shower values: International Meteor Organization, Meteor "
            "Shower Calendar 2026 (radiant at right ascension "
            f"{shower['radiantRightAscension']}°, declination +{shower['radiantDeclination']}°; "
            f"zenithal hourly rate {shower['zhr']}; entry speed {speed} km/s). Phaethon: "
            "NASA JPL Small-Body Database (orbit; diameter from Arecibo radar, Taylor and "
            f"others); found by the IRAS satellite in {body['discovered'][:4]}. The glow "
            f"near the Sun: {data['perihelionGlowSource']}. Grain size: NASA; glow height: "
            "Encyclopaedia Britannica. Radiant and Sun heights at 42.6° N, 87.9° W worked "
            "with astropy. The grains and the streak are drawings, not photographs."),
        "credit": ("Charles and Kathryn Heide Observatory, "
                   "Hawthorn Hollow Nature Sanctuary and Arboretum, Kenosha, Wisconsin"),
        "tagline": "Wonder. Observe. Understand.",
        "disclosure": (
            "Disclosure of AI Use. Prepared with Claude Opus 5.5 (model ID "
            "claude-opus-5-5), made by Anthropic, on December 1, 2026, with Claude Fable "
            "5.2 (model ID claude-fable-5-2) reviewing the plan. The AI read the sources "
            "named above, computed the derived values, wrote and tested the data export "
            "and this generator, drew the figures and layout, and drafted the text; no "
            "student data. William Parker, Observatory Director, is the author; he "
            "reviewed, edited, and takes responsibility for the final content."),
    }


def wrap(text, font_file, size_pt, width_in):
    """Greedy word wrap measured with the real font."""
    measure = ImageFont.truetype(str(FONTS / font_file), size_pt * 10)
    limit = width_in * 72 * 10
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if measure.getlength(trial) <= limit or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    lines.append(line)
    return lines


# --- Figures ----------------------------------------------------------------------

def draw_streak(axes):
    """A streak with its grains: the grains at actual size (axes in inches)."""
    axes.set_axis_off()
    rng = np.random.default_rng(14)
    axes.scatter(rng.uniform(0, 7, 30), rng.uniform(1.2, 3.2, 30), s=rng.uniform(1, 6, 30),
                 color=LIGHT_INDIGO, linewidths=0)
    length = np.linspace(0, 1, 200)
    for width, alpha in ((9, 0.12), (5, 0.3), (2.2, 1.0)):
        axes.plot(0.3 + 5.6 * length, 3.0 - 1.5 * length, color=WHITE, linewidth=width,
                  alpha=alpha, solid_capstyle="round")
    sand_mm, pea_mm = 1.0, 8.0
    for x, size_mm, label in ((1.5, sand_mm, "grain of sand"), (3.1, pea_mm, "pea")):
        radius = size_mm / 25.4 / 2
        axes.add_patch(_circle((x, 0.55), radius, LIGHT_GRAY))
        axes.text(x, 0.2, label, color=LIGHT_GRAY, fontsize=15, ha="center", va="top")
    axes.set_xlim(0, 7)
    axes.set_ylim(0, 3.2)
    axes.set_aspect("equal")


def _circle(centre, radius, colour, fill=True, **kwargs):
    from matplotlib.patches import Circle
    return Circle(centre, radius, facecolor=colour if fill else "none",
                  edgecolor=colour, **kwargs)


def orbit_xyz(body, samples=1441):
    a, e = body["semiMajorAxisAU"], body["eccentricity"]
    inclination, node, argument = (np.radians(body[key]) for key in (
        "inclinationDegrees", "ascendingNodeDegrees", "perihelionArgumentDegrees"))
    anomaly = np.radians(np.linspace(0, 360, samples))
    radius = a * (1 - e * e) / (1 + e * np.cos(anomaly))
    angle = argument + anomaly
    x = radius * (np.cos(node) * np.cos(angle) - np.sin(node) * np.sin(angle) * np.cos(inclination))
    y = radius * (np.sin(node) * np.cos(angle) + np.cos(node) * np.sin(angle) * np.cos(inclination))
    z = radius * np.sin(angle) * np.sin(inclination)
    return x, y, z


ORBIT_X, ORBIT_Y = (-1.15, 2.35), (-1.1, 2.0)


def draw_orbits(axes, data):
    axes.set_axis_off()
    angle = np.linspace(0, 2 * math.pi, 400)
    for name, radius in data["planetOrbitsAU"].items():
        if radius > 1:
            continue
        main = name == "Earth"
        axes.plot(radius * np.cos(angle), radius * np.sin(angle),
                  color=WHITE if main else LIGHT_INDIGO, linewidth=2.2 if main else 1.1)
    x, y, z = orbit_xyz(data["phaethon"])
    above = np.where(z >= 0, 1.0, np.nan)
    below = np.where(z < 0, 1.0, np.nan)
    axes.plot(x * above, y * above, color=LIGHT_GRAY, linewidth=2.4)
    axes.plot(x * below, y * below, color=LIGHT_GRAY, linewidth=2.0, linestyle=(0, (4, 3)))
    axes.scatter([0], [0], s=160, color=WHITE)
    axes.text(0.09, -0.12, "Sun", color=WHITE, fontsize=15)
    longitude = math.radians(data["phaethonNearestToEarthOrbit"]["heliocentricLongitudeDegrees"])
    earth = (math.cos(longitude), math.sin(longitude))
    axes.scatter([earth[0]], [earth[1]], s=130, color=WHITE, zorder=4)
    axes.text(earth[0] - 0.12, earth[1] + 0.06, "Earth in mid-December", color=WHITE,
              fontsize=15, va="bottom", ha="right")
    q = data["phaethon"]["perihelionAU"]
    index = int(np.argmin(np.hypot(x, y)))
    axes.text(x[index], y[index] - 0.1, f"closest to the Sun, {q:.2f} AU",
              color=LIGHT_GRAY, fontsize=13, ha="center", va="top")
    far = int(np.argmax(np.hypot(x, y)))
    axes.text(x[far] + 0.2, y[far] - 0.35, "Phaethon", color=LIGHT_GRAY, fontsize=15,
              ha="left", va="top")
    axes.set_xlim(*ORBIT_X)
    axes.set_ylim(*ORBIT_Y)
    axes.set_aspect("equal")


def draw_night(axes, data):
    sky = data["sky"]
    hours = np.array(sky["hoursLocal"])
    altitude = np.array(sky["radiantAltitudeDegrees"])
    sun = np.array(sky["sunAltitudeDegrees"])
    axes.set_facecolor(MIDNIGHT)
    twilight = (sun > -18)
    axes.fill_between(hours, -5, 90, where=twilight, color=LIGHT_INDIGO, alpha=0.22,
                      linewidth=0)
    axes.plot(hours, altitude, color=WHITE, linewidth=3)
    axes.axhline(0, color=LIGHT_INDIGO, linewidth=1.2)
    for hour in (19, 26):
        height = nearest(sky, hour)
        axes.scatter([hour], [height], s=90, color=WHITE, zorder=4)
        axes.text(hour + 0.3, height + (-3 if hour < 24 else 4), f"{clock(hour)}: {height:.0f}°",
                  color=WHITE, fontsize=15, va="top" if hour < 24 else "bottom")
    ticks = list(range(16, 33, 2))
    axes.set_xticks(ticks, [clock(tick) for tick in ticks])
    axes.set_xlim(16, 32)
    axes.set_ylim(-5, 95)
    axes.set_yticks([0, 30, 60, 90], ["0°", "30°", "60°", "90°"])
    right = axes.twinx()
    right.set_ylim(-5, 95)
    shares = [0.25, 0.5, 0.75, 1.0]
    right.set_yticks([math.degrees(math.asin(value)) for value in shares],
                     [f"{value:.2f}".rstrip("0").rstrip(".") for value in shares])
    for each in (axes, right):
        for side in each.spines.values():
            side.set_color(LIGHT_INDIGO)
        each.tick_params(colors=LIGHT_GRAY, labelsize=13)
    axes.set_ylabel("height of the radiant", color=LIGHT_GRAY, fontsize=15)
    right.set_ylabel("share of the overhead rate", color=LIGHT_GRAY, fontsize=15)
    axes.text(16.3, 84, "twilight", color=LIGHT_GRAY, fontsize=13, va="top")
    axes.text(31.7, 84, "twilight", color=LIGHT_GRAY, fontsize=13, va="top", ha="right")


# --- The poster -----------------------------------------------------------------

def build(version, preview_only=False, logo_style="tile", data=None, output=OUTPUT):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import font_manager
    import matplotlib.pyplot as plt

    for path in FONTS.glob("*.ttf"):
        font_manager.fontManager.addfont(str(path))
    matplotlib.rcParams["pdf.fonttype"] = 42
    matplotlib.rcParams["font.family"] = "EB Garamond"
    regular = font_manager.FontProperties(fname=str(FONTS / "EBGaramond-Regular.ttf"))
    medium = font_manager.FontProperties(fname=str(FONTS / "EBGaramond-Medium.ttf"))
    semibold = font_manager.FontProperties(fname=str(FONTS / "EBGaramond-SemiBold.ttf"))
    italic = font_manager.FontProperties(fname=str(FONTS / "EBGaramond-Italic.ttf"))
    fonts = {"regular": (regular, "EBGaramond-Regular.ttf"),
             "italic": (italic, "EBGaramond-Italic.ttf")}
    data = data or load()
    text = copy(data)

    width, height = TRIM_IN[0] + 2 * BLEED_IN, TRIM_IN[1] + 2 * BLEED_IN
    figure = plt.figure(figsize=(width, height), facecolor=MIDNIGHT)

    def put(x_in, top_in, string, size, colour, props, **kwargs):
        figure.text((x_in + BLEED_IN) / width, 1 - (top_in + BLEED_IN) / height, string,
                    fontsize=size, color=colour, fontproperties=props, va="top", **kwargs)

    def paragraph(x_in, top_in, string, size, colour, style, width_in, leading=LEADING):
        props, font_file = fonts[style]
        lines = wrap(string, font_file, size, width_in)
        for number, line in enumerate(lines):
            put(x_in, top_in + number * size * leading / 72, line, size, colour, props)
        return top_in + len(lines) * size * leading / 72

    def axes_at(left_in, top_in, size_in):
        return figure.add_axes([(left_in + BLEED_IN) / width,
                                1 - (top_in + size_in[1] + BLEED_IN) / height,
                                size_in[0] / width, size_in[1] / height])

    def rule(top_in):
        figure.add_artist(plt.Line2D(
            [(MARGIN_IN + BLEED_IN) / width, (TRIM_IN[0] - MARGIN_IN + BLEED_IN) / width],
            [1 - (top_in + BLEED_IN) / height] * 2, color=LIGHT_INDIGO, linewidth=1))

    def band_text(x, top, part, column):
        z = paragraph(x, top, part["guess"], 22, WHITE, "italic", column)
        z = paragraph(x, z + 0.1, part["answer"], 20, LIGHT_GRAY, "regular", column)
        return z

    left = MARGIN_IN
    put(left, MARGIN_IN, text["title"], 96, WHITE, semibold)
    y = paragraph(left, MARGIN_IN + 1.5, text["question"], 34, WHITE, "regular", CONTENT_IN)
    y = paragraph(left, y + 0.08, text["intro"], 22, LIGHT_GRAY, "regular", CONTENT_IN)
    column = (CONTENT_IN - GAP_IN) / 2

    # 1  A streak of light: words left, drawing right
    y += 0.3
    rule(y)
    part = text["streak"]
    put(left, y + 0.18, part["heading"], 34, WHITE, semibold)
    put(TRIM_IN[0] - MARGIN_IN, y + 0.32, text["guess_note"], 18, LIGHT_GRAY, italic,
        ha="right")
    z = band_text(left, y + 0.95, part, column)
    z = paragraph(left, z + 0.1, part["note"], 15, LIGHT_INDIGO, "regular", column)
    drawing = (7.0, 3.2)  # one data unit is one inch, so the grains print at actual size
    axes = axes_at(left + column + GAP_IN, y + 0.95, drawing)
    draw_streak(axes)
    put(left + column + GAP_IN, y + 0.95 + drawing[1] + 0.05, part["scale"], 14, LIGHT_INDIGO,
        italic)
    y = max(z, y + 0.95 + drawing[1] + 0.3) + 0.3

    # 2  A rock that sheds: orbit left, words right
    rule(y)
    part = text["rock"]
    put(left, y + 0.18, part["heading"], 34, WHITE, semibold)
    orbit_height = 5.0
    orbit_size = (orbit_height * (ORBIT_X[1] - ORBIT_X[0]) / (ORBIT_Y[1] - ORBIT_Y[0]),
                  orbit_height)
    draw_orbits(axes_at(left + (column - orbit_size[0]) / 2, y + 0.85, orbit_size), data)
    note = paragraph(left, y + 0.85 + orbit_size[1] + 0.05, part["figure_note"], 13,
                     LIGHT_INDIGO, "regular", column)
    right = left + column + GAP_IN
    z = band_text(right, y + 0.95, part, column)
    z = paragraph(right, z + 0.2, part["unsettled"], 20, WHITE, "italic", column)
    y = max(z, note) + 0.3

    # 3  When to look from here: words left, plot right
    rule(y)
    part = text["look"]
    put(left, y + 0.18, part["heading"], 34, WHITE, semibold)
    z = band_text(left, y + 0.95, part, column)
    z = paragraph(left, z + 0.15, part["where"], 20, LIGHT_GRAY, "regular", column)
    z = paragraph(left, z + 0.15, part["rate"], 16, LIGHT_INDIGO, "regular", column)
    plot = (column - 1.7, 3.3)
    draw_night(axes_at(right + 0.75, y + 0.95, plot), data)
    note = paragraph(right, y + 0.95 + plot[1] + 0.65, part["figure_note"], 13, LIGHT_INDIGO,
                     "regular", column)
    y = max(z, note) + 0.3

    # Footer
    rule(y)
    tile = 1.6
    text_width = CONTENT_IN - tile - 0.4
    footer = paragraph(left, y + 0.18, text["technical"], 11.5, LIGHT_INDIGO, "regular",
                       text_width, leading=1.25)
    put(left, footer + 0.08, text["credit"], 16, WHITE, medium)
    put(left, footer + 0.38, text["tagline"], 16, LIGHT_GRAY, italic)
    footer = paragraph(left, footer + 0.72, text["disclosure"], 10, LIGHT_INDIGO, "regular",
                       text_width, leading=1.25)
    overflow = None
    if footer > TRIM_IN[1] - MARGIN_IN + 0.05:
        overflow = f"footer ends {footer:.2f} in from the top, past the bottom margin"

    with Image.open(LOGOS[logo_style]) as logo:
        axes = axes_at(TRIM_IN[0] - MARGIN_IN - tile, TRIM_IN[1] - MARGIN_IN - tile,
                       (tile, tile))
        side = round(tile * 300)
        if logo_style == "tile":
            pixels = np.asarray(logo.convert("RGB").resize((side, side), Image.LANCZOS))
        else:
            pixels = np.asarray(logo.convert("RGBA").resize((side, side),
                                                            Image.LANCZOS)).copy()
            pixels[..., :3] = 255
        axes.imshow(pixels, interpolation="none")
        axes.set_axis_off()

    output.mkdir(exist_ok=True)
    stem = output / f"geminid-poster-{version}"
    figure.savefig(output / f"geminid-poster-{version}-preview.png", dpi=50,
                   facecolor=MIDNIGHT)
    if overflow:
        plt.close(figure)
        raise ValueError(f"{overflow} (preview written for inspection)")
    if not preview_only:
        for suffix in (".pdf", ".png"):
            partial = stem.with_name(stem.name + ".partial" + suffix)
            figure.savefig(partial, dpi=300, facecolor=MIDNIGHT)
            partial.replace(stem.with_suffix(suffix))
    plt.close(figure)
    return footer


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    build_command = commands.add_parser("build", help="render the poster")
    build_command.add_argument("--version", default="v01")
    build_command.add_argument("--preview-only", action="store_true")
    build_command.add_argument("--logo", choices=sorted(LOGOS), default="tile",
                               help="tile: approved black-on-white mark on its own white "
                                    "square; white: the white-on-transparent 2026 mark")
    arguments = parser.parse_args()
    bottom = build(arguments.version, arguments.preview_only, arguments.logo)
    print(f"Footer ends {bottom:.2f} in from the top; output in {OUTPUT}")


if __name__ == "__main__":
    main()
