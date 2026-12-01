"""Generate an 18x24-inch cosmic distance ladder poster for Heide Observatory.

Portrait poster with a vertical log-scale distance spine (10^4 m to 10^26 m),
nine rung cards climbing from terrestrial surveying to redshift, a historical
timeline strip, cross-check arcs between rungs verified by independent
methods, and a linear-scale inset explaining why the axis climbs by powers of
ten.  Exports a print PDF (vector, 0.125-inch bleed, fonts embedded) plus a
300-dpi PNG and a fixed-name preview PNG for iteration.

Distance and historical values:
    Moon mean distance 384,400 km (NASA Moon fact sheet);
    1 au = 149,597,870.7 km (IAU 2012 resolution B2);
    61 Cygni 11.4 ly (Gaia DR3 parallax); Delta Cephei ~890 ly;
    M31 2.5 Mly; M101 / SN 2011fe 21 Mly; 3C 273 z = 0.158 (light-travel time ~2.0 Gyr).

Usage:
    python3 make_distance_ladder_poster.py            # versioned PDF + PNG
    python3 make_distance_ladder_poster.py --preview  # fast preview PNG only
"""
from __future__ import annotations

import argparse
import textwrap
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import (
    Circle,
    Ellipse,
    FancyArrowPatch,
    FancyBboxPatch,
    Polygon,
    Wedge,
)

# === Configuration: page geometry ===
TRIM_WIDTH_IN = 18.0
TRIM_HEIGHT_IN = 24.0
BLEED_IN = 0.125
POSTER_DPI = 300
PREVIEW_DPI = 100

# === Configuration: colors ===
SKY_TOP = "#05070F"          # near-black zenith
SKY_BOTTOM = "#0B1026"       # deep navy horizon
CARD_FACE = "#151E38"
CARD_EDGE = "#2A3A63"
INK = "#EAEAF2"              # near-white, night-critical text
INK_DIM = "#A9B1C7"
INK_FAINT = "#6B7590"
ARC_COLOR = "#8FA3BF"        # cross-check arcs: light neutral, never red

METHOD_COLORS = {
    "geometry": "#56B4E9",   # Okabe-Ito sky blue
    "parallax": "#F0E442",   # Okabe-Ito yellow
    "cepheid": "#00C593",    # Okabe-Ito bluish green, lightened for dark bg
    "supernova": "#CC79A7",  # Okabe-Ito reddish purple
    "redshift": "#9BB2E8",   # light periwinkle
    "radar": "#E69F00",      # Okabe-Ito orange (reinforcement badge)
}

METHOD_NAMES = {
    "geometry": "Geometry & triangulation",
    "parallax": "Stellar parallax",
    "cepheid": "Cepheids (Leavitt Law)",
    "supernova": "Type Ia supernovae",
    "redshift": "Redshift",
    "radar": "Radar / laser check",
}

# === Configuration: typography ===
SANS_FAMILY = ["Avenir Next", "Avenir", "Helvetica Neue", "DejaVu Sans"]
SERIF_FAMILY = ["Charter", "Palatino", "DejaVu Serif"]
TITLE_SIZE = 66
SUBTITLE_SIZE = 24
RUNG_NAME_SIZE = 23
ONE_LINER_SIZE = 15
CAPTION_SIZE = 12.5
DISTANCE_SIZE = 19
BADGE_NUMBER_SIZE = 28
TICK_SIZE = 12
ANCHOR_SIZE = 12.5
TIMELINE_SIZE = 11.5
LEGEND_SIZE = 12
CREDIT_SIZE = 9

# === Configuration: layout (trim coordinates, inches, origin bottom-left) ===
SPINE_X = 6.05
AXIS_Y_BOTTOM = 3.1
AXIS_Y_TOP = 21.2
LOG_M_MIN = 4.0              # 10 km surveying baselines
LOG_M_MAX = 26.0             # Hubble-flow galaxies
CARD_LEFT = 6.95
CARD_RIGHT = 17.45
CARD_HEIGHT = 1.82
TIMELINE_X = 0.55
TIMELINE_WIDTH = 2.45
BOTTOM_BAND_TOP = 2.7

OUTPUT_DIR = Path(__file__).parent / "drafts" / "posters"
OUTPUT_STEM = "distance_ladder"


# === Content data ===
@dataclass(frozen=True)
class Rung:
    """One rung of the distance ladder."""

    number: int
    title: str
    method: str
    years: str
    distance_label: str
    distance_m: float
    one_liner: str
    caption: str
    icon: str
    bolt: str | None = None  # radar/laser reinforcement badge text


