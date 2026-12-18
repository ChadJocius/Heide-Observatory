#!/usr/bin/env python3
"""Build "The Perseids" poster (18 x 24 in, portrait).

Where do the Perseids come from, and when should I look? Three bands, the same
three parts as the observatory's Perseid kiosk:
  1  A comet's trail          109P/Swift-Tuttle and how far out it goes;
  2  Five weeks of meteors    the shower's rate through the season;
  3  When to look from here   the radiant's height through an August night.

Every number comes from perseids.json, the pair's shared data file (IMO Meteor
Shower Calendar 2027, Jenniskens 1994, NASA JPL Small-Body Database, NASA
Planetary Fact Sheet, Krisciunas and Schaefer 1991, Crumey 2014, and altitudes
worked with astropy). Nothing on the poster belongs to one year; the kiosk
carries each year's peak and Moon. No network access is needed:

    python3 make_perseid_poster.py build --version v01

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
DATA = HERE / "perseids.json"
FONTS = HERE.parent / "fonts" / "eb-garamond"
LOGOS = {
    "tile": HERE.parent / "assets" / "heide-observatory-logo-2026-black-on-white.png",
    "white": HERE.parent / "assets" / "heide-observatory-logo-2026-white-on-transparent.png",
}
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
WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
MONTHS = {7: "July", 8: "August"}


def load(path=None):
    return json.loads(Path(path or DATA).read_text())


def clock(hour):
    """Local clock time from hours after midnight (may exceed 24)."""
    hour = hour % 24
    whole, minutes = int(hour), round((hour % 1) * 60)
    suffix = "am" if whole < 12 else "pm"
    shown = whole % 12 or 12
    return f"{shown}:{minutes:02d} {suffix}" if minutes else f"{shown} {suffix}"


def altitude_at(data, hour):
    rows = data["radiantNight"]
    return min(rows, key=lambda row: abs(row["hourCentral"] - hour))["radiantAltitude"]


def share(altitude):
    """Share of the overhead rate with the radiant at this height (sine law)."""
    return max(0.0, math.sin(math.radians(altitude)))


def days_above_half(data):
    table = data["zhrBySolarLongitude"]
    above = [row["solarLongitude"] for row in table if row["zhr"] >= data["shower"]["zhr"] / 2]
    return (above[-1] - above[0]) * 365.25 / 360


def month_day(text):
    month, day = (int(part) for part in text.split("-"))
    return f"{MONTHS[month]} {day}"


def share_words(value):
    """A share in plain words, rounded as far as an estimate deserves."""
    if value > 0.5:
        return "more than half"
    if value > 0.4:
        return "nearly half"
    if value > 0.3:
        return "about a third"
    if value > 0.2:
        return "about a quarter"
    return "only a few"


def peak_dates(dates):
    """["08-12", "08-13"] -> "August 12 or 13"."""
    return f"{MONTHS[int(dates[0][:2])]} " + " or ".join(str(int(date[3:])) for date in dates)


def copy(data):
    """Every word on the poster; every number from the data file."""
    shower, comet, comparisons, times = data["shower"], data["comet"], data["comparisons"], data["radiantTimes"]
    speed = shower["speedKilometersPerSecond"]
    speed_mph = speed * 3600 / KILOMETERS_PER_MILE
    miss = comet["orbitIntersectionKilometers"]
    early, late = 22, times["highestDarkHourCentral"]  # 10 pm: the first fully dark hour
    ratio = share(altitude_at(data, late)) / share(altitude_at(data, early))
    full, half = data["moonRuleOfThumb"][:2]
    days = WORDS[round(days_above_half(data))]
    return {
        "title": "The Perseids",
        "question": "Where do the Perseids come from, and when should I look?",
        "intro": (f"Every summer, from {shower['active'][0]} to {shower['active'][1]}, Earth runs "
                  "through the dust a comet left behind. On "
                  f"{peak_dates(data['peakDatesCentral'])} it passes through the thickest part, and the "
                  "summer’s great meteor shower is at its best."),
        "guess_note": "Make your guess before you read the answer.",
        "comet": {
            "heading": "1  A comet’s trail",
            "guess": "What left this stream of dust: a comet, an asteroid, or old satellites?",
            "answer": (f"A comet, {comet['name']}, about {comet['diameterKilometers']:.0f} km "
                       f"({comet['diameterKilometers'] / KILOMETERS_PER_MILE:.0f} miles) across. "
                       f"It goes around the Sun every {comet['periodYears']:.0f} years, out to "
                       f"{comet['aphelionAU']:.0f} times Earth’s distance. Each pass past the Sun "
                       "frees more dust, which spreads along its path. Earth crosses that path "
                       f"every August, {miss / 1000:,.0f} thousand km from the comet’s own track."),
            "speed": (f"The comet goes around the Sun the opposite way to Earth, so its dust meets "
                      f"us head-on at {speed} km per second (about "
                      f"{round(speed_mph, -3):,.0f} miles per hour). December’s Geminids arrive at "
                      f"{comparisons['geminidSpeedKilometersPerSecond']}."),
            "figure_note": ("Average distances from the Sun, in units of Earth’s distance (NASA "
                            "Planetary Fact Sheet), and the comet’s path from closest to farthest "
                            "(NASA Small-Body Database)."),
        },
        "season": {
            "heading": "2  Five weeks of meteors",
            "guess": "For how long each year can you see Perseids?",
            "answer": (f"About five weeks. For most of that time you see a few an hour. The rate "
                       f"climbs steeply to a peak on {peak_dates(data['peakDatesCentral'])} and stays above half its "
                       f"peak for only about {days} days. Older dust has spread far from the comet’s "
                       "path; younger dust lies close to it, in a denser core."),
            "calendar": ("The shower keeps time by the Sun, so the peak’s date can shift by a day "
                         "from year to year."),
            "figure_note": ("The count with the radiant overhead under a dark sky (the zenithal "
                            f"hourly rate), through the season. Peak about {shower['zhr']} "
                            "(International Meteor Organization); shape fitted by P. Jenniskens to visual counts."),
        },
        "look": {
            "heading": "3  When to look from here",
            "guess": f"How many more meteors at {clock(late)} than at {clock(early)}?",
            "answer": (f"About {WORDS[round(ratio)]} times as many. The meteors seem to fly out from "
                       "one spot in Perseus, the radiant. Here it never sets: it is lowest, "
                       f"{times['lowestDegrees']:.0f}° up, in the early evening, and "
                       f"{times['highestDarkDegrees']:.0f}° up by {clock(late)}, just before dawn. "
                       "The higher the radiant, the more meteors reach the sky above you."),
            "moon": (f"Check the Moon. Its light hides the fainter meteors: a full Moon "
                     f"{full['moonAltitude']:.0f}° up hides {share_words(1 - full['shareLeft'])} of them, "
                     f"a half-lit Moon {share_words(1 - half['shareLeft'])}. The best hour is often "
                     "before dawn, after the Moon has set."),
            "where": ("Look anywhere: meteors cross the whole sky. Give your eyes 20 minutes in "
                      "the dark."),
            "figure_note": ("Height of the radiant above the horizon at the observatory on a "
                            "mid-August night (shaded: twilight). The right-hand scale is the share "
                            "of the overhead rate, the sine of the height."),
        },
        "technical": (
            "How this was made. Shower values: International Meteor Organization, Meteor Shower "
            f"Calendar 2027 (active {shower['active'][0]} to {shower['active'][1]}; radiant at right "
            f"ascension {shower['radiantRightAscension']}°, declination +{shower['radiantDeclination']}°; "
            f"zenithal hourly rate {shower['zhr']}+; speed {speed} km/s). Shape of the season: "
            "Jenniskens 1994, A&A 287, 990, scaled to the IMO peak. Comet: NASA JPL Small-Body "
            "Database (diameter: Lamy and others 2004). Planet distances: NASA Planetary Fact Sheet. "
            "Moonlight: Krisciunas and Schaefer 1991, PASP 103, 1033, with the naked-eye limit of "
            "Crumey 2014, MNRAS 442, 2600, and the IMO population index 2.2. Radiant and Sun heights "
            f"at {data['observatory']['latitude']:.1f}° N, {-data['observatory']['longitude']:.1f}° W "
            "worked with astropy. The drawings are not photographs."),
        "credit": ("Charles and Kathryn Heide Observatory, "
                   "Hawthorn Hollow Nature Sanctuary and Arboretum, Kenosha, Wisconsin"),
        "tagline": "Wonder. Observe. Understand.",
        "disclosure": (
            "Disclosure of AI Use. Prepared with Claude Opus 5.5 (model ID claude-opus-5-5), made "
            "by Anthropic, on December 18, 2026. The AI read the sources named above, computed the "
            "derived values, wrote and tested the data export and this generator, drew the figures "
            "and layout, and drafted the text; no student data. William Parker, Observatory "
            "Director, is the author; he reviewed, edited, and takes responsibility for the final "
            "content."),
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

def style_axes(axes):
    for side in axes.spines.values():
        side.set_color(LIGHT_INDIGO)
    axes.tick_params(colors=LIGHT_GRAY, labelsize=13)


def draw_distances(axes, data):
    """The comet's reach on one line with the planets', in units of Earth's distance."""
    axes.set_axis_off()
    planets = data["comparisons"]["planetDistancesAU"]
    comet = data["comet"]
    axes.plot([0, 55], [0.62, 0.62], color=LIGHT_INDIGO, linewidth=1.5)
    axes.scatter([0], [0.62], s=200, color=WHITE, zorder=3)
    axes.text(0, 0.45, "Sun", color=WHITE, fontsize=15, ha="center", va="top")
    for index, name in enumerate(("Earth", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto")):
        distance = planets[name]
        axes.scatter([distance], [0.62], s=60, color=LIGHT_GRAY, zorder=3)
        above = index % 2 == 0
        axes.text(distance, 0.8 if above else 0.45, f"{name}", color=LIGHT_GRAY, fontsize=14,
                  ha="center", va="bottom" if above else "top")
    axes.plot([comet["perihelionAU"], comet["aphelionAU"]], [0.05, 0.05], color=WHITE, linewidth=3.5,
              solid_capstyle="round")
    axes.text(comet["aphelionAU"], 0.14, f"comet’s farthest: {comet['aphelionAU']:.0f}",
              color=WHITE, fontsize=15, ha="right", va="bottom")
    axes.text(comet["perihelionAU"] + 1, -0.05, "comet’s closest: just inside Earth’s orbit",
              color=WHITE, fontsize=15, ha="left", va="top")
    axes.set_xlim(-2, 56)
    axes.set_ylim(-0.4, 1.1)


def draw_season(axes, data):
    table = data["zhrBySolarLongitude"]
    longitude = np.array([row["solarLongitude"] for row in table])
    zhr = np.array([row["zhr"] for row in table])
    axes.set_facecolor(MIDNIGHT)
    axes.fill_between(longitude, 0, zhr, color=LIGHT_INDIGO, alpha=0.25, linewidth=0)
    axes.plot(longitude, zhr, color=WHITE, linewidth=3)
    marks = [row for row in data["seasonDates"] if row["solarLongitude"] in (115, 120, 125, 130, 135, 140, 145, 150)]
    axes.set_xticks([row["solarLongitude"] for row in marks],
                    [month_day(row["date2027"]).replace("July", "Jul").replace("August", "Aug") for row in marks])
    axes.set_xlim(longitude[0], longitude[-1])
    axes.set_ylim(0, 125)
    axes.set_yticks([0, 50, 100])
    axes.set_ylabel("meteors an hour, radiant overhead", color=LIGHT_GRAY, fontsize=15)
    style_axes(axes)


def draw_night(axes, data):
    rows = data["radiantNight"]
    hours = np.array([row["hourCentral"] for row in rows])
    altitude = np.array([row["radiantAltitude"] for row in rows])
    sun = np.array([row["sunAltitude"] for row in rows])
    axes.set_facecolor(MIDNIGHT)
    axes.fill_between(hours, -5, 95, where=sun > -18, color=LIGHT_INDIGO, alpha=0.22, linewidth=0)
    axes.plot(hours, altitude, color=WHITE, linewidth=3)
    axes.axhline(0, color=LIGHT_INDIGO, linewidth=1.2)
    for hour in (22, data["radiantTimes"]["highestDarkHourCentral"]):
        height = altitude_at(data, hour)
        axes.scatter([hour], [height], s=90, color=WHITE, zorder=4)
        axes.text(hour + 0.25, height - 3, f"{clock(hour)}: {height:.0f}°", color=WHITE, fontsize=15, va="top")
    ticks = list(range(19, 32, 2))
    axes.set_xticks(ticks, [clock(tick) for tick in ticks])
    axes.set_xlim(19, 31)
    axes.set_ylim(-5, 95)
    axes.set_yticks([0, 30, 60, 90], ["0°", "30°", "60°", "90°"])
    right = axes.twinx()
    right.set_ylim(-5, 95)
    shares = [0.25, 0.5, 0.75, 1.0]
    right.set_yticks([math.degrees(math.asin(value)) for value in shares],
                     [f"{value:.2f}".rstrip("0").rstrip(".") for value in shares])
    style_axes(axes)
    style_axes(right)
    axes.set_ylabel("height of the radiant", color=LIGHT_GRAY, fontsize=15)
    right.set_ylabel("share of the overhead rate", color=LIGHT_GRAY, fontsize=15)


# --- The poster -----------------------------------------------------------------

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

    # 1  A comet's trail: words left, distances right
    y += 0.3
    rule(y)
    part = text["comet"]
    put(left, y + 0.18, part["heading"], 34, WHITE, semibold)
    put(TRIM_IN[0] - MARGIN_IN, y + 0.32, text["guess_note"], 18, LIGHT_GRAY, italic, ha="right")
    z = band_text(left, y + 0.95, part, column)
    z = paragraph(left, z + 0.15, part["speed"], 18, LIGHT_GRAY, "regular", column)
    right = left + column + GAP_IN
    figure_size = (column, 2.6)
    draw_distances(axes_at(right, y + 1.2, figure_size), data)
    note = paragraph(right, y + 1.2 + figure_size[1] + 0.15, part["figure_note"], 13, LIGHT_INDIGO,
                     "regular", column)
    y = max(z, note) + 0.3

    # 2  Five weeks of meteors: plot left, words right
    rule(y)
    part = text["season"]
    put(left, y + 0.18, part["heading"], 34, WHITE, semibold)
    plot = (column - 0.9, 3.3)
    draw_season(axes_at(left + 0.85, y + 0.95, plot), data)
    note = paragraph(left, y + 0.95 + plot[1] + 0.6, part["figure_note"], 13, LIGHT_INDIGO,
                     "regular", column)
    z = band_text(right, y + 0.95, part, column)
    z = paragraph(right, z + 0.15, part["calendar"], 18, WHITE, "italic", column)
    y = max(z, note) + 0.3

    # 3  When to look from here: words left, plot right
    rule(y)
    part = text["look"]
    put(left, y + 0.18, part["heading"], 34, WHITE, semibold)
    z = band_text(left, y + 0.95, part, column)
    z = paragraph(left, z + 0.15, part["moon"], 18, WHITE, "italic", column)
    z = paragraph(left, z + 0.15, part["where"], 18, LIGHT_GRAY, "regular", column)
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
    stem = output / f"perseid-poster-{version}"
    figure.savefig(output / f"perseid-poster-{version}-preview.png", dpi=50,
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
                               help="white: the white-on-transparent 2026 mark; tile: "
                                    "the black-on-white mark on its own white square")
    arguments = parser.parse_args()
    bottom = build(arguments.version, arguments.preview_only, arguments.logo)
    print(f"Footer ends {bottom:.2f} in from the top; output in {OUTPUT}")


if __name__ == "__main__":
    main()
