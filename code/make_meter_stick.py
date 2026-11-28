"""Generate engraving SVGs for a four-faced "unit fractions" meter stick.

Each face of a square-prism meter stick carries one theme of length units, and
every lane marks whole multiples of one unit brought down to the human scale of
a meter by a power of ten, labelled with that power and its SI prefix name:

1. US customary: inch, foot (with the yard), 10^-4 mile, 10^-4 nautical mile.
2. Metric: millimeter, centimeter, decimeter.
3. Astronomical distances: light-nanosecond, pico-AU, atto-parsec,
   atto-light-year.
4. Astronomical radii: nano-solar-radius, 100 nano-Earth-radii,
   nano-lunar-distance.

SI has no prefix for 10^-4 or 10^-7 and forbids compound prefixes, so those
marks are named as 100 times the nearest prefix (100 micro-miles, 100
nano-Earth-radii).

Constants (all exact by definition unless noted):
    Astronomical unit: 149,597,870,700 m (IAU 2012 Resolution B2).
    Speed of light: 299,792,458 m/s (SI definition).
    Parsec: (648,000 / pi) AU (IAU 2015 Resolution B2).
    Light-year: Julian year (365.25 d of 86,400 s) times c (IAU).
    Nominal solar radius: 695,700 km (IAU 2015 Resolution B3).
    Mean Earth radius: 6,371.0 km (IUGG mean radius; rounded value).
    Lunar distance: 384,400 km (conventional mean Earth-Moon distance).
    Inch 25.4 mm, mile 1,609.344 m, nautical mile 1,852 m (exact).

Output class: design artifact, not a production master. Engraving geometry is
black (#000000); guide geometry (section outline and section name) is blue
(#0000FF) and should be mapped to a non-output layer in the laser software.
Live SVG text (including superscripts and the solar and Earth symbols) must be
checked in the laser software or converted to paths before production.

Usage:
    python3 code/make_meter_stick.py --out-dir /path/to/output
    python3 code/make_meter_stick.py --out-dir out --section-length-mm 250
"""

from __future__ import annotations

import argparse
import math
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape

AU_M = 149_597_870_700.0
SPEED_OF_LIGHT_M_S = 299_792_458.0
PARSEC_M = 648_000.0 / math.pi * AU_M
JULIAN_YEAR_S = 365.25 * 86_400.0
LIGHT_YEAR_M = JULIAN_YEAR_S * SPEED_OF_LIGHT_M_S
SOLAR_RADIUS_M = 695_700_000.0
EARTH_RADIUS_M = 6_371_000.0
LUNAR_DISTANCE_M = 384_400_000.0
INCH_M = 0.0254
FOOT_M = 12 * INCH_M
YARD_M = 3 * FOOT_M
MILE_M = 1_609.344
NAUTICAL_MILE_M = 1_852.0

MM_PER_M = 1000.0
DEFAULT_STICK_LENGTH_MM = 1000.0
DEFAULT_FACE_WIDTH_MM = 25.4
ENGRAVE_COLOR = "#000000"
GUIDE_COLOR = "#0000FF"
FONT_FAMILY = "Helvetica, Arial, sans-serif"
TICK_STROKE_MM = 0.2
TICK_LENGTH_MM = {"major": 2.4, "mid": 1.6, "minor": 1.0}
NUMBER_FONT_MM = 1.6
LABEL_FONT_MM = 1.8
NUMBER_OFFSET_MM = 0.4
LANE_TOP_PAD_MM = 0.0
TICK_LABEL_GAP_MM = 0.8
LANE_BOTTOM_PAD_MM = 0.6
LABEL_START_MM = 1.0
TEXT_WIDTH_FACTOR = 0.58
CLEARANCE_MM = 0.3
PREVIEW_PX_PER_MM = 8


@dataclass(frozen=True)
class Lane:
    """One row of graduations: whole multiples of a unit along the stick.

    `subdivisions` maps a tick class to how many parts one unit is divided into
    for that class (e.g. {"mid": 2, "minor": 4} gives half and quarter ticks).
    `number_every` numbers every Nth whole unit; 0 disables numbering.
    `extra_marks` are (position_mm, text) pairs drawn as major ticks.
    """

    label: str
    unit_mm: float
    subdivisions: dict = field(default_factory=dict)
    number_every: int = 1
    major_every: int = 1
    mid_every: int = 0
    extra_marks: tuple = ()