RUNGS: tuple[Rung, ...] = (
    Rung(
        number=1,
        title="Surveying the Earth",
        method="geometry",
        years="antiquity",
        distance_label="kilometers",
        distance_m=1.0e4,
        one_liner="A baseline and two angles reach what you cannot pace.",
        caption=(
            "Measure a baseline, sight a distant peak from both ends, and "
            "the triangle gives a distance no one could walk. Every rung "
            "above repeats this trick with a longer baseline."
        ),
        icon="surveyor",
    ),
    Rung(
        number=2,
        title="The Size of the Earth",
        method="geometry",
        years="~240 BC",
        distance_label="40,000 km around",
        distance_m=4.0e7,
        one_liner="Two noon shadows, one angle, the whole planet.",
        caption=(
            "At noon in Syene the Sun cast no shadow; at Alexandria it "
            "leaned 7.2°. Eratosthenes turned that angle and the distance "
            "between the towns into Earth's circumference — within a few "
            "percent. Cross-check: lasers bounced off satellites now "
            "measure it to centimeters."
        ),
        icon="earth_shadows",
        bolt="satellite lasers, 1976",
    ),
    Rung(
        number=3,
        title="The Moon & Sun",
        method="geometry",
        years="~270–150 BC",
        distance_label="1.3 light-seconds (384,400 km)",
        distance_m=3.844e8,
        one_liner="Earth's shadow during eclipses sizes up the Moon.",
        caption=(
            "Earth's shadow crossing the eclipsed Moon revealed the Moon's "
            "distance: about 60 Earth radii — correct. Cross-check: laser "
            "pulses to Apollo reflectors now track the Moon to millimeters."
        ),
        icon="moon",
        bolt="laser-ranged since 1969",
    ),
    Rung(
        number=4,
        title="A Map With No Scale Bar",
        method="geometry",
        years="1543–1619",
        distance_label="0.4–30 au (relative)",
        distance_m=6.0e10,
        one_liner="Angles draw the solar system; the scale stays unknown.",
        caption=(
            "Venus never strays more than 46° from the Sun — one triangle "
            "puts it at 0.72 of Earth's distance. Copernicus and Kepler "
            "mapped every orbit perfectly, all in units of an unknown "
            "Earth–Sun distance."
        ),
        icon="elongation",
    ),
    Rung(
        number=5,
        title="The Astronomical Unit",
        method="geometry",
        years="1672–1961",
        distance_label="8.3 light-minutes",
        distance_m=1.496e11,
        one_liner="One measured distance sets the whole map to scale.",
        caption=(
            "Timing Venus crossing the Sun from opposite ends of Earth "
            "triangulated the Sun: 150 million km, and the map snapped to "
            "scale. Cross-check: a 1961 radar echo off Venus agreed to one "
            "part in 300,000."
        ),
        icon="transit",
        bolt="radar echo, 1961",
    ),
    Rung(
        number=6,
        title="Stellar Parallax",
        method="parallax",
        years="1838 → Gaia",
        distance_label="11.4 light-years",
        distance_m=1.08e17,
        one_liner="Earth's whole orbit becomes the surveyor's baseline.",
        caption=(
            "As Earth orbits, nearby stars shift slightly against the "
            "background. Bessel caught 61 Cygni's wobble in 1838 — the "
            "first star ever ranged. The Gaia spacecraft now measures two "
            "billion."
        ),
        icon="parallax_star",
    ),
    Rung(
        number=7,
        title="Cepheids — the Leavitt Law",
        method="cepheid",
        years="1912",
        distance_label="890 ly → 2.5 million ly",
        distance_m=2.4e22,
        one_liner="A star's blink rate reveals its true brightness.",
        caption=(
            "Cepheid stars pulse: the slower the blink, the brighter the "
            "star really is. One in Andromeda proved it a separate galaxy. "
            "Cross-checks: Gaia parallaxes anchor nearby Cepheids; a maser "
            "in galaxy M106 agrees."
        ),
        icon="cepheid",
    ),
    Rung(
        number=8,
        title="Type Ia Supernovae",
        method="supernova",
        years="1990s",
        distance_label="21 million ly and beyond",
        distance_m=2.0e23,
        one_liner="Exploding white dwarfs are nature's standard bulbs.",
        caption=(
            "A white dwarf detonates at the same critical mass every time "
            "— a standard bulb visible across half the universe. "
            "Cross-check: in M101, Cepheids and supernova SN 2011fe give "
            "the same distance."
        ),
        icon="supernova_galaxy",
    ),
    Rung(
        number=9,
        title="Redshift",
        method="redshift",
        years="1929",
        distance_label="Light left about 2 billion years ago",
        distance_m=1.87e25,  # light-travel distance, c × 1.98 Gyr
        one_liner="The stretching of light itself becomes the ruler.",
        caption=(
            "Expanding space stretches distant galaxies' light toward the "
            "red. Once supernovae set the expansion rate, redshift alone "
            "is the ruler. Quasar 3C 273 — visible in our telescope — "
            "is so far away that its light left it about 2 billion years "
            "ago."
        ),
        icon="quasar",
    ),
)

# Cross-check arcs between adjacent rungs measured by independent methods.
CROSSLINKS: tuple[tuple[int, int], ...] = (
    (4, 5),  # Kepler's relative map vs. transit & radar absolute scale
    (6, 7),  # Gaia parallaxes calibrate the Cepheid period-luminosity law
    (7, 8),  # Cepheids and SN 2011fe agree in the same galaxy (M101)
)

TIMELINE: tuple[tuple[str, str], ...] = (
    ("~270 BC", "Aristarchus: Sun far beyond the Moon"),
    ("~240 BC", "Eratosthenes measures the Earth"),
    ("~150 BC", "Hipparchus: Moon at 60 Earth radii"),
    ("1543", "Copernicus maps the solar system"),
    ("1619", "Kepler: a planet's year gives its orbit"),
    ("1639", "Horrocks sees first Venus transit"),
    ("1672", "Cassini & Richer triangulate Mars"),
    ("1716", "Halley bequeaths the transit method"),
    ("1761/69", "Worldwide transit expeditions"),
    ("1838", "Bessel: first stellar parallax"),
    ("1912", "Leavitt Law: blink rate → brightness"),
    ("1923", "Hubble: Andromeda is another galaxy"),
    ("1929", "The redshift–distance law"),
    ("1946", "First radar echo off the Moon"),
    ("1952", "Baade doubles the universe"),
    ("1961", "Venus radar fixes the au"),
    ("1998", "Supernovae reveal acceleration"),
    ("2013", "Gaia: two billion parallaxes"),
)

