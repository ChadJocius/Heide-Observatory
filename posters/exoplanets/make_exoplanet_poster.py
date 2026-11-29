#!/usr/bin/env python3
"""Build the "Finding Planets" poster (18 x 24 in, portrait).

How do we find a planet we cannot see? Three bands, the same three parts as
the observatory's exoplanet kiosk:
  Detect   six ways to find a planet, each with a guess by eye, its answer,
           and a drawing of what is observed;
  Confirm  four dips, one a planet and three look-alikes, and how often a
           flagged signal turns out to be a planet;
  Census   every planet with a measured size and year, with Earth's place
           marked, and what has been measured so far.

Every number comes from the kiosk's data export, a dated snapshot of the NASA
Exoplanet Archive saved beside this script as exoplanets-<date>.json; the
newest one is used. No network access is needed:

    python3 make_exoplanet_poster.py build --version v01

Output goes to output/ (git-ignored): a print PDF with 0.125 in bleed and
embedded fonts, a 300 dpi PNG, and a small preview PNG. Type is EB Garamond
(SIL Open Font License, posters/fonts/eb-garamond/); colors and logo follow
the Heide Observatory Style Guide, Version 1.0, and posters/clavius/.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageFont

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "output"
FONTS = HERE.parent / "fonts" / "eb-garamond"
LOGOS = {
    "tile": HERE.parent / "assets" / "heide-observatory-logo-2026-black-on-white.png",
    "white": HERE.parent / "assets" / "heide-observatory-logo-2026-white-on-transparent.png",
}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
SPEED_OF_LIGHT = 299_792_458  # m/s

# --- Layout -------------------------------------------------------------------
TRIM_IN = (18.0, 24.0)
BLEED_IN = 0.125
MARGIN_IN = 0.75
GAP_IN = 0.4
CONTENT_IN = TRIM_IN[0] - 2 * MARGIN_IN
DETECT_PANEL_IN = ((CONTENT_IN - 2 * GAP_IN) / 3, 3.2)
DRAWING_IN = (DETECT_PANEL_IN[0], 0.85)
PANEL_TEXT_PT = 16
MIDNIGHT = "#0B1734"
WHITE = "#FFFFFF"
LIGHT_GRAY = "#E2E6F0"
LIGHT_INDIGO = "#80879F"


def newest_export():
    return sorted(HERE.glob("exoplanets-*.json"))[-1]


def load(path=None):
    return json.loads(Path(path or newest_export()).read_text())


def long_date(iso):
    year, month, day = (int(part) for part in iso.split("-"))
    return f"{MONTHS[month - 1]} {day}, {year}"


def count(value):
    return f"{round(value):,}"


def significant(value, digits=2):
    places = digits - 1 - math.floor(math.log10(abs(value)))
    if places < 0:
        return f"{round(value, places):,.0f}"
    return f"{value:,.{places}f}"


def large(value):
    if value >= 1e12:
        return f"{significant(value / 1e12, 1)} trillion"
    if value >= 1e9:
        return f"{significant(value / 1e9, 1)} billion"
    if value >= 1e6:
        return f"{significant(value / 1e6, 2)} million"
    return significant(value, 2)


def names(planets):
    words = [planet["name"] for planet in planets]
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def size_orbit_points(data):
    planets = data["planets"]
    return [(period, radius) for period, radius in zip(planets["periodDays"],
                                                       planets["radiusEarth"])
            if period is not None and radius is not None]


def copy(data):
    """Every word on the poster; every number from the export."""
    as_of = f"as of {long_date(data['snapshot']['date'])}"
    cards = {card["key"]: card for card in data["methods"]["cards"]}
    measured = {entry["key"]: entry["planets"] for entry in data["properties"]}
    derived = {key: entry["value"] for key, entry in data["derived"].items()}
    first = data["firstByCard"]
    kepler = data["confirm"]["kepler"]["bins"]
    decided = kepler["confirmed"] + kepler["falsePositive"]
    in_ten = round(kepler["confirmed"] / decided * 10)
    jupiter_years = data["solarSystem"]["bodies"]["Jupiter"]["periodDays"] / 365.25

    def found(key):
        return f"{count(cards[key]['planets'])} planets found this way."

    panels = [
        ("transit", "1  Transit",
         "How much dimmer does the Sun get when Jupiter crosses it?",
         f"About {significant(derived['transitDepthJupiterPercent'], 2)} percent, for a few "
         f"hours. Earth: 1 part in {count(round(derived['transitDepthEarthOneIn'], -3))}.",
         "the star dims, on a schedule.", "the planet’s size and year."),
        ("radial_velocity", "2  Radial velocity (the wobble)",
         "How fast does Jupiter swing the Sun to and fro: a walk, a car in town, or the "
         "highway?",
         f"About {count(derived['wobbleJupiterMilesPerHour'])} miles per hour "
         f"({count(derived['wobbleJupiterKilometersPerHour'])} km/h), every "
         f"{count(jupiter_years)} years. Earth: "
         f"{count(derived['wobbleEarthCentimetersPerSecond'])} centimeters per second.",
         "the star’s light shifts blue, then red.", "a lowest possible mass."),
        ("imaging", "3  Direct imaging",
         "How many times fainter than the Sun is Earth, seen from far away?",
         f"About {large(1 / derived['reflectedEarthQuadrature'])} times, half lit. Jupiter: "
         f"about {large(1 / derived['reflectedJupiterQuadrature'])}.",
         "a faint dot beside a masked-out star.", "a young planet, still warm."),
        ("microlensing", "4  Microlensing",
         "Can a planet’s gravity bend light like a lens?",
         "Yes. As a star lenses a more distant star, its planet adds a brief extra blip.",
         "a distant star brightens, with a blip.", "a planet and its mass."),
        ("timing", "5  Timing",
         "Were the first planets found around a star like the Sun, or a dead star?",
         f"A dead star: the pulsar planets {names(first['timing']['planets'])}, "
         f"{first['timing']['year']}. A Sun-like star followed in "
         f"{first['radial_velocity']['year']}.",
         "steady ticks arrive early, then late.", "a planet tugging the clock."),
        ("astrometry", "6  Astrometry",
         "Jupiter shifts the Sun by the width of a dime seen from how far?",
         f"About {count(round(derived['astrometryDimeKilometers'], -2))} km "
         f"({count(round(derived['astrometryDimeKilometers'] / 1.609344, -2))} miles), "
         "viewed from 33 light-years.",
         "the star traces a tiny loop.", "the planet’s mass."),
    ]
    detect = [{"key": key, "heading": heading, "guess": guess, "answer": answer,
               "observed": observed, "inferred": inferred, "found": found(key)}
              for key, heading, guess, answer, observed, inferred in panels]

    points = size_orbit_points(data)
    return {
        "title": "Finding Planets",
        "question": "How do we find a planet we cannot see?",
        "intro": (f"{count(data['total']['planets'])} planets have been found around other "
                  f"stars, {as_of}. Almost none has been seen. Nearly all were found by "
                  "what they do to their stars."),
        "detect_heading": "Detect: six ways to find a planet",
        "detect_note": "Make your guess before you read the answer.",
        "detect": detect,
        "confirm_heading": "Confirm: is it really a planet?",
        "confirm_question": "Many things make a dip like a planet’s. Which of these is the "
                            "planet?",
        "lookalikes": [("A", "planet"), ("B", "grazing"), ("C", "binary"), ("D", "blend")],
        "confirm_answer": ("A. B is two stars grazing each other: a V-shaped dip. C is two "
                           "stars taking turns: every other dip is deeper. D looks like a "
                           "planet, but a sharper picture shows a faint pair of stars "
                           "eclipsing beside the bright one."),
        "confirm_ratio_question": ("Of every 10 signals the Kepler telescope flagged and that "
                                   "have been settled, how many were planets?"),
        "confirm_ratio_answer": (f"About {in_ten}. {count(kepler['confirmed'])} are planets, "
                                 f"{count(kepler['falsePositive'])} were something else, and "
                                 f"{count(kepler['undecided'])} are undecided, {as_of}."),
        "confirm_second": (f"A second method settles it: "
                           f"{count(data['detectedBy']['transitAndRadialVelocity'])} planets "
                           "have been seen both dimming and wobbling their stars."),
        "census_heading": "Census: what we have measured",
        "census_plot_question": "Where would Earth fall among the planets found so far?",
        "census_plot_caption": (f"Each dot is one of the {count(len(points))} planets with a "
                                "measured size and year. Earth sits where almost none have "
                                "been found: small, with a long year. Big planets close to "
                                "their stars are the easiest to find."),
        "measured_heading": f"Measured so far, {as_of}",
        "measured": [
            ("How long its year is", measured["period"]),
            ("How stretched its orbit is", measured["eccentricity"]),
            ("Its size", measured["radius"]),
            ("Its temperature, mostly calculated", measured["temperature"]),
            ("Its mass", measured["mass"]),
            ("Mass and size, so its density", data["density"]["planets"]),
            ("Starlight through its air", data["spectra"]["transmission"]),
            ("Its air’s own glow", data["spectra"]["emission"]),
        ],
        "not_yet": ("Not yet, for any planet of another star: a picture of its surface, a "
                    "confirmed moon, or any sign of life."),
        "technical": (
            f"How this was made. Counts: NASA Exoplanet Archive, {as_of}: the Planetary "
            "Systems table (values as published), the Composite Parameters table only where "
            "it marks a value as measured, and the Kepler candidate table. Planets with "
            "light through or from their air are those in the archive’s own spectra "
            "tables, which hold fewer than the literature. The pictures in Detect and "
            "Confirm are drawings of each signal, not data. Worked from published "
            "constants: transit depth (planet radius ÷ Sun’s radius)²; wobble from the "
            "Sun’s orbit about its center of mass with Jupiter, circular and edge on; "
            "reflected light from NASA’s geometric albedos (Earth 0.434, Jupiter 0.538) "
            "for a half-lit sphere; the Sun’s shift from 10 parsecs, matched by a dime "
            "(17.91 mm) at a distance. Solar-system values: NASA planetary fact sheets and "
            "the International Astronomical Union."),
        "credit": ("Charles and Kathryn Heide Observatory, "
                   "Hawthorn Hollow Nature Sanctuary and Arboretum, Kenosha, Wisconsin"),
        "tagline": "Wonder. Observe. Understand.",
        "disclosure": (
            "Disclosure of AI Use. Prepared with Claude Opus 5.5 (model ID "
            "claude-opus-5-5), made by Anthropic, on November 29, 2026. The AI queried the "
            "NASA Exoplanet Archive, wrote and tested the data export and this generator, "
            "computed the derived values, drew the figures and layout, and drafted the "
            "text, working from the archive, NASA’s planetary fact sheets, the IAU’s "
            "constants and the observatory’s exoplanet kiosk; no student data. William "
            "Parker, Observatory Director, is the author; he reviewed, edited, and takes "
            "responsibility for the final content."),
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


LEADING = 1.28
NOTE_PT = 13


def panel_note(panel):
    return f"Seen: {panel['observed']} Worked out: {panel['inferred']} {panel['found']}"


def panel_height(panel):
    """Height in inches of a Detect panel, as build() lays it out."""
    width = DETECT_PANEL_IN[0]
    line = PANEL_TEXT_PT * LEADING / 72
    guess = len(wrap(panel["guess"], "EBGaramond-Italic.ttf", PANEL_TEXT_PT, width))
    answer = len(wrap(panel["answer"], "EBGaramond-Regular.ttf", PANEL_TEXT_PT, width))
    note = len(wrap(panel_note(panel), "EBGaramond-Regular.ttf", NOTE_PT, width))
    return (0.5 + DRAWING_IN[1] + 0.12 + guess * line + 0.04 + answer * line + 0.06
            + note * NOTE_PT * LEADING / 72)


# --- Drawings of each signal (schematic, not data) --------------------------

def draw_signal(axes, key):
    axes.set_axis_off()
    line = {"color": WHITE, "linewidth": 2.2}
    faint = {"color": LIGHT_INDIGO, "linewidth": 1.2}
    if key == "transit":
        time = np.linspace(0, 10, 400)
        dip = np.clip(1 - np.abs(time - 5) / 0.9, 0, 0.35) / 0.35
        axes.plot(time, 1 - 0.6 * dip, **line)
        axes.set_ylim(0.2, 1.25)
    elif key == "radial_velocity":
        time = np.linspace(0, 10, 400)
        axes.plot(time, np.sin(time * 1.3), **line)
        axes.axhline(0, **faint)
        axes.text(10.1, 0.75, "away", color=LIGHT_GRAY, fontsize=11, va="center")
        axes.text(10.1, -0.75, "toward", color=LIGHT_GRAY, fontsize=11, va="center")
        axes.set_xlim(0, 12.2)
        axes.set_ylim(-1.4, 1.4)
    elif key == "imaging":
        axes.add_patch(_circle((0, 0), 0.62, LIGHT_INDIGO, 0.35))
        axes.add_patch(_circle((0, 0), 0.42, MIDNIGHT, 1, edge=LIGHT_GRAY))
        axes.add_patch(_circle((1.25, 0.25), 0.07, WHITE, 1))
        axes.set_xlim(-2.4, 2.4)
        axes.set_ylim(-0.8, 0.8)
        axes.set_aspect("equal")
    elif key == "microlensing":
        time = np.linspace(-5, 5, 600)
        bright = 1 / np.sqrt(time ** 2 + 0.35) + 0.9 * np.exp(-((time - 1.6) / 0.12) ** 2)
        axes.plot(time, bright, **line)
        axes.set_ylim(0, 2.6)
    elif key == "timing":
        for index in range(9):
            axes.plot([index, index], [0.6, 1.0], **faint)
            shifted = index + 0.28 * math.sin(index * 1.1)
            axes.plot([shifted, shifted], [-0.2, 0.2], **line)
        axes.text(9.0, 0.8, "on time", color=LIGHT_GRAY, fontsize=11, va="center")
        axes.text(9.0, 0.0, "observed", color=LIGHT_GRAY, fontsize=11, va="center")
        axes.set_xlim(-0.5, 11.6)
        axes.set_ylim(-0.5, 1.3)
    elif key == "astrometry":
        rng = np.random.default_rng(7)
        axes.scatter(rng.uniform(-3, 3, 14), rng.uniform(-0.9, 0.9, 14), s=4,
                     color=LIGHT_INDIGO)
        angle = np.linspace(0, 2 * math.pi, 200)
        axes.plot(0.55 * np.cos(angle), 0.32 * np.sin(angle), **line)
        axes.scatter([0.55], [0], s=40, color=WHITE)
        axes.set_xlim(-3.2, 3.2)
        axes.set_ylim(-1, 1)
        axes.set_aspect("equal")


def _circle(centre, radius, colour, alpha, edge=None):
    from matplotlib.patches import Circle
    return Circle(centre, radius, facecolor=colour, alpha=alpha,
                  edgecolor=edge or "none", linewidth=1.2)


def draw_dip(axes, kind):
    shapes = {"planet": [(1, 0.28, "U"), (5, 0.28, "U")],
              "grazing": [(1, 0.34, "V"), (5, 0.34, "V")],
              "binary": [(1, 0.6, "U"), (5, 0.22, "U")],
              "blend": [(1, 0.24, "U"), (5, 0.24, "U")]}[kind]
    x, y = [0.0], [1.0]
    for start, depth, shape in shapes:
        if shape == "U":
            x += [start, start + 0.25, start + 1.0, start + 1.25]
            y += [1.0, 1 - depth, 1 - depth, 1.0]
        else:
            x += [start, start + 0.62, start + 1.25]
            y += [1.0, 1 - depth, 1.0]
    x.append(7.5)
    y.append(1.0)
    axes.plot(x, y, color=WHITE, linewidth=2.2)
    axes.set_ylim(0.3, 1.12)
    axes.set_axis_off()


def draw_size_orbit(axes, data):
    points = np.array(size_orbit_points(data))
    axes.set_facecolor(MIDNIGHT)
    axes.scatter(points[:, 0], points[:, 1], s=2.2, color=LIGHT_GRAY, alpha=0.55,
                 linewidths=0)
    for name, body in data["solarSystem"]["bodies"].items():
        axes.scatter([body["periodDays"]], [body["radiusEarth"]], s=150, facecolor="none",
                     edgecolor=WHITE, linewidth=2)
        axes.text(body["periodDays"] * 1.35, body["radiusEarth"], name, color=WHITE,
                  fontsize=15, va="center")
    axes.set_xscale("log")
    axes.set_yscale("log")
    axes.set_xlim(0.1, 1e6)
    axes.set_ylim(0.3, 30)
    ticks_x = [0.1, 1, 10, 100, 1000, 10000, 100000, 1000000]
    axes.set_xticks(ticks_x, [f"{tick:,.0f}" if tick >= 1 else f"{tick:g}" for tick in ticks_x])
    axes.set_yticks([1, 10], ["1", "10"])
    for side in axes.spines.values():
        side.set_color(LIGHT_INDIGO)
    axes.tick_params(colors=LIGHT_GRAY, labelsize=13, which="both")
    axes.set_xlabel("length of its year, in days", color=LIGHT_GRAY, fontsize=15)
    axes.set_ylabel("size, in Earth widths", color=LIGHT_GRAY, fontsize=15)


# --- The poster -----------------------------------------------------------------

def check_fit(text):
    """Raise if any block of text runs past its space."""
    for panel in text["detect"]:
        if panel_height(panel) > DETECT_PANEL_IN[1]:
            raise ValueError(f"Detect panel {panel['heading']!r} needs "
                             f"{panel_height(panel):.2f} in, more than {DETECT_PANEL_IN[1]}")


def build(version, preview_only=False, logo_style="white", data=None, output=OUTPUT):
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
    data = data or load()
    text = copy(data)
    check_fit(text)

    width, height = TRIM_IN[0] + 2 * BLEED_IN, TRIM_IN[1] + 2 * BLEED_IN
    figure = plt.figure(figsize=(width, height), facecolor=MIDNIGHT)

    def put(x_in, top_in, string, size, colour, props, **kwargs):
        figure.text((x_in + BLEED_IN) / width, 1 - (top_in + BLEED_IN) / height, string,
                    fontsize=size, color=colour, fontproperties=props, va="top", **kwargs)

    def paragraph(x_in, top_in, string, size, colour, props, font_file, width_in,
                  leading=1.28):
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

    left = MARGIN_IN
    put(left, MARGIN_IN, text["title"], 92, WHITE, semibold)
    y = paragraph(left, MARGIN_IN + 1.45, text["question"], 34, WHITE, regular,
                  "EBGaramond-Regular.ttf", CONTENT_IN)
    y = paragraph(left, y + 0.06, text["intro"], 22, LIGHT_GRAY, regular,
                  "EBGaramond-Regular.ttf", CONTENT_IN)

    # Detect
    y += 0.25
    rule(y)
    put(left, y + 0.15, text["detect_heading"], 34, WHITE, semibold)
    put(TRIM_IN[0] - MARGIN_IN, y + 0.3, text["detect_note"], 18, LIGHT_GRAY, italic,
        ha="right")
    grid_top = y + 0.85
    for index, panel in enumerate(text["detect"]):
        x = left + (index % 3) * (DETECT_PANEL_IN[0] + GAP_IN)
        top = grid_top + (index // 3) * (DETECT_PANEL_IN[1] + 0.15)
        put(x, top, panel["heading"], 25, WHITE, semibold)
        draw_signal(axes_at(x, top + 0.5, DRAWING_IN), panel["key"])
        z = paragraph(x, top + 0.5 + DRAWING_IN[1] + 0.12, panel["guess"], PANEL_TEXT_PT,
                      WHITE, italic, "EBGaramond-Italic.ttf", DETECT_PANEL_IN[0])
        z = paragraph(x, z + 0.04, panel["answer"], PANEL_TEXT_PT, LIGHT_GRAY, regular,
                      "EBGaramond-Regular.ttf", DETECT_PANEL_IN[0])
        paragraph(x, z + 0.06, panel_note(panel), NOTE_PT, LIGHT_INDIGO, regular,
                  "EBGaramond-Regular.ttf", DETECT_PANEL_IN[0])
    y = grid_top + 2 * DETECT_PANEL_IN[1] + 0.15

    # Confirm
    rule(y)
    put(left, y + 0.15, text["confirm_heading"], 34, WHITE, semibold)
    half = (CONTENT_IN - GAP_IN) / 2
    z = paragraph(left, y + 0.85, text["confirm_question"], 18, WHITE, italic,
                  "EBGaramond-Italic.ttf", half)
    dip_size = ((half - GAP_IN) / 2, 0.62)
    for index, (label, kind) in enumerate(text["lookalikes"]):
        x = left + (index % 2) * (dip_size[0] + GAP_IN)
        top = z + 0.1 + (index // 2) * (dip_size[1] + 0.12)
        put(x, top + 0.12, label, 18, WHITE, semibold)
        draw_dip(axes_at(x + 0.35, top, (dip_size[0] - 0.35, dip_size[1])), kind)
    z = paragraph(left, z + 0.1 + 2 * (dip_size[1] + 0.12) + 0.05, text["confirm_answer"],
                  15, LIGHT_GRAY, regular, "EBGaramond-Regular.ttf", half)
    right = left + half + GAP_IN
    w = paragraph(right, y + 0.85, text["confirm_ratio_question"], 18, WHITE, italic,
                  "EBGaramond-Italic.ttf", half)
    w = paragraph(right, w + 0.06, text["confirm_ratio_answer"], 18, LIGHT_GRAY, regular,
                  "EBGaramond-Regular.ttf", half)
    w = paragraph(right, w + 0.25, text["confirm_second"], 18, LIGHT_GRAY, regular,
                  "EBGaramond-Regular.ttf", half)
    y = max(z, w) + 0.3

    # Census
    rule(y)
    put(left, y + 0.15, text["census_heading"], 34, WHITE, semibold)
    plot_width = 9.0
    z = paragraph(left, y + 0.85, text["census_plot_question"], 18, WHITE, italic,
                  "EBGaramond-Italic.ttf", plot_width)
    plot_axes = axes_at(left + 0.75, z + 0.1, (plot_width - 0.75, 3.1))
    draw_size_orbit(plot_axes, data)
    z = paragraph(left, z + 0.1 + 3.1 + 0.6, text["census_plot_caption"], 14, LIGHT_GRAY,
                  regular, "EBGaramond-Regular.ttf", plot_width)
    right = left + plot_width + GAP_IN
    table_width = CONTENT_IN - plot_width - GAP_IN
    w = paragraph(right, y + 0.85, text["measured_heading"], 18, WHITE, italic,
                  "EBGaramond-Italic.ttf", table_width)
    for label, planets in text["measured"]:
        put(right, w + 0.08, label, 17, LIGHT_GRAY, regular)
        put(TRIM_IN[0] - MARGIN_IN, w + 0.08, count(planets), 17, WHITE, semibold,
            ha="right")
        w += 17 * 1.45 / 72
    w = paragraph(right, w + 0.25, text["not_yet"], 17, WHITE, italic,
                  "EBGaramond-Italic.ttf", table_width)
    y = max(z, w) + 0.3

    # Footer
    rule(y)
    tile = 1.6
    text_width = CONTENT_IN - tile - 0.4
    footer = paragraph(left, y + 0.18, text["technical"], 11.5, LIGHT_INDIGO, regular,
                       "EBGaramond-Regular.ttf", text_width, leading=1.25)
    put(left, footer + 0.08, text["credit"], 16, WHITE, medium)
    put(left, footer + 0.38, text["tagline"], 16, LIGHT_GRAY, italic)
    footer = paragraph(left, footer + 0.72, text["disclosure"], 10, LIGHT_INDIGO, regular,
                       "EBGaramond-Regular.ttf", text_width, leading=1.25)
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
    stem = output / f"exoplanet-poster-{version}"
    figure.savefig(output / f"exoplanet-poster-{version}-preview.png", dpi=50,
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
    build_command.add_argument("--logo", choices=sorted(LOGOS), default="white",
                               help="tile: approved black-on-white mark on its own white "
                                    "square; white: the white-on-transparent 2026 mark")
    arguments = parser.parse_args()
    bottom = build(arguments.version, arguments.preview_only, arguments.logo)
    print(f"Snapshot {load()['snapshot']['date']}; footer ends {bottom:.2f} in from the "
          f"top; output in {OUTPUT}")


if __name__ == "__main__":
    main()