@dataclass(frozen=True)
class Face:
    number: int
    title: str
    lanes: tuple


@dataclass(frozen=True)
class Tick:
    x_mm: float
    y_top_mm: float
    length_mm: float


@dataclass(frozen=True)
class Text:
    x_mm: float
    baseline_mm: float
    font_mm: float
    content: str
    kind: str

    @property
    def width_mm(self) -> float:
        return TEXT_WIDTH_FACTOR * self.font_mm * len(self.content)

    def box(self) -> tuple[float, float, float, float]:
        top = self.baseline_mm - 0.75 * self.font_mm
        bottom = self.baseline_mm + 0.2 * self.font_mm
        return (self.x_mm, top, self.x_mm + self.width_mm, bottom)


def m_to_mm(length_m: float) -> float:
    return length_m * MM_PER_M


def build_faces() -> tuple[Face, ...]:
    """Return the four faces with their lanes, in engraving order."""
    us_customary = Face(1, "US customary", (
        Lane("inch", m_to_mm(INCH_M), {"mid": 2, "minor": 4}),
        Lane("foot", m_to_mm(FOOT_M), {"minor": 12},
             extra_marks=((m_to_mm(YARD_M), "3 ft = 1 yd"),)),
        Lane("10⁻⁴ mi · 100 micro-miles", m_to_mm(1e-4 * MILE_M),
             {"minor": 10}),
        Lane("10⁻⁴ nmi · 100 micro-nautical-miles",
             m_to_mm(1e-4 * NAUTICAL_MILE_M), {"minor": 10}),
    ))
    metric = Face(2, "Metric", (
        Lane("10⁻² m · centimeter (ticks 10⁻³ m · millimeter)", 10.0,
             {"mid": 2, "minor": 10}),
        Lane("10⁻¹ m · decimeter", 100.0, {"minor": 10}),
    ))
    distances = Face(3, "Astronomical distances", (
        Lane("10⁻⁹ light-second · light-nanosecond",
             m_to_mm(1e-9 * SPEED_OF_LIGHT_M_S), {"minor": 10}),
        Lane("10⁻¹² AU · pico-AU", m_to_mm(1e-12 * AU_M), {"minor": 10}),
        Lane("10⁻¹⁸ pc · atto-parsec", m_to_mm(1e-18 * PARSEC_M),
             number_every=5, major_every=5),
        Lane("10⁻¹⁸ ly · atto-light-year", m_to_mm(1e-18 * LIGHT_YEAR_M),
             number_every=10, major_every=10, mid_every=5),
    ))
    radii = Face(4, "Astronomical radii", (
        Lane("10⁻⁹ R☉ · nano-solar-radius", m_to_mm(1e-9 * SOLAR_RADIUS_M),
             {"minor": 10}),
        Lane("10⁻⁷ R⊕ · 100 nano-Earth-radii",
             m_to_mm(1e-7 * EARTH_RADIUS_M), {"minor": 10}),
        Lane("10⁻⁹ LD · nano-lunar-distance",
             m_to_mm(1e-9 * LUNAR_DISTANCE_M), {"minor": 10}),
    ))
    return (us_customary, metric, distances, radii)


def lane_height_mm() -> float:
    """Vertical space one lane needs: tick zone, gap, label, bottom pad."""
    return (LANE_TOP_PAD_MM + TICK_LENGTH_MM["major"] + TICK_LABEL_GAP_MM
            + LABEL_FONT_MM + LANE_BOTTOM_PAD_MM)