# (log10 meters, label) anchors drawn left of the spine.
AXIS_ANCHORS: tuple[tuple[float, str], ...] = (
    (7.0, "Earth"),
    (np.log10(3.844e8), "Moon · 1.3 light-seconds"),
    (np.log10(1.496e11), "Sun · 8.3 light-minutes"),
    (np.log10(9.461e15), "1 light-year"),
    (np.log10(4.0e16), "Proxima · 4.2 ly"),
    (21.0, "Milky Way · 100,000 ly"),
    (np.log10(2.4e22), "Andromeda · 2.5 million ly"),
    (np.log10(1.87e25), "3C 273 · light 2 billion years old"),
)


# === Layout helpers ===
def distance_to_y(distance_m: float) -> float:
    """Map a distance in meters to a spine y-coordinate in inches."""
    fraction = (np.log10(distance_m) - LOG_M_MIN) / (LOG_M_MAX - LOG_M_MIN)
    return AXIS_Y_BOTTOM + fraction * (AXIS_Y_TOP - AXIS_Y_BOTTOM)


def rung_center_y(index: int) -> float:
    """Evenly spaced card center for rung ``index`` (0-based, bottom-up)."""
    pitch = (AXIS_Y_TOP - AXIS_Y_BOTTOM) / len(RUNGS)
    return AXIS_Y_BOTTOM + (index + 0.5) * pitch


def create_poster_figure() -> tuple[Figure, Axes]:
    """Create the full-bleed figure with axis data units equal to inches."""
    figure = plt.figure(
        figsize=(TRIM_WIDTH_IN + 2 * BLEED_IN, TRIM_HEIGHT_IN + 2 * BLEED_IN)
    )
    ax = figure.add_axes((0.0, 0.0, 1.0, 1.0))
    ax.set_xlim(-BLEED_IN, TRIM_WIDTH_IN + BLEED_IN)
    ax.set_ylim(-BLEED_IN, TRIM_HEIGHT_IN + BLEED_IN)
    ax.set_aspect("equal")
    ax.axis("off")
    return figure, ax


def hex_to_rgb(color: str) -> np.ndarray:
    """Convert a hex color string to an RGB array in [0, 1]."""
    color = color.lstrip("#")
    return np.array([int(color[i : i + 2], 16) / 255 for i in (0, 2, 4)])


# === Background ===
def draw_background(ax: Axes) -> None:
    """Vertical night-sky gradient with a seeded star field."""
    steps = 256
    top = hex_to_rgb(SKY_TOP)
    bottom = hex_to_rgb(SKY_BOTTOM)
    gradient = np.linspace(bottom, top, steps).reshape(steps, 1, 3)
    ax.imshow(
        gradient,
        extent=(
            -BLEED_IN,
            TRIM_WIDTH_IN + BLEED_IN,
            -BLEED_IN,
            TRIM_HEIGHT_IN + BLEED_IN,
        ),
        origin="lower",
        aspect="auto",
        zorder=-10,
        interpolation="bicubic",
    )
    rng = np.random.default_rng(42)
    count = 420
    x = rng.uniform(-BLEED_IN, TRIM_WIDTH_IN + BLEED_IN, count)
    y = rng.uniform(-BLEED_IN, TRIM_HEIGHT_IN + BLEED_IN, count)
    size = rng.power(0.4, count) * 5.0
    alpha = rng.uniform(0.15, 0.75, count)
    colors = [(0.92, 0.94, 1.0, a) for a in alpha]
    ax.scatter(x, y, s=size, c=colors, marker="o", linewidths=0, zorder=-9)


# === Title block ===
def draw_title_block(ax: Axes) -> None:
    """Poster title and the one-sentence big idea."""
    ax.text(
        TRIM_WIDTH_IN / 2,
        22.85,
        "THE COSMIC DISTANCE LADDER",
        ha="center",
        va="center",
        fontsize=TITLE_SIZE,
        fontweight="bold",
        family=SANS_FAMILY,
        color=INK,
    )
    ax.text(
        TRIM_WIDTH_IN / 2,
        22.0,
        "No single method spans the universe — each rung calibrates the next.",
        ha="center",
        va="center",
        fontsize=SUBTITLE_SIZE,
        family=SANS_FAMILY,
        color=INK_DIM,
    )


# === Distance axis (the spine) ===
def draw_distance_axis(ax: Axes) -> None:
    """Vertical log-scale spine with decade ticks and anchor labels."""
    ax.plot(
        [SPINE_X, SPINE_X],
        [AXIS_Y_BOTTOM - 0.15, AXIS_Y_TOP + 0.15],
        color=INK,
        linewidth=2.4,
        zorder=2,
        solid_capstyle="round",
    )
    for exponent in range(int(LOG_M_MIN), int(LOG_M_MAX) + 1):
        y = distance_to_y(10.0**exponent)
        major = exponent % 3 == 0
        half_width = 0.10 if major else 0.055
        ax.plot(
            [SPINE_X - half_width, SPINE_X + half_width],
            [y, y],
            color=INK if major else INK_FAINT,
            linewidth=1.6 if major else 1.0,
            zorder=2,
        )
        # Skip the 10^21 label: the Milky Way anchor marks the same spot.
        if major and exponent != 21:
            ax.text(
                SPINE_X - 0.17,
                y,
                f"$10^{{{exponent}}}$ m",
                ha="right",
                va="center",
                fontsize=TICK_SIZE,
                family=SANS_FAMILY,
                color=INK_DIM,
            )
    for log_m, label in AXIS_ANCHORS:
        y = distance_to_y(10.0**log_m)
        ax.plot(
            [SPINE_X - 0.16, SPINE_X],
            [y, y],
            color=METHOD_COLORS["geometry"],
            linewidth=1.2,
            zorder=3,
        )
        ax.text(
            SPINE_X - 0.24,
            y + 0.14,
            label,
            ha="right",
            va="center",
            fontsize=ANCHOR_SIZE,
            family=SANS_FAMILY,
            color=INK,
        )
    # Honesty callout: the axis climbs by powers of ten.
    ax.text(
        SPINE_X + 0.22,
        AXIS_Y_TOP + 0.42,
        "EACH STEP UP = 10× FARTHER",
        ha="left",
        va="center",
        fontsize=15,
        fontweight="bold",
        family=SANS_FAMILY,
        color=METHOD_COLORS["parallax"],
    )
    ax.annotate(
        "",
        xy=(SPINE_X, AXIS_Y_TOP + 0.55),
        xytext=(SPINE_X, AXIS_Y_TOP + 0.1),
        arrowprops={"arrowstyle": "-|>", "color": INK, "linewidth": 2.0},
    )


