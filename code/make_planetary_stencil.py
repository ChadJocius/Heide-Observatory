"""Generate a planetary diameter and distance stencil as an SVG.

The default output is a B5 white-on-transparent SVG for design iteration. It
packs planet circles scaled by physical diameter and adds an AU ruler that wraps
clockwise around all four edges, where each top or bottom side equals 1 AU. The
generated SVG is intended as a design artifact for eventual laser engraving on
acrylic; text handling, stroke colors, and laser operation mapping still need
confirmation in the target laser software before production.

Data source:
    NASA Planetary Fact Sheet:
    https://nssdc.gsfc.nasa.gov/planetary/factsheet/
"""

from __future__ import annotations

import argparse
import base64
import io
import math
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

AU_KM = 149_597_871.0
DEFAULT_MERCURY_DIAMETER_MM = 5.0
DEFAULT_RULER_BAND_MM = 22.0
DEFAULT_LOGO_SIZE_MM = 42.0
DEFAULT_MINOR_TICK_AU = 0.02
DEFAULT_MAJOR_TICK_AU = 0.10
DEFAULT_LABEL_TICK_AU = 0.5
DEFAULT_STROKE_COLOR = "#FFFFFF"
DEFAULT_FILL_COLOR = "#FFFFFF"
DEFAULT_FONT_FAMILY = "Times New Roman"
RULER_LABEL_FONT_MM = 1.9
CIRCLE_SYMBOL_FONT_MM = 3.2
PREVIEW_PNG_NAME = "planetary_stencil_white_on_black.png"
PLANET_SYMBOL_FONT_SCALE = {
    "♀": 0.70,
    "♂": 0.75,
    "⊕": 1.18,
}


@dataclass(frozen=True)
class PageSpec:
    """Represent a physical page size in millimeters."""

    name: str
    width_mm: float
    height_mm: float

    @property
    def perimeter_mm(self) -> float:
        """Return the rectangular page perimeter in millimeters."""

        return 2.0 * (self.width_mm + self.height_mm)


@dataclass(frozen=True)
class PlanetSpec:
    """Represent the planetary data needed to draw the stencil."""

    name: str
    symbol: str
    diameter_km: float
    semimajor_axis_au: float


@dataclass(frozen=True)
class Rect:
    """Represent an SVG layout rectangle in millimeters."""

    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float

    @property
    def right_mm(self) -> float:
        """Return the right x-coordinate."""

        return self.x_mm + self.width_mm

    @property
    def bottom_mm(self) -> float:
        """Return the bottom y-coordinate."""

        return self.y_mm + self.height_mm


@dataclass(frozen=True)
class RulerPoint:
    """Represent a point on the perimeter and its inward normal."""

    x_mm: float
    y_mm: float
    inward_dx: float
    inward_dy: float
    edge: str


@dataclass(frozen=True)
class RenderMetrics:
    """Represent scale values computed during SVG generation."""

    fit_scale: float
    diameter_scale_mm_per_km: float
    distance_scale_mm_per_km: float | None
    mismatch_factor: float | None


@dataclass(frozen=True)
class PreviewResult:
    """Represent the outcome of optional PNG preview generation."""

    path: Path | None
    message: str | None


PAGE_SPECS = {
    "5x7": PageSpec("5x7", 127.0, 177.8),
    "B5": PageSpec("B5", 176.0, 250.0),
}


def build_planets() -> list[PlanetSpec]:
    """Return planets in solar-system order with NASA fact-sheet values."""

    return [
        PlanetSpec("Mercury", "☿", 4_879.4, 0.387),
        PlanetSpec("Venus", "♀", 12_103.6, 0.723),
        PlanetSpec("Earth", "⊕", 12_756.2, 1.000),
        PlanetSpec("Mars", "♂", 6_792.4, 1.524),
        PlanetSpec("Jupiter", "♃", 142_984.0, 5.204),
        PlanetSpec("Saturn", "♄", 120_536.0, 9.583),
        PlanetSpec("Uranus", "⛢", 51_118.0, 19.191),
        PlanetSpec("Neptune", "♆", 49_528.0, 30.070),
    ]


def build_planetary_diameters_km() -> list[tuple[str, float]]:
    """Return planet names and mean diameters in kilometers."""

    return [(planet.name, planet.diameter_km) for planet in build_planets()]


def build_planetary_symbols() -> list[str]:
    """Return planet symbols in solar-system order."""

    return [planet.symbol for planet in build_planets()]


def compute_scaled_diameters_mm(
    planetary_diameters_km: list[tuple[str, float]],
    mercury_target_mm: float,
) -> list[float]:
    """Scale diameters so Mercury has the specified diameter in millimeters."""

    mercury_km = next(
        (
            diameter_km
            for name, diameter_km in planetary_diameters_km
            if name.lower() == "mercury"
        ),
        None,
    )
    if mercury_km is None:
        raise ValueError("Mercury diameter not found in planetary_diameters_km.")

    scale_mm_per_km = mercury_target_mm / mercury_km
    return [
        diameter_km * scale_mm_per_km
        for _, diameter_km in planetary_diameters_km
    ]


def fit_scale_to_stack_region(
    diameters_mm: list[float],
    region: Rect,
    label_gap_mm: float,
    font_size_mm: float,
    row_gap_mm: float,
) -> float:
    """Return a uniform scale that fits a stacked layout in a region."""

    max_diameter_mm = max(diameters_mm)
    width_scale = min(1.0, region.width_mm / max_diameter_mm)

    label_space_mm = label_gap_mm + font_size_mm
    total_height_mm = (
        sum(diameters_mm)
        + row_gap_mm * (len(diameters_mm) - 1)
        + label_space_mm * len(diameters_mm)
    )
    height_scale = min(1.0, region.height_mm / total_height_mm)
    return min(width_scale, height_scale)


def fit_scale_to_grid_region(
    diameters_mm: list[float],
    region: Rect,
    label_gap_mm: float,
    font_size_mm: float,
    col_gap_mm: float,
    row_gap_mm: float,
    cols: int,
) -> float:
    """Return a uniform scale that fits a grid layout in a region."""

    if cols <= 0:
        raise ValueError("Grid column count must be positive.")

    rows = (len(diameters_mm) + cols - 1) // cols
    cell_width_mm = (region.width_mm - col_gap_mm * (cols - 1)) / cols
    cell_height_mm = (region.height_mm - row_gap_mm * (rows - 1)) / rows
    if cell_width_mm <= 0 or cell_height_mm <= 0:
        raise ValueError("Grid gaps leave no usable cell area.")

    max_diameter_mm = max(diameters_mm)
    label_space_mm = label_gap_mm + font_size_mm
    width_scale = min(1.0, cell_width_mm / max_diameter_mm)
    height_scale = min(1.0, cell_height_mm / (max_diameter_mm + label_space_mm))
    return min(width_scale, height_scale)


def fit_scale_to_page(
    diameters_mm: list[float],
    page: PageSpec,
    margin_mm: float,
    label_gap_mm: float,
    font_size_mm: float,
    row_gap_mm: float,
) -> float:
    """Return a scale for the legacy full-page stacked layout."""

    region = Rect(
        margin_mm,
        margin_mm,
        page.width_mm - 2.0 * margin_mm,
        page.height_mm - 2.0 * margin_mm,
    )
    return fit_scale_to_stack_region(
        diameters_mm,
        region,
        label_gap_mm,
        font_size_mm,
        row_gap_mm,
    )