def tick_positions(lane: Lane, stick_length_mm: float) -> list[tuple[float, str, int | None]]:
    """Return (x_mm, tick_class, whole_unit_index or None) for a lane.

    Whole units take precedence over subdivisions at the same position, and no
    tick lies beyond the stick length (within a 1e-9 mm tolerance).
    """
    tolerance = 1e-9
    positions: dict[int, tuple[float, str, int | None]] = {}
    rank = {"major": 0, "mid": 1, "minor": 2}

    def add(x_mm: float, tick_class: str, unit_index: int | None) -> None:
        if x_mm > stick_length_mm + tolerance:
            return
        key = round(x_mm * 1e6)
        existing = positions.get(key)
        if existing is None or rank[tick_class] < rank[existing[1]]:
            positions[key] = (x_mm, tick_class, unit_index)

    whole_count = int(math.floor(stick_length_mm / lane.unit_mm + tolerance))
    for index in range(whole_count + 1):
        if index % lane.major_every == 0:
            tick_class = "major"
        elif lane.mid_every and index % lane.mid_every == 0:
            tick_class = "mid"
        else:
            tick_class = "minor"
        add(index * lane.unit_mm, tick_class, index)
    for tick_class, parts in lane.subdivisions.items():
        step = lane.unit_mm / parts
        count = int(math.floor(stick_length_mm / step + tolerance))
        for index in range(count + 1):
            add(index * step, tick_class, None)
    for x_mm, _ in lane.extra_marks:
        add(x_mm, "major", None)
    return sorted(positions.values())


def number_text(tick_x_mm: float, lane_top_mm: float, content: str,
                stick_length_mm: float) -> Text:
    """Place a tick number right of its tick, or left if it would overrun.

    The baseline sits at the major-tick depth, below the minor ticks, so the
    number clears the subdivision ticks beside it.
    """
    baseline = lane_top_mm + TICK_LENGTH_MM["major"]
    text = Text(tick_x_mm + NUMBER_OFFSET_MM, baseline, NUMBER_FONT_MM,
                content, "number")
    if text.x_mm + text.width_mm > stick_length_mm:
        text = Text(tick_x_mm - NUMBER_OFFSET_MM - text.width_mm, baseline,
                    NUMBER_FONT_MM, content, "number")
    return text


def layout_face(face: Face, stick_length_mm: float) -> tuple[list[Tick], list[Text]]:
    """Place every tick and text of one face in full-stick coordinates."""
    ticks: list[Tick] = []
    texts: list[Text] = []
    height = lane_height_mm()
    for lane_index, lane in enumerate(face.lanes):
        lane_top = lane_index * height + LANE_TOP_PAD_MM
        for x_mm, tick_class, unit_index in tick_positions(lane, stick_length_mm):
            ticks.append(Tick(x_mm, lane_top, TICK_LENGTH_MM[tick_class]))
            numbered = (unit_index is not None and unit_index > 0
                        and lane.number_every
                        and unit_index % lane.number_every == 0)
            marked = any(abs(x_mm - mark_x) < 1e-6
                         for mark_x, _ in lane.extra_marks)
            if numbered and not marked:
                texts.append(number_text(x_mm, lane_top, str(unit_index),
                                         stick_length_mm))
        for x_mm, mark_text in lane.extra_marks:
            if x_mm <= stick_length_mm:
                texts.append(number_text(x_mm, lane_top, mark_text,
                                         stick_length_mm))
        label_baseline = (lane_top + TICK_LENGTH_MM["major"]
                          + TICK_LABEL_GAP_MM + 0.75 * LABEL_FONT_MM)
        texts.append(Text(LABEL_START_MM, label_baseline, LABEL_FONT_MM,
                          lane.label, "label"))
    return ticks, texts


def boxes_overlap(first, second, clearance: float = CLEARANCE_MM) -> bool:
    return not (first[2] + clearance <= second[0]
                or second[2] + clearance <= first[0]
                or first[3] + clearance <= second[1]
                or second[3] + clearance <= first[1])


def fit_problems(face: Face, face_width_mm: float,
                 stick_length_mm: float) -> list[str]:
    """Report lanes that overflow the face and text that collides."""
    problems: list[str] = []
    needed = lane_height_mm() * len(face.lanes)
    if needed > face_width_mm + 1e-9:
        problems.append(
            f"face {face.number}: {len(face.lanes)} lanes need {needed:.1f} mm"
            f" but the face is {face_width_mm:.1f} mm wide")
    ticks, texts = layout_face(face, stick_length_mm)
    tick_boxes = [(tick.x_mm - TICK_STROKE_MM / 2, tick.y_top_mm,
                   tick.x_mm + TICK_STROKE_MM / 2,
                   tick.y_top_mm + tick.length_mm) for tick in ticks]
    text_boxes = [(text, text.box()) for text in texts]
    for text, box in text_boxes:
        if box[2] > stick_length_mm:
            problems.append(f"face {face.number}: '{text.content}' runs past"
                            f" the end of the stick")
    for index, (text, box) in enumerate(text_boxes):
        for other, other_box in text_boxes[index + 1:]:
            if boxes_overlap(box, other_box):
                problems.append(f"face {face.number}: '{text.content}'"
                                f" overlaps '{other.content}'")
        for tick, tick_box in zip(ticks, tick_boxes):
            if boxes_overlap(box, tick_box, clearance=0.0):
                problems.append(f"face {face.number}: '{text.content}'"
                                f" overlaps the tick at {tick.x_mm:.2f} mm")
                break
    return problems