# === Object icons ===
def draw_surveyor(ax: Axes, cx: float, cy: float, r: float) -> None:
    """Baseline, two sight lines, and a distant peak."""
    base_y = cy - 0.55 * r
    ax.plot(
        [cx - r, cx + 0.2 * r],
        [base_y, base_y],
        color=METHOD_COLORS["geometry"],
        linewidth=2.2,
        solid_capstyle="round",
    zorder=6)
    for x in (cx - r, cx + 0.2 * r):
        ax.plot([x, x], [base_y - 0.08 * r, base_y + 0.08 * r],
                color=METHOD_COLORS["geometry"], linewidth=2.2, zorder=6)
    peak = (cx + 0.85 * r, cy + 0.75 * r)
    ax.add_patch(
        Polygon(
            [
                (peak[0] - 0.35 * r, base_y),
                (peak[0], peak[1]),
                (peak[0] + 0.3 * r, base_y),
            ],
            closed=True,
            facecolor=INK_FAINT,
            edgecolor=INK_DIM,
            linewidth=1.0,
        zorder=6)
    )
    for x in (cx - r, cx + 0.2 * r):
        ax.plot(
            [x, peak[0]],
            [base_y, peak[1]],
            color=INK_DIM,
            linewidth=1.0,
            linestyle=(0, (4, 3)),
        zorder=6)


def draw_earth_shadows(ax: Axes, cx: float, cy: float, r: float) -> None:
    """Earth with two gnomons and incoming parallel sun rays."""
    earth_r = 0.62 * r
    ax.add_patch(
        Circle((cx - 0.15 * r, cy), earth_r, facecolor="#1B4F72",
               edgecolor=METHOD_COLORS["geometry"], linewidth=1.6, zorder=6)
    )
    for angle_deg in (18, 52):
        angle = np.radians(angle_deg)
        base = np.array([cx - 0.15 * r + earth_r * np.cos(angle),
                         cy + earth_r * np.sin(angle)])
        tip = np.array([cx - 0.15 * r + 1.32 * earth_r * np.cos(angle),
                        cy + 1.32 * earth_r * np.sin(angle)])
        ax.plot([base[0], tip[0]], [base[1], tip[1]], color=INK,
                linewidth=2.0, solid_capstyle="round", zorder=6)
    for offset in (-0.3, 0.05, 0.4):
        y = cy + offset * r
        ax.annotate(
            "",
            xy=(cx + 0.45 * r, y),
            xytext=(cx + 1.05 * r, y),
            arrowprops={
                "arrowstyle": "-|>",
                "color": METHOD_COLORS["radar"],
                "linewidth": 1.3,
            },
        zorder=6)


def draw_moon(ax: Axes, cx: float, cy: float, r: float) -> None:
    """Half-lit Moon with craters."""
    moon_r = 0.72 * r
    ax.add_patch(Circle((cx, cy), moon_r, facecolor="#2A3245",
                        edgecolor=INK_DIM, linewidth=1.2, zorder=6))
    ax.add_patch(Wedge((cx, cy), moon_r, 90, 270, facecolor="#D8DCE8",
                       edgecolor="none", zorder=6))
    for dx, dy, cr in ((-0.3, 0.28, 0.11), (-0.42, -0.18, 0.08),
                       (-0.14, -0.38, 0.09)):
        ax.add_patch(Circle((cx + dx * moon_r, cy + dy * moon_r),
                            cr * moon_r, facecolor="#AEB4C6",
                            edgecolor="none", zorder=6))


def draw_elongation(ax: Axes, cx: float, cy: float, r: float) -> None:
    """Sun, Earth, and Venus at greatest elongation with the angle marked."""
    sun = (cx - 0.55 * r, cy + 0.45 * r)
    earth = (cx - 0.55 * r, cy - 0.62 * r)
    venus = (cx + 0.62 * r, cy + 0.18 * r)
    ax.add_patch(Circle(sun, 0.24 * r, facecolor="#F5C563",
                        edgecolor="none", zorder=6))
    ax.add_patch(Circle(earth, 0.13 * r, facecolor="#1B4F72",
                        edgecolor=INK_DIM, linewidth=0.8, zorder=6))
    ax.add_patch(Circle(venus, 0.10 * r, facecolor="#E8DCC0",
                        edgecolor="none", zorder=6))
    for target in (sun, venus):
        ax.plot([earth[0], target[0]], [earth[1], target[1]],
                color=INK_DIM, linewidth=1.0, linestyle=(0, (4, 3)), zorder=6)
    ax.plot([sun[0], venus[0]], [sun[1], venus[1]], color=INK_FAINT,
            linewidth=0.9, zorder=6)
    ax.text(earth[0] + 0.18 * r, earth[1] + 0.34 * r, "46°",
            fontsize=11, family=SANS_FAMILY, color=INK, ha="left", zorder=6)