def fit_scale_to_page_grid(
    diameters_mm: list[float],
    page: PageSpec,
    margin_mm: float,
    label_gap_mm: float,
    font_size_mm: float,
    col_gap_mm: float,
    row_gap_mm: float,
    cols: int,
) -> float:
    """Return a scale for the legacy full-page grid layout."""

    region = Rect(
        margin_mm,
        margin_mm,
        page.width_mm - 2.0 * margin_mm,
        page.height_mm - 2.0 * margin_mm,
    )
    return fit_scale_to_grid_region(
        diameters_mm,
        region,
        label_gap_mm,
        font_size_mm,
        col_gap_mm,
        row_gap_mm,
        cols,
    )


def validate_positive(value: float, name: str) -> None:
    """Raise ValueError unless a numeric setting is positive."""

    if value <= 0:
        raise ValueError(f"{name} must be positive.")


def svg_number(value: float) -> str:
    """Format a numeric SVG value deterministically."""

    return f"{value:.3f}"


def svg_header(page: PageSpec) -> str:
    """Return the SVG root opening tag."""

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{svg_number(page.width_mm)}mm" '
        f'height="{svg_number(page.height_mm)}mm" '
        f'viewBox="0 0 {svg_number(page.width_mm)} '
        f'{svg_number(page.height_mm)}">\n'
    )


def svg_footer() -> str:
    """Return the SVG root closing tag."""

    return "</svg>\n"


def preview_png_path(svg_path: Path) -> Path:
    """Return the standard white-on-black preview path for an SVG output."""

    return svg_path.with_name(PREVIEW_PNG_NAME)