def section_bounds(stick_length_mm: float,
                   section_length_mm: float | None) -> list[tuple[float, float]]:
    """Split the stick into [start, end) sections; the last includes its end."""
    if section_length_mm is None or section_length_mm >= stick_length_mm:
        return [(0.0, stick_length_mm)]
    count = math.ceil(stick_length_mm / section_length_mm - 1e-9)
    return [(index * section_length_mm,
             min((index + 1) * section_length_mm, stick_length_mm))
            for index in range(count)]


def in_section(x_mm: float, start: float, end: float, is_last: bool) -> bool:
    tolerance = 1e-9
    if is_last:
        return start - tolerance <= x_mm <= end + tolerance
    return start - tolerance <= x_mm < end - tolerance


def face_svg(face: Face, face_width_mm: float, stick_length_mm: float,
             start: float, end: float, is_last: bool, section_name: str) -> str:
    """Return SVG text for one face section, in section-local millimeters."""
    width = end - start
    ticks, texts = layout_face(face, stick_length_mm)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.3f}mm"'
        f' height="{face_width_mm:.3f}mm"'
        f' viewBox="0 0 {width:.3f} {face_width_mm:.3f}">',
        f'  <title>Meter stick face {face.number} ({escape(face.title)}),'
        f' {escape(section_name)}</title>',
        f'  <g id="guide" fill="none" stroke="{GUIDE_COLOR}"'
        f' stroke-width="0.1">',
        f'    <rect x="0" y="0" width="{width:.3f}"'
        f' height="{face_width_mm:.3f}"/>',
        f'    <text x="{width - 1:.3f}" y="{face_width_mm - 1:.3f}"'
        f' font-family="{FONT_FAMILY}" font-size="2" fill="{GUIDE_COLOR}"'
        f' stroke="none" text-anchor="end">'
        f'Face {face.number} {escape(section_name)}:'
        f' {start:.1f} to {end:.1f} mm</text>',
        '  </g>',
        f'  <g id="engrave" stroke="{ENGRAVE_COLOR}"'
        f' stroke-width="{TICK_STROKE_MM}" stroke-linecap="butt">',
    ]
    for tick in ticks:
        if in_section(tick.x_mm, start, end, is_last):
            x_local = tick.x_mm - start
            lines.append(
                f'    <line x1="{x_local:.4f}" y1="{tick.y_top_mm:.4f}"'
                f' x2="{x_local:.4f}"'
                f' y2="{tick.y_top_mm + tick.length_mm:.4f}"/>')
    lines.append('  </g>')
    lines.append(f'  <g id="engrave-text" fill="{ENGRAVE_COLOR}"'
                 f' font-family="{FONT_FAMILY}">')
    for text in texts:
        if in_section(text.x_mm, start, end, is_last):
            lines.append(
                f'    <text x="{text.x_mm - start:.4f}"'
                f' y="{text.baseline_mm:.4f}"'
                f' font-size="{text.font_mm}">{escape(text.content)}</text>')
    lines.append('  </g>')
    lines.append('</svg>')
    return "\n".join(lines) + "\n"


def section_seam_problems(face: Face, face_width_mm: float,
                          stick_length_mm: float,
                          bounds: list[tuple[float, float]]) -> list[str]:
    """Report text that starts in one section but runs into the next."""
    problems = []
    _, texts = layout_face(face, stick_length_mm)
    for index, (start, end) in enumerate(bounds):
        is_last = index == len(bounds) - 1
        for text in texts:
            if (in_section(text.x_mm, start, end, is_last)
                    and text.x_mm + text.width_mm > end + 1e-9):
                problems.append(f"face {face.number} section {index + 1}:"
                                f" '{text.content}' crosses the seam at"
                                f" {end:.1f} mm")
    return problems