def draw_transit(ax: Axes, cx: float, cy: float, r: float) -> None:
    """Venus silhouetted against the Sun's disk."""
    sun_r = 0.68 * r
    ax.add_patch(Circle((cx, cy), sun_r, facecolor="#F5C563",
                        edgecolor="#F8DFA0", linewidth=1.4, zorder=6))
    chord_y = cy + 0.3 * sun_r
    half = np.sqrt(sun_r**2 - (0.3 * sun_r) ** 2)
    ax.plot([cx - half, cx + half], [chord_y, chord_y], color="#B98A3C",
            linewidth=1.0, linestyle=(0, (3, 3)), zorder=6)
    ax.add_patch(Circle((cx - 0.25 * sun_r, chord_y), 0.09 * sun_r,
                        facecolor="#151E38", edgecolor="none", zorder=6))


def draw_parallax_star(ax: Axes, cx: float, cy: float, r: float) -> None:
    """Earth's orbit as a baseline, sight lines crossing at a double star."""
    orbit_y = cy - 0.55 * r
    ax.add_patch(
        Ellipse((cx, orbit_y), 1.5 * r, 0.42 * r, facecolor="none",
                edgecolor=INK_FAINT, linewidth=1.0, zorder=6)
    )
    ax.add_patch(Circle((cx, orbit_y + 0.02 * r), 0.07 * r,
                        facecolor="#F5C563", edgecolor="none", zorder=6))
    earth_a = (cx - 0.75 * r, orbit_y)
    earth_b = (cx + 0.75 * r, orbit_y)
    for pos in (earth_a, earth_b):
        ax.add_patch(Circle(pos, 0.075 * r, facecolor="#1B4F72",
                            edgecolor=INK_DIM, linewidth=0.8, zorder=6))
    star = (cx, cy + 0.72 * r)
    for pos in (earth_a, earth_b):
        ax.plot([pos[0], star[0]], [pos[1], star[1]], color=INK_DIM,
                linewidth=1.0, linestyle=(0, (4, 3)), zorder=6)
    ax.add_patch(Circle((star[0] - 0.07 * r, star[1]), 0.09 * r,
                        facecolor="#F2B05E", edgecolor="none", zorder=6))
    ax.add_patch(Circle((star[0] + 0.1 * r, star[1] + 0.05 * r), 0.065 * r,
                        facecolor="#E8955A", edgecolor="none", zorder=6))


def star_polygon(cx: float, cy: float, outer: float, inner: float,
                 points: int = 5) -> list[tuple[float, float]]:
    """Vertices of a star polygon centered at (cx, cy)."""
    vertices = []
    for i in range(2 * points):
        radius = outer if i % 2 == 0 else inner
        angle = np.pi / 2 + i * np.pi / points
        vertices.append((cx + radius * np.cos(angle),
                         cy + radius * np.sin(angle)))
    return vertices


def draw_cepheid(ax: Axes, cx: float, cy: float, r: float) -> None:
    """Pulsing star above its sawtooth light curve."""
    star_y = cy + 0.35 * r
    color = METHOD_COLORS["cepheid"]
    ax.add_patch(Polygon(star_polygon(cx, star_y, 0.3 * r, 0.13 * r),
                         closed=True, facecolor="#F5E9A8",
                         edgecolor="none", zorder=6))
    for ring, alpha in ((0.45, 0.7), (0.6, 0.4), (0.75, 0.2)):
        ax.add_patch(Circle((cx, star_y), ring * r, facecolor="none",
                            edgecolor=color, linewidth=1.2, alpha=alpha,
                            linestyle=(0, (3, 3))))
    # Miniature light curve: fast rise, slow decline, two periods.
    t = np.linspace(0, 2, 200)
    phase = t % 1.0
    brightness = np.where(phase < 0.25, phase / 0.25,
                          1.0 - (phase - 0.25) / 0.75)
    curve_x = cx - 0.85 * r + t * 0.85 * r
    curve_y = cy - 0.85 * r + brightness * 0.38 * r
    ax.plot(curve_x, curve_y, color=color, linewidth=1.8, zorder=6)


def draw_spiral_galaxy(ax: Axes, cx: float, cy: float, r: float,
                       seed: int = 7) -> None:
    """Stylized two-armed logarithmic spiral galaxy."""
    rng = np.random.default_rng(seed)
    for arm_phase in (0.0, np.pi):
        theta = np.linspace(0.4, 3.1 * np.pi / 2 + 1.4, 120)
        radius = 0.16 * r * np.exp(0.42 * theta)
        radius = np.clip(radius, 0, 0.95 * r)
        x = cx + radius * np.cos(theta + arm_phase)
        y = cy + 0.62 * radius * np.sin(theta + arm_phase)
        for i in range(len(theta) - 1):
            fade = 1.0 - i / len(theta)
            ax.plot(x[i : i + 2], y[i : i + 2], color="#B9C4E8",
                    linewidth=2.6 * fade + 0.4, alpha=0.55 * fade + 0.1,
                    solid_capstyle="round", zorder=6)
    for core_r, alpha in ((0.3, 0.35), (0.2, 0.6), (0.1, 1.0)):
        ax.add_patch(Ellipse((cx, cy), 2 * core_r * r, 1.3 * core_r * r,
                             facecolor="#F5E9C8", edgecolor="none",
                             alpha=alpha, zorder=6))
    dots = rng.uniform(-0.85, 0.85, (26, 2)) * r
    keep = np.hypot(dots[:, 0], dots[:, 1] / 0.62) < 0.9 * r
    ax.scatter(cx + dots[keep, 0], cy + 0.62 * dots[keep, 1] + 0.0,
               s=1.6, color="#E5EAF8", alpha=0.8, linewidths=0, zorder=6)