def create_white_on_black_preview(svg_path: Path) -> PreviewResult:
    """Render a white-on-black PNG preview beside the SVG when tools exist."""

    rsvg_convert_path = shutil.which("rsvg-convert")
    magick_path = shutil.which("magick")
    if rsvg_convert_path is None or magick_path is None:
        return PreviewResult(
            None,
            "Skipped preview PNG; rsvg-convert and magick are required.",
        )

    png_path = preview_png_path(svg_path)
    temporary_png_path = png_path.with_name(f".{png_path.stem}.transparent.png")

    try:
        subprocess.run(
            [rsvg_convert_path, "-o", str(temporary_png_path), str(svg_path)],
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            [
                magick_path,
                str(temporary_png_path),
                "-background",
                "black",
                "-alpha",
                "remove",
                str(png_path),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as error:
        return PreviewResult(
            None,
            f"Skipped preview PNG; renderer failed: {error.stderr.strip()}",
        )
    finally:
        temporary_png_path.unlink(missing_ok=True)

    return PreviewResult(png_path, None)


def line_element(
    x1_mm: float,
    y1_mm: float,
    x2_mm: float,
    y2_mm: float,
    stroke_width_mm: float,
    stroke_color: str = DEFAULT_STROKE_COLOR,
    css_class: str | None = None,
) -> str:
    """Return an SVG line element."""

    class_attr = f' class="{escape(css_class)}"' if css_class else ""
    return (
        f'  <line{class_attr} x1="{svg_number(x1_mm)}" '
        f'y1="{svg_number(y1_mm)}" x2="{svg_number(x2_mm)}" '
        f'y2="{svg_number(y2_mm)}" stroke="{stroke_color}" '
        f'stroke-width="{svg_number(stroke_width_mm)}" />\n'
    )


def rect_element(
    rect: Rect,
    stroke_width_mm: float,
    stroke_color: str = DEFAULT_STROKE_COLOR,
    fill_color: str = "none",
    opacity: float | None = None,
    css_class: str | None = None,
) -> str:
    """Return an SVG rectangle element."""

    class_attr = f' class="{escape(css_class)}"' if css_class else ""
    opacity_attr = f' opacity="{svg_number(opacity)}"' if opacity else ""
    return (
        f'  <rect{class_attr} x="{svg_number(rect.x_mm)}" '
        f'y="{svg_number(rect.y_mm)}" width="{svg_number(rect.width_mm)}" '
        f'height="{svg_number(rect.height_mm)}" stroke="{stroke_color}" '
        f'stroke-width="{svg_number(stroke_width_mm)}" fill="{fill_color}"'
        f'{opacity_attr} />\n'
    )


def circle_element(
    cx_mm: float,
    cy_mm: float,
    radius_mm: float,
    stroke_width_mm: float,
    stroke_color: str = DEFAULT_STROKE_COLOR,
) -> str:
    """Return an SVG circle element."""

    return (
        f'  <circle cx="{svg_number(cx_mm)}" cy="{svg_number(cy_mm)}" '
        f'r="{svg_number(radius_mm)}" stroke="{stroke_color}" '
        f'stroke-width="{svg_number(stroke_width_mm)}" fill="none" />\n'
    )


def polygon_element(
    points: list[tuple[float, float]],
    stroke_width_mm: float,
    stroke_color: str = DEFAULT_STROKE_COLOR,
    fill_color: str = "none",
) -> str:
    """Return an SVG polygon element."""

    point_text = " ".join(
        f"{svg_number(x_mm)},{svg_number(y_mm)}"
        for x_mm, y_mm in points
    )
    return (
        f'  <polygon points="{point_text}" stroke="{stroke_color}" '
        f'stroke-width="{svg_number(stroke_width_mm)}" '
        f'fill="{fill_color}" />\n'
    )


def text_element(
    x_mm: float,
    y_mm: float,
    text: str,
    font_size_mm: float,
    fill_color: str = DEFAULT_FILL_COLOR,
    text_anchor: str = "middle",
    dominant_baseline: str = "text-before-edge",
    font_family: str = DEFAULT_FONT_FAMILY,
    font_weight: str | None = None,
) -> str:
    """Return a single SVG text element."""

    weight_attr = f' font-weight="{font_weight}"' if font_weight else ""
    return (
        f'  <text x="{svg_number(x_mm)}" y="{svg_number(y_mm)}" '
        f'fill="{fill_color}" font-family="{escape(font_family)}" '
        f'font-size="{svg_number(font_size_mm)}mm" '
        f'text-anchor="{escape(text_anchor)}" '
        f'dominant-baseline="{escape(dominant_baseline)}"{weight_attr}>'
        f'{escape(text)}</text>\n'
    )


def planet_symbol_font_size(symbol: str, base_font_size_mm: float) -> float:
    """Return a visually normalized font size for a planetary symbol."""

    return base_font_size_mm * PLANET_SYMBOL_FONT_SCALE.get(symbol, 1.0)


def multiline_text_elements(
    x_mm: float,
    y_mm: float,
    lines: list[str],
    font_size_mm: float,
    line_height_mm: float,
    fill_color: str = DEFAULT_FILL_COLOR,
    text_anchor: str = "start",
    font_family: str = "Arial",
) -> list[str]:
    """Return SVG text elements for several pre-wrapped lines."""

    return [
        text_element(
            x_mm=x_mm,
            y_mm=y_mm + index * line_height_mm,
            text=line,
            font_size_mm=font_size_mm,
            fill_color=fill_color,
            text_anchor=text_anchor,
            font_family=font_family,
        )
        for index, line in enumerate(lines)
    ]


def image_element(rect: Rect, href: str) -> str:
    """Return an SVG image element fitted inside a rectangle."""

    return (
        f'  <image x="{svg_number(rect.x_mm)}" y="{svg_number(rect.y_mm)}" '
        f'width="{svg_number(rect.width_mm)}" '
        f'height="{svg_number(rect.height_mm)}" '
        f'preserveAspectRatio="xMidYMid meet" href="{href}" />\n'
    )


def logo_white_on_transparent_data_uri(
    logo_file: Path,
    max_pixels: int = 600,
    contrast: float = 1.4,
) -> str:
    """Return a data URI for the logo recolored as white art on transparency.

    The source logo is black line art on white. Inverting luminance into the
    alpha channel (over solid white pixels) yields white strokes that read on
    both the transparent SVG and the white-on-black PNG preview.
    """

    from PIL import Image
    import numpy as np

    image = Image.open(logo_file).convert("L")
    if max(image.size) > max_pixels:
        scale = max_pixels / max(image.size)
        new_size = (
            max(1, round(image.size[0] * scale)),
            max(1, round(image.size[1] * scale)),
        )
        image = image.resize(new_size, Image.LANCZOS)

    luminance = np.asarray(image, dtype=np.float64)
    alpha = np.clip((255.0 - luminance) * contrast, 0.0, 255.0)
    height, width = alpha.shape
    rgba = np.zeros((height, width, 4), dtype=np.uint8)
    rgba[..., 0:3] = 255
    rgba[..., 3] = alpha.astype(np.uint8)

    buffer = io.BytesIO()
    Image.fromarray(rgba, mode="RGBA").save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def perimeter_point(page: PageSpec, arc_length_mm: float) -> RulerPoint:
    """Map a clockwise perimeter distance to an SVG point and inward normal."""

    perimeter_mm = page.perimeter_mm
    arc_length_mm %= perimeter_mm
    width_mm = page.width_mm
    height_mm = page.height_mm

    if arc_length_mm < width_mm:
        return RulerPoint(arc_length_mm, 0.0, 0.0, 1.0, "top")

    if arc_length_mm < width_mm + height_mm:
        return RulerPoint(
            width_mm,
            arc_length_mm - width_mm,
            -1.0,
            0.0,
            "right",
        )

    if arc_length_mm < 2.0 * width_mm + height_mm:
        return RulerPoint(
            2.0 * width_mm + height_mm - arc_length_mm,
            height_mm,
            0.0,
            -1.0,
            "bottom",
        )

    return RulerPoint(
        0.0,
        2.0 * width_mm + 2.0 * height_mm - arc_length_mm,
        1.0,
        0.0,
        "left",
    )


def marker_diamond_points(
    page: PageSpec,
    point: RulerPoint,
    size_mm: float,
) -> list[tuple[float, float]]:
    """Return diamond points centered just inside a perimeter point."""

    center_x_mm = point.x_mm + point.inward_dx * size_mm
    center_y_mm = point.y_mm + point.inward_dy * size_mm
    half_size_mm = size_mm / 2.0
    center_x_mm = min(
        max(center_x_mm, half_size_mm),
        page.width_mm - half_size_mm,
    )
    center_y_mm = min(
        max(center_y_mm, half_size_mm),
        page.height_mm - half_size_mm,
    )
    return [
        (center_x_mm, center_y_mm - half_size_mm),
        (center_x_mm + half_size_mm, center_y_mm),
        (center_x_mm, center_y_mm + half_size_mm),
        (center_x_mm - half_size_mm, center_y_mm),
    ]


def ruler_label_position(point: RulerPoint, offset_mm: float) -> tuple[float, float]:
    """Return a label position offset inward from a perimeter point."""

    return (
        point.x_mm + point.inward_dx * offset_mm,
        point.y_mm + point.inward_dy * offset_mm,
    )


def ruler_numeric_label_position(
    page: PageSpec,
    point: RulerPoint,
    offset_mm: float,
) -> tuple[float, float, str]:
    """Return a numeric ruler-label position that does not sit on its tick."""

    tangent_offset_mm = 3.0
    x_mm, y_mm = ruler_label_position(point, offset_mm)
    anchor = perimeter_text_anchor(page, point)

    if point.edge == "top":
        if point.x_mm >= page.width_mm - 8.0:
            x_mm -= tangent_offset_mm
            anchor = "end"
        else:
            x_mm += tangent_offset_mm
            anchor = "start"
    elif point.edge == "right":
        y_mm += tangent_offset_mm
        anchor = "end"
    elif point.edge == "bottom":
        if point.x_mm <= 8.0:
            x_mm += tangent_offset_mm
            anchor = "start"
        else:
            x_mm -= tangent_offset_mm
            anchor = "end"
    elif point.edge == "left":
        y_mm -= tangent_offset_mm
        anchor = "start"

    x_mm, y_mm = clamp_label_position(page, x_mm, y_mm, inset_mm=7.0)
    return x_mm, y_mm, anchor


def clamp_label_position(
    page: PageSpec,
    x_mm: float,
    y_mm: float,
    inset_mm: float = 3.0,
) -> tuple[float, float]:
    """Clamp a text label position inside the page."""

    return (
        min(max(x_mm, inset_mm), page.width_mm - inset_mm),
        min(max(y_mm, inset_mm), page.height_mm - inset_mm),
    )


def perimeter_text_anchor(page: PageSpec, point: RulerPoint) -> str:
    """Return a text anchor that keeps perimeter labels inside the page."""

    corner_tolerance_mm = 8.0
    if point.edge == "right":
        return "end"
    if point.edge == "left":
        return "start"
    if point.x_mm <= corner_tolerance_mm:
        return "start"
    if point.x_mm >= page.width_mm - corner_tolerance_mm:
        return "end"
    return "middle"


def logo_rect(page: PageSpec, corner: str, size_mm: float, inset_mm: float) -> Rect:
    """Return the reserved logo rectangle for a page corner."""

    corner = corner.lower()
    if "l" in corner:
        x_mm = inset_mm
    else:
        x_mm = page.width_mm - inset_mm - size_mm

    if "t" in corner:
        y_mm = inset_mm
    else:
        y_mm = page.height_mm - inset_mm - size_mm

    return Rect(x_mm, y_mm, size_mm, size_mm)


def logo_rect_with_margins(
    page: PageSpec,
    corner: str,
    size_mm: float,
    x_margin_mm: float,
    y_margin_mm: float,
) -> Rect:
    """Return a logo rectangle using separate horizontal and vertical margins."""

    corner = corner.lower()
    if "l" in corner:
        x_mm = x_margin_mm
    else:
        x_mm = page.width_mm - x_margin_mm - size_mm

    if "t" in corner:
        y_mm = y_margin_mm
    else:
        y_mm = page.height_mm - y_margin_mm - size_mm

    return Rect(x_mm, y_mm, size_mm, size_mm)


def build_distance_layout(
    page: PageSpec,
    band_mm: float,
    logo_corner: str,
    logo_size_mm: float,
) -> dict[str, Rect]:
    """Return named layout regions for the wrap-around distance-ruler output.

    The ruler, its labels, and the planet distance markers occupy a reserved
    band along every edge. The interior holds the packed planet circles above a
    reserved bottom strip that carries the logo and the scale note.
    """

    interior = Rect(
        band_mm,
        band_mm,
        page.width_mm - 2.0 * band_mm,
        page.height_mm - 2.0 * band_mm,
    )

    logo = logo_rect_with_margins(
        page,
        logo_corner,
        logo_size_mm,
        band_mm,
        band_mm,
    )

    bottom_strip_top_mm = logo.y_mm
    circle_gap_mm = 6.0
    circle_region = Rect(
        interior.x_mm,
        interior.y_mm,
        interior.width_mm,
        bottom_strip_top_mm - circle_gap_mm - interior.y_mm,
    )

    note_gap_mm = 4.0
    note_region = Rect(
        interior.x_mm + 2.0,
        bottom_strip_top_mm + 2.0,
        logo.x_mm - note_gap_mm - (interior.x_mm + 2.0),
        logo_size_mm - 4.0,
    )

    return {
        "circles": circle_region,
        "note": note_region,
        "logo": logo,
    }


@dataclass(frozen=True)
class CirclePlacement:
    """Represent a placed planet circle and its label anchor."""

    center_x_mm: float
    center_y_mm: float
    radius_mm: float
    symbol: str
    label_y_mm: float


def pack_circles(
    diameters_mm: list[float],
    symbols: list[str],
    region: Rect,
    label_space_mm: float,
    label_width_mm: float,
    gap_mm: float,
    row_gap_mm: float,
) -> tuple[list[CirclePlacement], float, float]:
    """Pack circles largest-to-smallest into shelves and return placements.

    Returns the placements plus the packed block width and height. Circles are
    sorted by descending diameter and laid into rows whose width approximates a
    square block, which packs the very different planet sizes more tightly than
    a uniform grid. Each circle's symbol is anchored squarely below it.
    """

    items = sorted(
        (
            (diameter_mm, symbol, max(diameter_mm, label_width_mm))
            for diameter_mm, symbol in zip(diameters_mm, symbols)
        ),
        key=lambda item: -item[0],
    )
    largest_mm = items[0][0]
    total_footprint_mm2 = sum(
        item_width_mm * (diameter_mm + label_space_mm)
        for diameter_mm, _, item_width_mm in items
    )
    target_width_mm = max(largest_mm, math.sqrt(total_footprint_mm2) * 1.25)
    target_width_mm = min(target_width_mm, region.width_mm)

    shelves: list[list[tuple[float, str, float]]] = []
    current: list[tuple[float, str, float]] = []
    current_width_mm = -gap_mm
    for diameter_mm, symbol, item_width_mm in items:
        prospective_mm = current_width_mm + gap_mm + item_width_mm
        if current and prospective_mm > target_width_mm:
            shelves.append(current)
            current = []
            current_width_mm = -gap_mm
        current.append((diameter_mm, symbol, item_width_mm))
        current_width_mm += gap_mm + item_width_mm
    if current:
        shelves.append(current)

    shelf_widths_mm = [
        sum(item_width_mm for _, _, item_width_mm in shelf)
        + gap_mm * (len(shelf) - 1)
        for shelf in shelves
    ]
    shelf_heights_mm = [
        max(diameter_mm for diameter_mm, _, _ in shelf) for shelf in shelves
    ]
    block_width_mm = max(shelf_widths_mm)
    block_height_mm = (
        sum(height_mm + label_space_mm for height_mm in shelf_heights_mm)
        + row_gap_mm * (len(shelves) - 1)
    )

    origin_x_mm = region.x_mm + (region.width_mm - block_width_mm) / 2.0
    origin_y_mm = region.y_mm + max(0.0, (region.height_mm - block_height_mm) / 2.0)

    placements: list[CirclePlacement] = []
    shelf_top_mm = origin_y_mm
    for shelf, shelf_width_mm, shelf_height_mm in zip(
        shelves, shelf_widths_mm, shelf_heights_mm
    ):
        circle_bottom_mm = shelf_top_mm + shelf_height_mm
        x_mm = origin_x_mm + (block_width_mm - shelf_width_mm) / 2.0
        for diameter_mm, symbol, item_width_mm in shelf:
            radius_mm = diameter_mm / 2.0
            center_x_mm = x_mm + item_width_mm / 2.0
            center_y_mm = circle_bottom_mm - radius_mm
            placements.append(
                CirclePlacement(
                    center_x_mm,
                    center_y_mm,
                    radius_mm,
                    symbol,
                    circle_bottom_mm,
                )
            )
            x_mm += item_width_mm + gap_mm
        shelf_top_mm = circle_bottom_mm + label_space_mm + row_gap_mm

    return placements, block_width_mm, block_height_mm


def fit_scale_to_packed_circles(
    diameters_mm: list[float],
    symbols: list[str],
    region: Rect,
    label_space_mm: float,
    label_width_mm: float,
    gap_mm: float,
    row_gap_mm: float,
) -> float:
    """Return the largest packed-circle scale that fits fixed label spacing."""

    low_scale = 0.0
    high_scale = 1.0
    for _ in range(40):
        test_scale = (low_scale + high_scale) / 2.0
        test_diameters_mm = [
            diameter_mm * test_scale for diameter_mm in diameters_mm
        ]
        _, block_width_mm, block_height_mm = pack_circles(
            test_diameters_mm,
            symbols,
            region,
            label_space_mm,
            label_width_mm,
            gap_mm,
            row_gap_mm,
        )
        if (
            block_width_mm <= region.width_mm
            and block_height_mm <= region.height_mm
        ):
            low_scale = test_scale
        else:
            high_scale = test_scale

    return low_scale


def pack_staggered_planet_circles(
    planets: list[PlanetSpec],
    diameters_mm: list[float],
    region: Rect,
    label_space_mm: float,
    label_width_mm: float,
    gap_mm: float,
    row_gap_mm: float,
    stagger_fraction: float = 0.25,
) -> tuple[list[CirclePlacement], float, float]:
    """Pack planets with Jupiter/Saturn staggered above a compact lower band."""

    entries = {
        planet.name: (planet, diameter_mm)
        for planet, diameter_mm in zip(planets, diameters_mm)
    }
    lower_names = ["Uranus", "Neptune", "Mercury", "Venus", "Earth", "Mars"]

    def item_width(name: str) -> float:
        return max(entries[name][1], label_width_mm)

    lower_width_mm = (
        sum(item_width(name) for name in lower_names)
        + gap_mm * (len(lower_names) - 1)
    )
    lower_circle_height_mm = max(entries[name][1] for name in lower_names)
    lower_height_mm = lower_circle_height_mm + label_space_mm

    jupiter, jupiter_diameter_mm = entries["Jupiter"]
    saturn, saturn_diameter_mm = entries["Saturn"]
    jupiter_radius_mm = jupiter_diameter_mm / 2.0
    saturn_radius_mm = saturn_diameter_mm / 2.0
    vertical_offset_mm = stagger_fraction * (
        jupiter_diameter_mm + saturn_diameter_mm
    )
    center_gap_mm = jupiter_radius_mm + saturn_radius_mm + gap_mm
    horizontal_offset_mm = math.sqrt(
        max(0.0, center_gap_mm * center_gap_mm - vertical_offset_mm * vertical_offset_mm)
    )
    top_width_mm = jupiter_radius_mm + horizontal_offset_mm + saturn_radius_mm
    top_height_mm = max(
        jupiter_diameter_mm + label_space_mm,
        jupiter_radius_mm
        + vertical_offset_mm
        + saturn_radius_mm
        + label_space_mm,
    )

    block_width_mm = max(top_width_mm, lower_width_mm)
    block_height_mm = top_height_mm + row_gap_mm + lower_height_mm
    origin_x_mm = region.x_mm + (region.width_mm - block_width_mm) / 2.0
    origin_y_mm = region.y_mm + max(0.0, (region.height_mm - block_height_mm) / 2.0)

    placements = [
        CirclePlacement(
            origin_x_mm + (block_width_mm - top_width_mm) / 2.0 + jupiter_radius_mm,
            origin_y_mm + jupiter_radius_mm,
            jupiter_radius_mm,
            jupiter.symbol,
            origin_y_mm + jupiter_diameter_mm,
        ),
        CirclePlacement(
            origin_x_mm
            + (block_width_mm - top_width_mm) / 2.0
            + jupiter_radius_mm
            + horizontal_offset_mm,
            origin_y_mm + jupiter_radius_mm + vertical_offset_mm,
            saturn_radius_mm,
            saturn.symbol,
            origin_y_mm + jupiter_radius_mm + vertical_offset_mm + saturn_radius_mm,
        ),
    ]

    lower_x_mm = origin_x_mm + (block_width_mm - lower_width_mm) / 2.0
    lower_top_mm = origin_y_mm + top_height_mm + row_gap_mm
    lower_bottom_mm = lower_top_mm + lower_circle_height_mm
    x_mm = lower_x_mm
    for name in lower_names:
        planet, diameter_mm = entries[name]
        width_mm = item_width(name)
        radius_mm = diameter_mm / 2.0
        placements.append(
            CirclePlacement(
                x_mm + width_mm / 2.0,
                lower_bottom_mm - radius_mm,
                radius_mm,
                planet.symbol,
                lower_bottom_mm,
            )
        )
        x_mm += width_mm + gap_mm

    return placements, block_width_mm, block_height_mm


def fit_scale_to_staggered_planet_circles(
    planets: list[PlanetSpec],
    diameters_mm: list[float],
    region: Rect,
    label_space_mm: float,
    label_width_mm: float,
    gap_mm: float,
    row_gap_mm: float,
) -> float:
    """Return the largest scale for the staggered distance-stencil layout."""

    low_scale = 0.0
    high_scale = 1.0
    for _ in range(40):
        test_scale = (low_scale + high_scale) / 2.0
        test_diameters_mm = [
            diameter_mm * test_scale for diameter_mm in diameters_mm
        ]
        _, block_width_mm, block_height_mm = pack_staggered_planet_circles(
            planets,
            test_diameters_mm,
            region,
            label_space_mm,
            label_width_mm,
            gap_mm,
            row_gap_mm,
        )
        if (
            block_width_mm <= region.width_mm
            and block_height_mm <= region.height_mm
        ):
            low_scale = test_scale
        else:
            high_scale = test_scale

    return low_scale


def add_packed_circles(
    parts: list[str],
    placements: list[CirclePlacement],
    symbol_font_mm: float,
    label_gap_mm: float,
    stroke_width_mm: float,
) -> None:
    """Append packed planet circles with their symbols placed below them."""

    for placement in placements:
        parts.append(
            circle_element(
                placement.center_x_mm,
                placement.center_y_mm,
                placement.radius_mm,
                stroke_width_mm,
            )
        )
        # Place the symbol on an explicit alphabetic baseline below the circle.
        # librsvg ignores dominant-baseline="text-before-edge", so anchoring by
        # the top edge would let the glyph rise into the circle.
        draw_font_mm = planet_symbol_font_size(placement.symbol, symbol_font_mm)
        baseline_y_mm = placement.label_y_mm + label_gap_mm + draw_font_mm * 0.8
        parts.append(
            text_element(
                placement.center_x_mm,
                baseline_y_mm,
                placement.symbol,
                draw_font_mm,
                dominant_baseline="auto",
            )
        )


def compute_font_size_for_fit(
    scaled_diameters_mm: list[float],
    font_mode: str,
    font_size_mm: float,
    earth_font_fraction: float,
) -> float:
    """Return the pre-fit font size used to compute layout scale."""

    if font_mode == "earth":
        earth_diameter_mm = scaled_diameters_mm[2]
        return earth_diameter_mm * earth_font_fraction

    return font_size_mm


def compute_fit_scale(
    scaled_diameters_mm: list[float],
    region: Rect,
    layout: str,
    grid_cols: int,
    grid_col_gap_mm: float,
    row_gap_mm: float,
    label_gap_mm: float,
    font_size_for_fit_mm: float,
) -> float:
    """Return the planet-circle fit scale for the chosen layout."""

    if layout == "stack":
        return fit_scale_to_stack_region(
            scaled_diameters_mm,
            region,
            label_gap_mm,
            font_size_for_fit_mm,
            row_gap_mm,
        )

    return fit_scale_to_grid_region(
        scaled_diameters_mm,
        region,
        label_gap_mm,
        font_size_for_fit_mm,
        grid_col_gap_mm,
        row_gap_mm,
        grid_cols,
    )


def add_planet_stack(
    parts: list[str],
    region: Rect,
    planets: list[PlanetSpec],
    diameters_mm: list[float],
    font_size_mm: float,
    label_gap_mm: float,
    row_gap_mm: float,
    stroke_width_mm: float,
) -> None:
    """Append planet circles and labels in a stacked layout."""

    center_x_mm = region.x_mm + region.width_mm / 2.0
    y_mm = region.y_mm

    for planet, diameter_mm in zip(planets, diameters_mm):
        radius_mm = diameter_mm / 2.0
        center_y_mm = y_mm + radius_mm
        parts.append(
            circle_element(
                center_x_mm,
                center_y_mm,
                radius_mm,
                stroke_width_mm,
            )
        )

        text_y_mm = center_y_mm + radius_mm + label_gap_mm
        parts.append(
            text_element(
                center_x_mm,
                text_y_mm,
                planet.symbol,
                font_size_mm,
            )
        )
        y_mm = text_y_mm + font_size_mm + row_gap_mm


def add_planet_grid(
    parts: list[str],
    region: Rect,
    planets: list[PlanetSpec],
    diameters_mm: list[float],
    font_size_mm: float,
    label_gap_mm: float,
    row_gap_mm: float,
    col_gap_mm: float,
    grid_cols: int,
    stroke_width_mm: float,
) -> None:
    """Append planet circles and labels in a grid layout."""

    rows = (len(diameters_mm) + grid_cols - 1) // grid_cols
    cell_width_mm = (region.width_mm - col_gap_mm * (grid_cols - 1)) / grid_cols
    cell_height_mm = (region.height_mm - row_gap_mm * (rows - 1)) / rows
    label_space_mm = label_gap_mm + font_size_mm

    for index, (planet, diameter_mm) in enumerate(zip(planets, diameters_mm)):
        row = index // grid_cols
        col = index % grid_cols
        cell_x_mm = region.x_mm + col * (cell_width_mm + col_gap_mm)
        cell_y_mm = region.y_mm + row * (cell_height_mm + row_gap_mm)
        center_x_mm = cell_x_mm + cell_width_mm / 2.0
        circle_space_bottom_mm = cell_y_mm + cell_height_mm - label_space_mm
        center_y_mm = (cell_y_mm + circle_space_bottom_mm) / 2.0
        radius_mm = diameter_mm / 2.0

        parts.append(
            circle_element(
                center_x_mm,
                center_y_mm,
                radius_mm,
                stroke_width_mm,
            )
        )
        parts.append(
            text_element(
                center_x_mm,
                center_y_mm + radius_mm + label_gap_mm,
                planet.symbol,
                font_size_mm,
            )
        )


def add_planets(
    parts: list[str],
    region: Rect,
    planets: list[PlanetSpec],
    diameters_mm: list[float],
    font_size_mm: float,
    label_gap_mm: float,
    row_gap_mm: float,
    col_gap_mm: float,
    grid_cols: int,
    layout: str,
    stroke_width_mm: float,
) -> None:
    """Append planet circles and labels using the chosen layout."""

    if layout == "stack":
        add_planet_stack(
            parts,
            region,
            planets,
            diameters_mm,
            font_size_mm,
            label_gap_mm,
            row_gap_mm,
            stroke_width_mm,
        )
        return

    add_planet_grid(
        parts,
        region,
        planets,
        diameters_mm,
        font_size_mm,
        label_gap_mm,
        row_gap_mm,
        col_gap_mm,
        grid_cols,
        stroke_width_mm,
    )


def add_distance_ruler(
    parts: list[str],
    page: PageSpec,
    mm_per_au: float,
    minor_tick_au: float,
    major_tick_au: float,
    stroke_width_mm: float,
    label_tick_au: float = DEFAULT_LABEL_TICK_AU,
) -> None:
    """Append the AU ruler that wraps clockwise around all four edges.

    One top (or bottom) side equals 1 AU, so the scale is uniform around the
    perimeter and a full loop spans ``perimeter / mm_per_au`` AU.
    """

    minor_tick_length_mm = 2.0
    major_tick_length_mm = 5.0
    label_offset_mm = 9.0
    minor_step_mm = minor_tick_au * mm_per_au
    tick_count = int(math.floor(page.perimeter_mm / minor_step_mm + 1.0e-6))
    major_every = int(round(major_tick_au / minor_tick_au))
    label_every = int(round(label_tick_au / minor_tick_au))

    for tick_index in range(tick_count):
        tick_au = tick_index * minor_tick_au
        point = perimeter_point(page, tick_au * mm_per_au)
        is_major = tick_index % major_every == 0
        tick_length_mm = major_tick_length_mm if is_major else minor_tick_length_mm
        parts.append(
            line_element(
                point.x_mm,
                point.y_mm,
                point.x_mm + point.inward_dx * tick_length_mm,
                point.y_mm + point.inward_dy * tick_length_mm,
                stroke_width_mm,
                css_class="ruler-major" if is_major else "ruler-minor",
            )
        )

    for tick_index in range(1, tick_count):
        if tick_index % label_every != 0:
            continue
        label_au = tick_index * minor_tick_au
        point = perimeter_point(page, label_au * mm_per_au)
        x_mm, y_mm, text_anchor = ruler_numeric_label_position(
            page,
            point,
            label_offset_mm,
        )
        parts.append(
            text_element(
                x_mm,
                y_mm,
                f"{label_au:.1f}",
                RULER_LABEL_FONT_MM,
                text_anchor=text_anchor,
                font_family="Arial",
            )
        )

    parts.extend(
        multiline_text_elements(
            x_mm=7.0,
            y_mm=7.0,
            lines=["0 AU", "start"],
            font_size_mm=1.6,
            line_height_mm=2.4,
            font_family="Arial",
        )
    )


def add_planet_distance_markers(
    parts: list[str],
    page: PageSpec,
    planets: list[PlanetSpec],
    mm_per_au: float,
    stroke_width_mm: float,
) -> None:
    """Append per-planet markers around the wrapping ruler.

    Each planet's true distance (clockwise around the perimeter) is marked with a
    small diamond on the edge. Planet symbols sit centered on a single track at a
    uniform inward depth, well clear of the edge ticks; the completed-loop count
    ``(+Nx)`` sits directly below the symbol, centered. Symbols that would
    collide along the edge are nudged along the track, leaving the diamonds at
    the exact distance. Earth lands on the 1.0-AU corner, so it is drawn on the
    inner track just inside the corner with a short diagonal pointer up to the
    corner.
    """

    perimeter_mm = page.perimeter_mm
    symbol_depth_mm = 15.5
    count_below_gap_mm = 6.0
    earth_inset_x_mm = 24.0
    earth_depth_mm = 18.0
    corner_reserve_mm = 10.0
    minimum_symbol_gap_mm = 10.0
    diamond_size_mm = 1.8

    entries = [
        (
            planet,
            (planet.semimajor_axis_au * mm_per_au) % perimeter_mm,
            int(planet.semimajor_axis_au * mm_per_au // perimeter_mm),
        )
        for planet in planets
    ]
    entries.sort(key=lambda entry: entry[1])

    last_symbol_arc_mm: float | None = None
    for planet, arc_mm, loops in entries:
        true_point = perimeter_point(page, arc_mm)
        parts.append(
            polygon_element(
                marker_diamond_points(page, true_point, diamond_size_mm),
                stroke_width_mm,
                fill_color=DEFAULT_FILL_COLOR,
            )
        )

        # Earth sits exactly on the 1.0-AU top-right corner. Keep its pointer
        # below the corner ruler label so the leader does not cross text.
        if abs(arc_mm - page.width_mm) < 0.5:
            earth_x_mm = page.width_mm - earth_inset_x_mm
            earth_y_mm = earth_depth_mm
            parts.append(
                line_element(
                    earth_x_mm + 4.0,
                    earth_y_mm - 4.0,
                    page.width_mm - 2.0,
                    8.0,
                    stroke_width_mm,
                )
            )
            parts.append(
                text_element(
                    earth_x_mm,
                    earth_y_mm,
                    planet.symbol,
                    planet_symbol_font_size(planet.symbol, CIRCLE_SYMBOL_FONT_MM),
                    text_anchor="middle",
                    font_family="Arial",
                )
            )
            last_symbol_arc_mm = page.width_mm + corner_reserve_mm
            continue

        symbol_arc_mm = arc_mm
        if (
            last_symbol_arc_mm is not None
            and symbol_arc_mm - last_symbol_arc_mm < minimum_symbol_gap_mm
        ):
            symbol_arc_mm = last_symbol_arc_mm + minimum_symbol_gap_mm
        last_symbol_arc_mm = symbol_arc_mm

        track_point = perimeter_point(page, symbol_arc_mm)
        symbol_x_mm, symbol_y_mm = ruler_label_position(track_point, symbol_depth_mm)
        symbol_x_mm, symbol_y_mm = clamp_label_position(page, symbol_x_mm, symbol_y_mm)
        if track_point.edge == "right" and abs(track_point.y_mm - 88.0) < 12.0:
            symbol_y_mm += 11.0
        parts.append(
            text_element(
                symbol_x_mm,
                symbol_y_mm,
                planet.symbol,
                planet_symbol_font_size(planet.symbol, CIRCLE_SYMBOL_FONT_MM),
                text_anchor="middle",
                font_family="Arial",
            )
        )

        if loops > 0:
            parts.append(
                text_element(
                    symbol_x_mm,
                    symbol_y_mm + count_below_gap_mm,
                    f"(+{loops}x)",
                    RULER_LABEL_FONT_MM,
                    text_anchor="middle",
                    font_family="Arial",
                )
            )


def add_scale_note(
    parts: list[str],
    region: Rect,
    diameter_scale_mm_per_km: float,
    distance_scale_mm_per_km: float,
) -> None:
    """Append the bottom-left scale legend.

    Rendered in a monospace font so that the equal-length "Diameter"/"Distance"
    labels keep the "1 mm" columns (and the values' decimal points) aligned. Both
    values use two decimals and the lines are separated by a full blank line.
    """

    km_per_mm_diameter = 1.0 / diameter_scale_mm_per_km
    gm_per_mm_distance = (1.0 / distance_scale_mm_per_km) / 1.0e6
    rows = [
        ("Diameter", f"1 mm = {km_per_mm_diameter / 1_000.0:,.2f} Mm"),
        ("Distance", f"1 mm = {gm_per_mm_distance:,.2f} Gm"),
    ]

    font_size_mm = 1.6
    line_height_mm = font_size_mm * 3.0
    value_column_mm = region.x_mm + 26.0
    bottom_baseline_mm = region.bottom_mm - 1.0
    first_baseline_mm = bottom_baseline_mm - (len(rows) - 1) * line_height_mm
    for index, (label, value) in enumerate(rows):
        baseline_mm = first_baseline_mm + index * line_height_mm
        parts.append(
            text_element(
                region.x_mm,
                baseline_mm,
                label,
                font_size_mm,
                text_anchor="start",
                dominant_baseline="auto",
                font_family="Arial",
            )
        )
        parts.append(
            text_element(
                value_column_mm,
                baseline_mm,
                value,
                font_size_mm,
                text_anchor="start",
                dominant_baseline="auto",
                font_family="Arial",
            )
        )


def add_logo(
    parts: list[str],
    rect: Rect,
    stroke_width_mm: float,
    show_guides: bool,
    logo_data_uri: str | None,
) -> None:
    """Append the embedded logo image, or a placeholder guide when absent."""

    if logo_data_uri is not None:
        parts.append(image_element(rect, logo_data_uri))
        if show_guides:
            parts.append(
                rect_element(
                    rect,
                    stroke_width_mm=stroke_width_mm,
                    opacity=0.45,
                    css_class="logo-guide",
                )
            )
        return

    if not show_guides:
        return

    parts.append(
        rect_element(
            rect,
            stroke_width_mm=stroke_width_mm,
            opacity=0.45,
            css_class="logo-guide",
        )
    )
    parts.append(
        text_element(
            rect.x_mm + rect.width_mm / 2.0,
            rect.y_mm + rect.height_mm / 2.0,
            "[logo]",
            1.8,
            font_family="Arial",
        )
    )


def generate_size_only_svg(
    out_path: Path,
    page: PageSpec,
    planets: list[PlanetSpec],
    scaled_diameters_mm: list[float],
    margin_mm: float = 10.0,
    stroke_width_mm: float = 1.0,
    font_size_mm: float = 6.0,
    font_mode: str = "earth",
    earth_font_fraction: float = 0.50,
    label_gap_mm: float = 0.0,
    row_gap_mm: float = 6.0,
    layout: str = "grid",
    grid_cols: int = 2,
    grid_col_gap_mm: float = 10.0,
    force_mercury_target: bool = False,
) -> RenderMetrics:
    """Generate the legacy size-only SVG and return render metrics."""

    if font_mode not in {"earth", "fixed"}:
        raise ValueError('font_mode must be either "earth" or "fixed".')

    font_size_for_fit_mm = compute_font_size_for_fit(
        scaled_diameters_mm,
        font_mode,
        font_size_mm,
        earth_font_fraction,
    )

    if layout == "stack":
        fit_scale = fit_scale_to_page(
            scaled_diameters_mm,
            page,
            margin_mm,
            label_gap_mm,
            font_size_for_fit_mm,
            row_gap_mm,
        )
    else:
        fit_scale = fit_scale_to_page_grid(
            scaled_diameters_mm,
            page,
            margin_mm,
            label_gap_mm,
            font_size_for_fit_mm,
            grid_col_gap_mm,
            row_gap_mm,
            grid_cols,
        )

    if force_mercury_target:
        fit_scale = 1.0

    font_size_draw_mm = (
        font_size_for_fit_mm * fit_scale
        if font_mode == "earth"
        else font_size_mm
    )
    diameters_mm = [diameter_mm * fit_scale for diameter_mm in scaled_diameters_mm]
    parts = [svg_header(page)]
    parts.append(
        rect_element(
            Rect(0.0, 0.0, page.width_mm, page.height_mm),
            stroke_width_mm,
        )
    )

    region = Rect(
        margin_mm,
        margin_mm,
        page.width_mm - 2.0 * margin_mm,
        page.height_mm - 2.0 * margin_mm,
    )
    draw_label_gap_mm = label_gap_mm if label_gap_mm >= 1.0 else 10.0
    add_planets(
        parts,
        region,
        planets,
        diameters_mm,
        font_size_draw_mm,
        draw_label_gap_mm,
        row_gap_mm,
        grid_col_gap_mm,
        grid_cols,
        layout,
        stroke_width_mm,
    )

    parts.append(svg_footer())
    out_path.write_text("".join(parts), encoding="utf-8")

    diameter_scale_mm_per_km = scaled_diameters_mm[0] / planets[0].diameter_km
    diameter_scale_mm_per_km *= fit_scale
    return RenderMetrics(fit_scale, diameter_scale_mm_per_km, None, None)


def generate_distance_svg(
    out_path: Path,
    page: PageSpec,
    planets: list[PlanetSpec],
    scaled_diameters_mm: list[float],
    mm_per_au: float,
    ruler_minor_au: float,
    ruler_major_au: float,
    stroke_width_mm: float = 1.0,
    ruler_label_au: float = DEFAULT_LABEL_TICK_AU,
    band_mm: float = DEFAULT_RULER_BAND_MM,
    force_mercury_target: bool = False,
    logo_corner: str = "br",
    logo_size_mm: float = DEFAULT_LOGO_SIZE_MM,
    show_guides: bool = False,
    logo_data_uri: str | None = None,
) -> RenderMetrics:
    """Generate a planet diameter stencil with a wrap-around distance ruler."""

    validate_positive(mm_per_au, "mm_per_au")
    validate_positive(ruler_minor_au, "ruler_minor_au")
    validate_positive(ruler_major_au, "ruler_major_au")
    validate_positive(logo_size_mm, "logo_size_mm")

    band_mm = max(DEFAULT_RULER_BAND_MM, band_mm)
    layout_regions = build_distance_layout(
        page,
        band_mm,
        logo_corner,
        logo_size_mm,
    )
    circle_region = layout_regions["circles"]

    symbol_font_mm = CIRCLE_SYMBOL_FONT_MM
    circle_label_gap_mm = 8.0
    circle_gap_mm = 4.0
    circle_row_gap_mm = 5.0
    label_space_mm = symbol_font_mm + circle_label_gap_mm
    label_width_mm = symbol_font_mm * 3.0
    symbols = [planet.symbol for planet in planets]

    fit_scale = fit_scale_to_staggered_planet_circles(
        planets,
        scaled_diameters_mm,
        circle_region,
        label_space_mm,
        label_width_mm,
        circle_gap_mm,
        circle_row_gap_mm,
    )
    if force_mercury_target:
        fit_scale = 1.0

    diameters_mm = [diameter_mm * fit_scale for diameter_mm in scaled_diameters_mm]
    placements, _, _ = pack_staggered_planet_circles(
        planets,
        diameters_mm,
        circle_region,
        label_space_mm,
        label_width_mm,
        circle_gap_mm,
        circle_row_gap_mm,
    )

    diameter_scale_mm_per_km = scaled_diameters_mm[0] / planets[0].diameter_km
    diameter_scale_mm_per_km *= fit_scale
    distance_scale_mm_per_km = mm_per_au / AU_KM
    mismatch_factor = diameter_scale_mm_per_km / distance_scale_mm_per_km

    parts = [svg_header(page)]
    parts.append(
        rect_element(
            Rect(0.0, 0.0, page.width_mm, page.height_mm),
            stroke_width_mm,
            css_class="page-border",
        )
    )
    add_distance_ruler(
        parts,
        page,
        mm_per_au,
        ruler_minor_au,
        ruler_major_au,
        stroke_width_mm,
        ruler_label_au,
    )
    add_planet_distance_markers(parts, page, planets, mm_per_au, stroke_width_mm)
    add_logo(
        parts,
        layout_regions["logo"],
        stroke_width_mm,
        show_guides,
        logo_data_uri,
    )
    add_packed_circles(
        parts,
        placements,
        symbol_font_mm,
        circle_label_gap_mm,
        stroke_width_mm,
    )
    add_scale_note(
        parts,
        layout_regions["note"],
        diameter_scale_mm_per_km,
        distance_scale_mm_per_km,
    )
    parts.append(svg_footer())

    out_path.write_text("".join(parts), encoding="utf-8")
    return RenderMetrics(
        fit_scale,
        diameter_scale_mm_per_km,
        distance_scale_mm_per_km,
        mismatch_factor,
    )


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""

    parser = argparse.ArgumentParser(
        description="Generate a white-on-transparent planetary stencil SVG.",
    )
    parser.add_argument(
        "--out",
        default="planetary_stencil.svg",
        help="Output SVG path.",
    )
    parser.add_argument(
        "--page",
        default="B5",
        choices=sorted(PAGE_SPECS.keys()),
        help="Page size.",
    )
    parser.add_argument(
        "--layout",
        default="grid",
        choices=["grid", "stack"],
        help="Layout mode: grid (default) or stack.",
    )
    parser.add_argument(
        "--grid-cols",
        type=int,
        default=None,
        help=(
            "Number of columns for grid layout. Defaults to 2 for size-only "
            "output and 3 for distance-ruler output."
        ),
    )
    parser.add_argument(
        "--grid-col-gap-mm",
        type=float,
        default=None,
        help=(
            "Column gap for grid layout in millimeters. Defaults to 10 for "
            "size-only output and 4 for distance-ruler output."
        ),
    )
    parser.add_argument(
        "--mercury-mm",
        type=float,
        default=DEFAULT_MERCURY_DIAMETER_MM,
        help="Target Mercury diameter in millimeters.",
    )
    parser.add_argument(
        "--force-mercury-mm",
        action="store_true",
        help="Keep Mercury exactly at --mercury-mm even if elements overflow.",
    )
    parser.add_argument(
        "--margin-mm",
        type=float,
        default=10.0,
        help="Page margin in millimeters.",
    )
    parser.add_argument(
        "--stroke-mm",
        type=float,
        default=1.0,
        help="Stroke width in millimeters.",
    )
    parser.add_argument(
        "--font-mm",
        type=float,
        default=6.0,
        help="Planet symbol font size in millimeters.",
    )
    parser.add_argument(
        "--font-mode",
        default="earth",
        choices=["earth", "fixed"],
        help=(
            "Font mode: earth scales labels from Earth diameter; "
            "fixed uses --font-mm."
        ),
    )
    parser.add_argument(
        "--earth-font-fraction",
        type=float,
        default=0.50,
        help="If --font-mode=earth, font size = Earth diameter times this fraction.",
    )
    parser.add_argument(
        "--label-gap-mm",
        type=float,
        default=0.0,
        help="Gap between circle and planet symbol in millimeters.",
    )
    parser.add_argument(
        "--row-gap-mm",
        type=float,
        default=6.0,
        help="Gap between rows in millimeters.",
    )
    parser.add_argument(
        "--mm-per-au",
        type=float,
        default=None,
        help="Distance scale in millimeters per AU. Defaults to the page width.",
    )
    parser.add_argument(
        "--ruler-minor-au",
        type=float,
        default=DEFAULT_MINOR_TICK_AU,
        help="Minor ruler tick spacing in AU.",
    )
    parser.add_argument(
        "--ruler-major-au",
        type=float,
        default=DEFAULT_MAJOR_TICK_AU,
        help="Major ruler tick spacing in AU.",
    )
    parser.add_argument(
        "--ruler-label-au",
        type=float,
        default=DEFAULT_LABEL_TICK_AU,
        help="Spacing in AU between numeric ruler labels.",
    )
    parser.add_argument(
        "--logo-file",
        default=None,
        help=(
            "Path to a black-on-white logo image to embed (recolored to white "
            "art on transparency). Defaults to the reserved-area placeholder."
        ),
    )
    parser.add_argument(
        "--logo-corner",
        default="br",
        choices=["br", "bl", "tr", "tl"],
        help="Corner for the reserved logo area.",
    )
    parser.add_argument(
        "--logo-size-mm",
        type=float,
        default=DEFAULT_LOGO_SIZE_MM,
        help="Logo reservation size in millimeters.",
    )
    parser.add_argument(
        "--show-guides",
        action="store_true",
        help="Draw logo reservation guides.",
    )
    parser.add_argument(
        "--no-distance-ruler",
        action="store_true",
        help="Generate the original size-only stencil without the distance ruler.",
    )
    parser.add_argument(
        "--no-preview-png",
        action="store_true",
        help="Do not render the standard white-on-black PNG preview.",
    )
    return parser.parse_args()


def validate_args(args: argparse.Namespace) -> None:
    """Validate parsed command-line arguments."""

    validate_positive(args.mercury_mm, "mercury_mm")
    validate_positive(args.stroke_mm, "stroke_mm")
    validate_positive(args.font_mm, "font_mm")
    validate_positive(args.earth_font_fraction, "earth_font_fraction")
    validate_positive(args.row_gap_mm, "row_gap_mm")
    if args.grid_cols is not None and args.grid_cols <= 0:
        raise ValueError("grid_cols must be positive.")
    if args.label_gap_mm < 0:
        raise ValueError("label_gap_mm must not be negative.")
    if args.grid_col_gap_mm is not None and args.grid_col_gap_mm < 0:
        raise ValueError("grid_col_gap_mm must not be negative.")
    validate_positive(args.ruler_label_au, "ruler_label_au")
    major_ticks_per_minor = args.ruler_major_au / args.ruler_minor_au
    if abs(major_ticks_per_minor - round(major_ticks_per_minor)) > 1.0e-9:
        raise ValueError(
            "ruler_major_au must be an integer multiple of ruler_minor_au."
        )
    if args.logo_file is not None and not Path(args.logo_file).is_file():
        raise ValueError(f"logo_file not found: {args.logo_file}")


def main() -> None:
    """Run the command-line SVG generator."""

    args = parse_args()
    validate_args(args)

    page = PAGE_SPECS[args.page]
    planets = build_planets()
    scaled_planetary_diameters = compute_scaled_diameters_mm(
        build_planetary_diameters_km(),
        args.mercury_mm,
    )
    out_path = Path(args.out)
    mm_per_au = args.mm_per_au if args.mm_per_au is not None else page.width_mm
    grid_cols = args.grid_cols
    if grid_cols is None:
        grid_cols = 2 if args.no_distance_ruler else 3
    grid_col_gap_mm = args.grid_col_gap_mm
    if grid_col_gap_mm is None:
        grid_col_gap_mm = 10.0 if args.no_distance_ruler else 4.0

    if args.no_distance_ruler:
        metrics = generate_size_only_svg(
            out_path=out_path,
            page=page,
            planets=planets,
            scaled_diameters_mm=scaled_planetary_diameters,
            margin_mm=args.margin_mm,
            stroke_width_mm=args.stroke_mm,
            font_size_mm=args.font_mm,
            font_mode=args.font_mode,
            earth_font_fraction=args.earth_font_fraction,
            label_gap_mm=args.label_gap_mm,
            row_gap_mm=args.row_gap_mm,
            layout=args.layout,
            grid_cols=grid_cols,
            grid_col_gap_mm=grid_col_gap_mm,
            force_mercury_target=args.force_mercury_mm,
        )
    else:
        logo_data_uri = (
            logo_white_on_transparent_data_uri(Path(args.logo_file))
            if args.logo_file is not None
            else None
        )
        metrics = generate_distance_svg(
            out_path=out_path,
            page=page,
            planets=planets,
            scaled_diameters_mm=scaled_planetary_diameters,
            mm_per_au=mm_per_au,
            ruler_minor_au=args.ruler_minor_au,
            ruler_major_au=args.ruler_major_au,
            stroke_width_mm=args.stroke_mm,
            ruler_label_au=args.ruler_label_au,
            force_mercury_target=args.force_mercury_mm,
            logo_corner=args.logo_corner,
            logo_size_mm=args.logo_size_mm,
            show_guides=args.show_guides,
            logo_data_uri=logo_data_uri,
        )

    mercury_diameter_mm = scaled_planetary_diameters[0] * metrics.fit_scale
    max_diameter_mm = max(scaled_planetary_diameters) * metrics.fit_scale

    print(f"Wrote: {out_path.resolve()}")
    print(f"Page: {page.name} ({page.width_mm:.1f} mm x {page.height_mm:.1f} mm)")
    print(f"Final Mercury diameter: {mercury_diameter_mm:.2f} mm")
    print(f"Largest final planet diameter: {max_diameter_mm:.2f} mm")
    print(f"Diameter scale: {metrics.diameter_scale_mm_per_km:.8g} mm/km")

    if metrics.distance_scale_mm_per_km is not None:
        print(f"Distance scale: {metrics.distance_scale_mm_per_km:.8g} mm/km")
        print(f"Scale mismatch: {metrics.mismatch_factor:.1f}x")
        print(f"Distance ruler: {mm_per_au:.2f} mm per AU")
    else:
        print("Distance ruler: disabled")

    if not args.no_preview_png:
        preview_result = create_white_on_black_preview(out_path)
        if preview_result.path is not None:
            print(f"Preview PNG: {preview_result.path.resolve()}")
        elif preview_result.message is not None:
            print(preview_result.message)


if __name__ == "__main__":
    main()