def preview_svg(faces: tuple[Face, ...], face_width_mm: float,
                stick_length_mm: float) -> str:
    """All four full-length faces stacked, black on white, for inspection."""
    gap = 4.0
    total_height = len(faces) * (face_width_mm + gap)
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg"'
        f' width="{stick_length_mm + 4:.3f}mm" height="{total_height:.3f}mm"'
        f' viewBox="-2 0 {stick_length_mm + 4:.3f} {total_height:.3f}">',
        f'  <rect x="-2" y="0" width="{stick_length_mm + 4:.3f}"'
        f' height="{total_height:.3f}" fill="#FFFFFF"/>',
    ]
    for index, face in enumerate(faces):
        body = face_svg(face, face_width_mm, stick_length_mm, 0.0,
                        stick_length_mm, True, "full length")
        inner = body.split("\n", 2)[2].rsplit("</svg>", 1)[0]
        parts.append(f'  <g transform="translate(0 {index * (face_width_mm + gap):.3f})">')
        parts.append(inner)
        parts.append('  </g>')
    parts.append('</svg>')
    return "\n".join(parts) + "\n"


def write_preview_png(svg_path: Path) -> Path | None:
    """Render the preview SVG to PNG with rsvg-convert, if it is installed."""
    rsvg_convert_path = shutil.which("rsvg-convert")
    if rsvg_convert_path is None:
        print("Skipped preview PNG; rsvg-convert is required.")
        return None
    png_path = svg_path.with_suffix(".png")
    subprocess.run([rsvg_convert_path, "--dpi-x", str(PREVIEW_PX_PER_MM * 25.4),
                    "--dpi-y", str(PREVIEW_PX_PER_MM * 25.4), "-o",
                    str(png_path), str(svg_path)], check=True)
    return png_path


def write_outputs(out_dir: Path, face_width_mm: float, stick_length_mm: float,
                  section_length_mm: float | None,
                  make_preview: bool = True) -> list[str]:
    """Write every face section SVG plus a preview; return fit problems."""
    out_dir.mkdir(parents=True, exist_ok=True)
    faces = build_faces()
    bounds = section_bounds(stick_length_mm, section_length_mm)
    problems: list[str] = []
    for face in faces:
        problems += fit_problems(face, face_width_mm, stick_length_mm)
        if len(bounds) > 1:
            problems += section_seam_problems(face, face_width_mm,
                                              stick_length_mm, bounds)
        for index, (start, end) in enumerate(bounds):
            name = f"section {index + 1} of {len(bounds)}"
            svg = face_svg(face, face_width_mm, stick_length_mm, start, end,
                           index == len(bounds) - 1, name)
            path = out_dir / f"meter_stick_face{face.number}_section{index + 1}.svg"
            path.write_text(svg, encoding="utf-8")
    preview_path = out_dir / "meter_stick_preview.svg"
    preview_path.write_text(preview_svg(faces, face_width_mm, stick_length_mm),
                            encoding="utf-8")
    if make_preview:
        write_preview_png(preview_path)
    return problems


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True,
                        help="Directory for the SVG files.")
    parser.add_argument("--face-width-mm", type=float,
                        default=DEFAULT_FACE_WIDTH_MM,
                        help="Width of one face of the bar (default 25.4).")
    parser.add_argument("--stick-length-mm", type=float,
                        default=DEFAULT_STICK_LENGTH_MM,
                        help="Graduated length (default 1000).")
    parser.add_argument("--section-length-mm", type=float, default=None,
                        help="Split each face into sections no longer than"
                             " this, for the engraver bed (default: one"
                             " full-length section).")
    parser.add_argument("--no-preview-png", action="store_true",
                        help="Skip rendering the preview PNG.")
    return parser.parse_args()


def main() -> None:
    arguments = parse_arguments()
    problems = write_outputs(arguments.out_dir, arguments.face_width_mm,
                             arguments.stick_length_mm,
                             arguments.section_length_mm,
                             make_preview=not arguments.no_preview_png)
    for face in build_faces():
        for lane in face.lanes:
            print(f"face {face.number}  {lane.unit_mm:9.4f} mm  {lane.label}")
    print(f"Lane height {lane_height_mm():.1f} mm")
    if problems:
        print(f"{len(problems)} fit problem(s):")
        for problem in problems:
            print(f"  {problem}")
    else:
        print("No fit problems.")


if __name__ == "__main__":
    main()