def draw_supernova_galaxy(ax: Axes, cx: float, cy: float, r: float) -> None:
    """Spiral galaxy with a Type Ia starburst on one arm."""
    draw_spiral_galaxy(ax, cx - 0.08 * r, cy, 0.82 * r, seed=11)
    burst = (cx + 0.62 * r, cy + 0.42 * r)
    color = METHOD_COLORS["supernova"]
    ax.add_patch(Polygon(star_polygon(*burst, 0.3 * r, 0.08 * r, points=8),
                         closed=True, facecolor="#FFFFFF",
                         edgecolor=color, linewidth=1.0, zorder=6))
    ax.add_patch(Circle(burst, 0.4 * r, facecolor="none", edgecolor=color,
                        linewidth=1.1, alpha=0.5, zorder=6))


def draw_quasar(ax: Axes, cx: float, cy: float, r: float) -> None:
    """Quasar core with jet, above a wave stretching toward the red end."""
    core = (cx - 0.1 * r, cy + 0.4 * r)
    for glow_r, alpha in ((0.34, 0.25), (0.22, 0.5), (0.11, 1.0)):
        ax.add_patch(Circle(core, glow_r * r, facecolor="#EAF0FF",
                            edgecolor="none", alpha=alpha, zorder=6))
    ax.plot([core[0] + 0.12 * r, core[0] + 0.85 * r],
            [core[1] + 0.12 * r, core[1] + 0.55 * r],
            color="#9BB2E8", linewidth=2.0, solid_capstyle="round",
            alpha=0.85, zorder=6)
    # Stretching wave: wavelength grows left to right.
    t = np.linspace(0, 1, 300)
    phase = 26.0 * (1.0 - np.exp(-1.35 * t)) / 1.35
    wave_x = cx - 0.9 * r + t * 1.8 * r
    wave_y = cy - 0.55 * r + 0.16 * r * np.sin(phase)
    ax.plot(wave_x, wave_y, color=METHOD_COLORS["redshift"], linewidth=1.8, zorder=6)


OBJECT_ICONS = {
    "surveyor": draw_surveyor,
    "earth_shadows": draw_earth_shadows,
    "moon": draw_moon,
    "elongation": draw_elongation,
    "transit": draw_transit,
    "parallax_star": draw_parallax_star,
    "cepheid": draw_cepheid,
    "supernova_galaxy": draw_supernova_galaxy,
    "quasar": draw_quasar,
}


# === Method icons ===
def draw_method_icon(ax: Axes, method: str, cx: float, cy: float,
                     r: float) -> None:
    """Small silhouette-legible glyph for a measurement method."""
    color = METHOD_COLORS[method]
    if method == "geometry":
        ax.add_patch(Polygon([(cx - r, cy - 0.7 * r), (cx + r, cy - 0.7 * r),
                              (cx + 0.55 * r, cy + 0.8 * r)], closed=True,
                             facecolor="none", edgecolor=color,
                             linewidth=1.8, zorder=6))
    elif method == "parallax":
        ax.add_patch(Polygon([(cx - r, cy - 0.75 * r),
                              (cx + r, cy - 0.75 * r),
                              (cx, cy + 0.85 * r)], closed=True,
                             facecolor="none", edgecolor=color,
                             linewidth=1.8, zorder=6))
        ax.add_patch(Circle((cx, cy + 0.85 * r), 0.16 * r, facecolor=color,
                            edgecolor="none", zorder=6))
    elif method == "cepheid":
        ax.add_patch(Polygon(star_polygon(cx, cy, 0.5 * r, 0.22 * r),
                             closed=True, facecolor=color, edgecolor="none", zorder=6))
        ax.add_patch(Circle((cx, cy), 0.85 * r, facecolor="none",
                            edgecolor=color, linewidth=1.2,
                            linestyle=(0, (2, 2))))
    elif method == "supernova":
        ax.add_patch(Polygon(star_polygon(cx, cy, 0.9 * r, 0.25 * r,
                                          points=8), closed=True,
                             facecolor=color, edgecolor="none", zorder=6))
    elif method == "redshift":
        t = np.linspace(0, 1, 200)
        phase = 22.0 * (1.0 - np.exp(-1.3 * t)) / 1.3
        ax.plot(cx - r + t * 2 * r, cy + 0.5 * r * np.sin(phase),
                color=color, linewidth=1.8, zorder=6)
    elif method == "radar":
        ax.annotate("", xy=(cx + 0.9 * r, cy + 0.35 * r),
                    xytext=(cx - 0.9 * r, cy + 0.35 * r),
                    arrowprops={"arrowstyle": "-|>", "color": color,
                                "linewidth": 1.6}, zorder=6)
        ax.annotate("", xy=(cx - 0.9 * r, cy - 0.35 * r),
                    xytext=(cx + 0.9 * r, cy - 0.35 * r),
                    arrowprops={"arrowstyle": "-|>", "color": color,
                                "linewidth": 1.6}, zorder=6)


def draw_crosscheck_badge(ax: Axes, cx: float, cy: float,
                          r: float = 0.16) -> None:
    """Two overlapping check marks in a circle: measured two ways."""
    ax.add_patch(Circle((cx, cy), r, facecolor=SKY_BOTTOM,
                        edgecolor=ARC_COLOR, linewidth=1.6, zorder=6))
    for offset, color in ((-0.045, ARC_COLOR), (0.045, INK)):
        check_x = np.array([-0.45, -0.1, 0.5]) * r + cx + offset * r
        check_y = np.array([0.0, -0.38, 0.38]) * r + cy
        ax.plot(check_x, check_y, color=color, linewidth=1.7,
                solid_capstyle="round", zorder=7)


# === Rung cards ===
def draw_rung(ax: Axes, rung: Rung, index: int) -> None:
    """One rung card: badge, object icon, name, one-liner, caption."""
    cy = rung_center_y(index)
    color = METHOD_COLORS[rung.method]
    card = FancyBboxPatch(
        (CARD_LEFT, cy - CARD_HEIGHT / 2),
        CARD_RIGHT - CARD_LEFT,
        CARD_HEIGHT,
        boxstyle="round,pad=0,rounding_size=0.12",
        facecolor=CARD_FACE,
        edgecolor=CARD_EDGE,
        linewidth=1.2,
        zorder=4,
    )
    ax.add_patch(card)
    ax.plot([CARD_LEFT, CARD_LEFT],
            [cy - CARD_HEIGHT / 2 + 0.12, cy + CARD_HEIGHT / 2 - 0.12],
            color=color, linewidth=4.0, zorder=5, solid_capstyle="round")

    # Leader line and marker at the rung's true log-scale position.
    y_true = distance_to_y(rung.distance_m)
    ax.plot([SPINE_X, CARD_LEFT], [y_true, cy], color=INK_FAINT,
            linewidth=1.0, zorder=3)
    ax.add_patch(Circle((SPINE_X, y_true), 0.075, facecolor=color,
                        edgecolor=INK, linewidth=1.0, zorder=5))

    # Number badge: the guide's handle ("rung 6").
    badge_x = CARD_LEFT + 0.55
    ax.add_patch(Circle((badge_x, cy), 0.34, facecolor=SKY_BOTTOM,
                        edgecolor=INK, linewidth=2.0, zorder=5))
    ax.text(badge_x, cy - 0.01, str(rung.number), ha="center", va="center",
            fontsize=BADGE_NUMBER_SIZE, fontweight="bold",
            family=SANS_FAMILY, color=INK, zorder=6)

    # Object icon.
    icon_cx = CARD_LEFT + 1.85
    OBJECT_ICONS[rung.icon](ax, icon_cx, cy, 0.62)

    # Text column.
    text_x = CARD_LEFT + 2.95
    top_y = cy + CARD_HEIGHT / 2 - 0.30
    ax.text(text_x, top_y, rung.title, ha="left", va="center",
            fontsize=RUNG_NAME_SIZE, fontweight="bold", family=SANS_FAMILY,
            color=INK, zorder=6)
    ax.text(CARD_RIGHT - 0.30, top_y, rung.distance_label, ha="right",
            va="center", fontsize=DISTANCE_SIZE, fontweight="bold",
            family=SANS_FAMILY, color=color, zorder=6)
    ax.text(text_x, top_y - 0.40, f"{rung.one_liner}   ·   {rung.years}",
            ha="left", va="center", fontsize=ONE_LINER_SIZE,
            family=SANS_FAMILY, color=INK_DIM, zorder=6)
    caption = textwrap.fill(rung.caption, width=88)
    ax.text(text_x, top_y - 0.68, caption, ha="left", va="top",
            fontsize=CAPTION_SIZE, family=SERIF_FAMILY, color=INK,
            linespacing=1.35, zorder=6)

    # Method icon at bottom-right of the card.
    draw_method_icon(ax, rung.method, CARD_RIGHT - 0.45, cy - CARD_HEIGHT / 2
                     + 0.32, 0.14)

    # Radar/laser reinforcement bolt.
    if rung.bolt is not None:
        bolt_x = CARD_LEFT + 0.55
        bolt_y = cy - CARD_HEIGHT / 2 + 0.24
        draw_method_icon(ax, "radar", bolt_x, bolt_y, 0.10)
        ax.text(bolt_x + 0.22, bolt_y, rung.bolt, ha="left", va="center",
                fontsize=11, family=SANS_FAMILY,
                color=METHOD_COLORS["radar"], zorder=6)


def draw_crosslinks(ax: Axes) -> None:
    """Cross-check arcs in the gutter between the spine and the cards."""
    for low, high in CROSSLINKS:
        y_low = rung_center_y(low - 1)
        y_high = rung_center_y(high - 1)
        x = CARD_LEFT - 0.02
        arc = FancyArrowPatch(
            (x, y_low + 0.35),
            (x, y_high - 0.35),
            connectionstyle="arc3,rad=0.55",
            arrowstyle="-",
            color=ARC_COLOR,
            linewidth=2.2,
            zorder=5,
        )
        ax.add_patch(arc)
        draw_crosscheck_badge(ax, x, y_low + 0.35)
        draw_crosscheck_badge(ax, x, y_high - 0.35)


# === Timeline strip ===
def draw_timeline(ax: Axes) -> None:
    """Chronological strip along the left edge, bottom-up."""
    top = AXIS_Y_TOP + 0.1
    bottom = AXIS_Y_BOTTOM
    ax.text(TIMELINE_X, top + 0.55, "A LADDER BUILT\nOVER 2,300 YEARS",
            ha="left", va="center", fontsize=15, fontweight="bold",
            family=SANS_FAMILY, color=INK, linespacing=1.2)
    rail_x = TIMELINE_X + 0.06
    ax.plot([rail_x, rail_x], [bottom, top], color=INK_FAINT, linewidth=1.4)
    count = len(TIMELINE)
    for i, (year, event) in enumerate(TIMELINE):
        y = bottom + (i + 0.5) * (top - bottom) / count
        ax.add_patch(Circle((rail_x, y), 0.045, facecolor=INK_DIM,
                            edgecolor="none"))
        ax.text(rail_x + 0.16, y + 0.115, year, ha="left", va="center",
                fontsize=TIMELINE_SIZE, fontweight="bold",
                family=SANS_FAMILY, color=INK)
        ax.text(rail_x + 0.16, y - 0.115,
                textwrap.fill(event, width=30), ha="left", va="center",
                fontsize=TIMELINE_SIZE, family=SERIF_FAMILY, color=INK_DIM,
                linespacing=1.15)


# === Bottom band: legend, linear-scale inset, credits ===
def draw_legend(ax: Axes) -> None:
    """Method icon key plus the cross-check and radar badge explanations."""
    y = 2.15
    ax.text(0.55, y + 0.42, "HOW EACH DISTANCE IS MEASURED", ha="left",
            va="center", fontsize=14, fontweight="bold", family=SANS_FAMILY,
            color=INK)
    entries = ["geometry", "parallax", "cepheid", "supernova", "redshift"]
    x = 0.65
    for method in entries:
        draw_method_icon(ax, method, x, y, 0.13)
        label = METHOD_NAMES[method]
        ax.text(x + 0.24, y, label, ha="left", va="center",
                fontsize=LEGEND_SIZE, family=SANS_FAMILY, color=INK)
        x += 0.5 + 0.095 * len(label)
    y2 = y - 0.52
    draw_crosscheck_badge(ax, 0.65, y2, r=0.13)
    ax.text(0.91, y2, "= measured two independent ways — the rungs agree",
            ha="left", va="center", fontsize=LEGEND_SIZE,
            family=SANS_FAMILY, color=INK)
    draw_method_icon(ax, "radar", 7.6, y2, 0.11)
    ax.text(7.85, y2, "= radar / laser echo confirms the geometry",
            ha="left", va="center", fontsize=LEGEND_SIZE,
            family=SANS_FAMILY, color=INK)


def draw_linear_inset(ax: Axes) -> None:
    """Why the axis is logarithmic: the true linear scale, in one line."""
    left, right = 11.9, 17.45
    y = 2.15
    ax.text(left, y + 0.42, "WHY POWERS OF TEN?", ha="left", va="center",
            fontsize=14, fontweight="bold", family=SANS_FAMILY, color=INK)
    ax.plot([left, right], [y, y], color=INK_DIM, linewidth=1.6,
            solid_capstyle="round")
    # To linear scale, rungs 1-8 all fall within a hair of the left end.
    for rung in RUNGS[:-1]:
        x = left + (rung.distance_m / RUNGS[-1].distance_m) * (right - left)
        ax.plot([x, x], [y - 0.06, y + 0.06],
                color=METHOD_COLORS[rung.method], linewidth=1.4)
    ax.add_patch(Circle((right, y), 0.05,
                        facecolor=METHOD_COLORS["redshift"],
                        edgecolor="none"))
    ax.text(right, y - 0.22, "3C 273", ha="right", va="center", fontsize=11,
            family=SANS_FAMILY, color=INK_DIM)
    ax.text(left, y - 0.5,
            textwrap.fill(
                "Drawn to true scale, rungs 1–8 crowd into less than a "
                "hair's width at the left end. Only a ladder of tenfold "
                "steps can hold the whole climb on one page.", width=68),
            ha="left", va="top", fontsize=CAPTION_SIZE, family=SERIF_FAMILY,
            color=INK, linespacing=1.35)


def draw_footer(ax: Axes, version: int | None) -> None:
    """Credits line."""
    version_text = f" · v{version:02d}" if version is not None else ""
    ax.text(TRIM_WIDTH_IN / 2, 0.45,
            f"Heide Observatory · generated with matplotlib{version_text}",
            ha="center", va="center", fontsize=CREDIT_SIZE,
            family=SANS_FAMILY, color=INK_FAINT)


# === Assembly and export ===
def next_version() -> int:
    """Next unused version number in the output directory."""
    existing = sorted(OUTPUT_DIR.glob(f"{OUTPUT_STEM}_v*.pdf"))
    if not existing:
        return 1
    last = existing[-1].stem.rsplit("_v", 1)[-1]
    return int(last) + 1


def build_poster(version: int | None) -> Figure:
    """Assemble the full poster figure."""
    plt.rcParams.update({
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "font.family": SANS_FAMILY,
        "mathtext.fontset": "custom",
        "mathtext.rm": SANS_FAMILY[0],
        "mathtext.it": SANS_FAMILY[0],
        "mathtext.bf": f"{SANS_FAMILY[0]}:bold",
        "svg.fonttype": "none",
    })
    figure, ax = create_poster_figure()
    draw_background(ax)
    draw_title_block(ax)
    draw_distance_axis(ax)
    for index, rung in enumerate(RUNGS):
        draw_rung(ax, rung, index)
    draw_crosslinks(ax)
    draw_timeline(ax)
    draw_legend(ax)
    draw_linear_inset(ax)
    draw_footer(ax, version)
    return figure


def export_poster(figure: Figure, version: int) -> list[Path]:
    """Write the versioned PDF master and 300-dpi PNG."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    paths = []
    for suffix, kwargs in ((".pdf", {}), (".png", {"dpi": POSTER_DPI})):
        path = OUTPUT_DIR / f"{OUTPUT_STEM}_v{version:02d}{suffix}"
        figure.savefig(path, **kwargs)
        paths.append(path)
    return paths


def export_preview(figure: Figure) -> Path:
    """Write the fixed-name preview PNG for rapid iteration."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / f"{OUTPUT_STEM}_preview.png"
    figure.savefig(path, dpi=PREVIEW_DPI)
    return path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate the cosmic distance ladder poster.")
    parser.add_argument("--preview", action="store_true",
                        help="write only the fixed-name preview PNG")
    arguments = parser.parse_args()
    if arguments.preview:
        figure = build_poster(version=None)
        path = export_preview(figure)
        print(f"Preview written to {path}")
    else:
        version = next_version()
        figure = build_poster(version)
        for path in export_poster(figure, version):
            print(f"Wrote {path}")
    plt.close("all")


if __name__ == "__main__":
    main()
