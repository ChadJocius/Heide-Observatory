"""Generate a planetary diameter stencil as a white-on-transparent SVG.

This script creates an SVG "stencil sheet" containing 8 circles (the planets)
scaled by physical diameter. Each circle is labeled with the planet's
astronomical symbol placed below the circle center.

Important constraint note (tell-it-like-it-is):
- If Mercury is forced to be 5 mm in diameter, Jupiter becomes ~146 mm wide.
  That cannot fit in a 5"×7" page width (127 mm) without additional scaling.
  This script therefore targets Mercury=5 mm first, then (by default) applies
  an extra uniform down-scale if needed to fit the selected page.

Data source (online reference for planetary diameters):
- NASA Planetary Fact Sheet (diameters): https://nssdc.gsfc.nasa.gov/planetary/factsheet/

Output:
- White strokes and text on a transparent background (no filled rect).

Usage:
  python make_planetary_stencil.py --out planetary_stencil.svg --page B5

Pages:
- 5x7: 127 mm × 177.8 mm
- B5: 176 mm × 250 mm (JIS B5)

Layouts:
- Supports "stack" (1-column stacked layout) and "grid" (2×4 grid) layouts.
- Default layout is "grid".
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple


@dataclass(frozen=True)
class PageSpec:
    """Physical page size in millimeters."""

    name: str
    width_mm: float
    height_mm: float


PAGE_SPECS = {
    "5x7": PageSpec("5x7", 127.0, 177.8),
    "B5": PageSpec("B5", 176.0, 250.0),
}


def build_planetary_diameters_km() -> List[Tuple[str, float]]:
    """Return (planet_name, mean_diameter_km) using online reference values.

    Values are commonly cited "mean diameter" figures (km).

    Reference (online):
    https://nssdc.gsfc.nasa.gov/planetary/factsheet/
    """

    # fmt: off
    planetary_diameters_km = [
        ("Mercury", 4879.4),
        ("Venus",   12103.6),
        ("Earth",   12756.2),
        ("Mars",    6792.4),
        ("Jupiter", 142984.0),
        ("Saturn",  120536.0),
        ("Uranus",  51118.0),
        ("Neptune", 49528.0),
    ]
    # fmt: on
    return planetary_diameters_km


def build_planetary_symbols() -> List[str]:
    """Return planet symbols in the same order as the diameter list."""

    # Unicode astronomical symbols
    return [
        "☿",  # Mercury
        "♀",  # Venus
        "⊕",  # Earth
        "♂",  # Mars
        "♃",  # Jupiter
        "♄",  # Saturn
        "⛢",  # Uranus (circle-dot-up arrow symbol)
        "♆",  # Neptune
    ]


def compute_scaled_diameters_mm(
    planetary_diameters_km: List[Tuple[str, float]],
    mercury_target_mm: float,
) -> List[float]:
    """Scale planetary diameters so Mercury has the specified diameter (mm)."""

    mercury_km = None
    for name, d_km in planetary_diameters_km:
        if name.lower() == "mercury":
            mercury_km = d_km
            break
    if mercury_km is None:
        raise ValueError("Mercury diameter not found in planetary_diameters_km")

    scale_mm_per_km = mercury_target_mm / mercury_km
    return [d_km * scale_mm_per_km for _, d_km in planetary_diameters_km]


def fit_scale_to_page(
    diameters_mm: List[float],
    page: PageSpec,
    margin_mm: float,
    label_gap_mm: float,
    font_size_mm: float,
    row_gap_mm: float,
) -> float:
    """Compute an additional uniform scale so a 1-column stacked layout fits."""

    usable_w = page.width_mm - 2 * margin_mm
    usable_h = page.height_mm - 2 * margin_mm

    max_d = max(diameters_mm)

    # For a 1-column layout, width must fit the largest circle.
    width_scale = 1.0
    if max_d > usable_w:
        width_scale = usable_w / max_d

    # Height for stacked layout: sum of circle diameters + gaps + label space.
    # Label space per row: label_gap + font_size (approx line height)
    label_space = label_gap_mm + font_size_mm
    total_h = sum(diameters_mm) + row_gap_mm * (len(diameters_mm) - 1) + label_space * len(diameters_mm)

    height_scale = 1.0
    if total_h > usable_h:
        height_scale = usable_h / total_h

    return min(width_scale, height_scale)


def fit_scale_to_page_grid(
    diameters_mm: List[float],
    page: PageSpec,
    margin_mm: float,
    label_gap_mm: float,
    font_size_mm: float,
    col_gap_mm: float,
    row_gap_mm: float,
    cols: int,
) -> float:
    """Compute an additional uniform scale so a grid layout fits.

    The grid uses a fixed number of columns and as many rows as needed.
    Each planet occupies a cell; circles are centered in the cell.

    Constraints enforced:
    - Circle diameter must fit within cell width.
    - Circle diameter + (label gap + font size) must fit within cell height.
    """

    usable_w = page.width_mm - 2 * margin_mm
    usable_h = page.height_mm - 2 * margin_mm

    rows = (len(diameters_mm) + cols - 1) // cols

    cell_w = (usable_w - col_gap_mm * (cols - 1)) / cols
    cell_h = (usable_h - row_gap_mm * (rows - 1)) / rows

    max_d = max(diameters_mm)
    label_space = label_gap_mm + font_size_mm

    width_scale = 1.0
    if max_d > cell_w:
        width_scale = cell_w / max_d

    height_scale = 1.0
    if (max_d + label_space) > cell_h:
        height_scale = cell_h / (max_d + label_space)

    return min(width_scale, height_scale)


def svg_header(page: PageSpec) -> str:
    """Create the SVG root opening tag."""

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{page.width_mm}mm" height="{page.height_mm}mm" '
        f'viewBox="0 0 {page.width_mm} {page.height_mm}">\n'
    )


def svg_footer() -> str:
    return "</svg>\n"


def circle_element(cx: float, cy: float, r: float, stroke_w: float) -> str:
    return (
        f'  <circle cx="{cx:.3f}" cy="{cy:.3f}" r="{r:.3f}" '
        f'stroke="#FFFFFF" stroke-width="{stroke_w:.3f}" fill="none" />\n'
    )


def text_element(x: float, y: float, text: str, font_size_mm: float) -> str:
    # Dominant font; PowerPoint/Illustrator will likely substitute if missing.
    return (
        f'  <text x="{x:.3f}" y="{y:.3f}" '
        f'fill="#FFFFFF" font-family="Times New Roman" '
        f'font-size="{font_size_mm:.3f}mm" text-anchor="middle" '
        f'dominant-baseline="text-before-edge">{text}</text>\n'
    )


def generate_svg(
    out_path: Path,
    page: PageSpec,
    planetary_symbols: List[str],
    scaled_diameters_mm: List[float],
    margin_mm: float = 10.0,
    stroke_w_mm: float = 1.0,
    font_size_mm: float = 6.0,
    font_mode: str = "earth",
    earth_font_fraction: float = 0.50,
    label_gap_mm: float = 0.0,
    row_gap_mm: float = 6.0,
    layout: str = "grid",
    grid_cols: int = 2,
    grid_col_gap_mm: float = 10.0,
    force_mercury_target: bool = False,
) -> None:
    """Generate and write the SVG."""

    if len(planetary_symbols) != len(scaled_diameters_mm):
        raise ValueError("planetary_symbols and scaled_diameters_mm must be same length")

    font_mode_norm = font_mode.strip().lower()
    if font_mode_norm not in {"earth", "fixed"}:
        raise ValueError('font_mode must be either "earth" or "fixed"')

    # Earth is index 2 in our lists (Mercury, Venus, Earth, ...)
    earth_diameter_mm = scaled_diameters_mm[2]

    # Choose a font size (in mm) *before* the page-fit scaling.
    if font_mode_norm == "earth":
        font_size_for_fit = earth_diameter_mm * earth_font_fraction
    else:
        font_size_for_fit = font_size_mm

    # Fit to page unless the user forces exact Mercury sizing.
    layout_norm = layout.strip().lower()
    if layout_norm not in {"stack", "grid"}:
        raise ValueError('layout must be either "stack" or "grid"')

    if layout_norm == "stack":
        fit_scale = fit_scale_to_page(
            diameters_mm=scaled_diameters_mm,
            page=page,
            margin_mm=margin_mm,
            label_gap_mm=label_gap_mm,
            font_size_mm=font_size_for_fit,
            row_gap_mm=row_gap_mm,
        )
    else:
        fit_scale = fit_scale_to_page_grid(
            diameters_mm=scaled_diameters_mm,
            page=page,
            margin_mm=margin_mm,
            label_gap_mm=label_gap_mm,
            font_size_mm=font_size_for_fit,
            col_gap_mm=grid_col_gap_mm,
            row_gap_mm=row_gap_mm,
            cols=grid_cols,
        )

    if force_mercury_target:
        fit_scale = 1.0

    # Final font size used for drawing.
    # If font is Earth-based, keep it proportional to the same fit scaling.
    if font_mode_norm == "earth":
        font_size_draw_mm = font_size_for_fit * fit_scale
    else:
        font_size_draw_mm = font_size_mm

    parts: List[str] = [svg_header(page)]

    # Add page border
    parts.append(
        f'  <rect x="0" y="0" width="{page.width_mm}" height="{page.height_mm}" '
        f'stroke="#FFFFFF" stroke-width="{stroke_w_mm:.3f}" fill="none" />\n'
    )

    diameters = [d * fit_scale for d in scaled_diameters_mm]

    layout_norm = layout.strip().lower()

    if layout_norm == "stack":
        # Layout: single column, vertically stacked, centered.
        cx = page.width_mm / 2.0
        y = margin_mm

        for symbol, d in zip(planetary_symbols, diameters):
            r = d / 2.0
            cy = y + r

            parts.append(circle_element(cx=cx, cy=cy, r=r, stroke_w=stroke_w_mm))

            # Place symbol below the circle: bottom edge + small gap.
            text_y = (cy + r) + label_gap_mm
            parts.append(text_element(x=cx, y=text_y, text=symbol, font_size_mm=font_size_draw_mm))

            # Advance y for next row: circle diameter + label space + row gap
            y = text_y + font_size_draw_mm + row_gap_mm

    else:
        # Layout: grid, filled left-to-right, top-to-bottom.
        usable_w = page.width_mm - 2 * margin_mm
        usable_h = page.height_mm - 2 * margin_mm

        cols = grid_cols
        rows = (len(diameters) + cols - 1) // cols

        cell_w = (usable_w - grid_col_gap_mm * (cols - 1)) / cols
        cell_h = (usable_h - row_gap_mm * (rows - 1)) / rows

        for i, (symbol, d) in enumerate(zip(planetary_symbols, diameters)):
            row = i // cols
            col = i % cols

            cell_x0 = margin_mm + col * (cell_w + grid_col_gap_mm)
            cell_y0 = margin_mm + row * (cell_h + row_gap_mm)

            cx = cell_x0 + cell_w / 2.0

            r = d / 2.0
            if label_gap_mm < 1.0:
                label_gap_mm = 10.0
            # Place circle near top of cell, leaving room for label.
            label_space = label_gap_mm + font_size_draw_mm
            circle_top = cell_y0
            circle_bottom = cell_y0 + cell_h - label_space
            cy = (circle_top + circle_bottom) / 2.0

            parts.append(circle_element(cx=cx, cy=cy, r=r, stroke_w=stroke_w_mm))

            text_y = (cy + r) + label_gap_mm
            parts.append(text_element(x=cx, y=text_y, text=symbol, font_size_mm=font_size_draw_mm))

    parts.append(svg_footer())

    out_path.write_text("".join(parts), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a white-on-transparent planetary stencil SVG.")
    parser.add_argument("--out", type=str, default="planetary_stencil.svg", help="Output SVG path")
    parser.add_argument("--page", type=str, default="B5", choices=sorted(PAGE_SPECS.keys()), help="Page size")
    parser.add_argument(
        "--layout",
        type=str,
        default="grid",
        choices=["grid", "stack"],
        help="Layout mode: grid (default) or stack",
    )
    parser.add_argument("--grid-cols", type=int, default=2, help="Number of columns for grid layout")
    parser.add_argument("--grid-col-gap-mm", type=float, default=10.0, help="Column gap for grid layout (mm)")
    parser.add_argument("--mercury-mm", type=float, default=5.0, help="Target Mercury diameter in mm")
    parser.add_argument(
        "--force-mercury-mm",
        action="store_true",
        help=(
            "Do NOT auto-scale to fit page; keep Mercury exactly at --mercury-mm even if elements overflow."
        ),
    )
    parser.add_argument("--margin-mm", type=float, default=10.0, help="Page margin in mm")
    parser.add_argument("--stroke-mm", type=float, default=1.0, help="Circle stroke width in mm")
    parser.add_argument("--font-mm", type=float, default=6.0, help="Planet symbol font size in mm")
    parser.add_argument(
        "--font-mode",
        type=str,
        default="earth",
        choices=["earth", "fixed"],
        help=(
            "Font sizing mode: earth = scale label font from Earth's circle size; "
            "fixed = use --font-mm literally."
        ),
    )
    parser.add_argument(
        "--earth-font-fraction",
        type=float,
        default=0.50,
        help="If --font-mode=earth, font size = (Earth diameter) × fraction (before auto-fit)",
    )
    parser.add_argument("--label-gap-mm", type=float, default=0.0, help="Gap between circle and label in mm")
    parser.add_argument("--row-gap-mm", type=float, default=6.0, help="Gap between rows in mm")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    page = PAGE_SPECS[args.page]

    planetary_diameters = build_planetary_diameters_km()
    planetary_symbols = build_planetary_symbols()

    scaled_planetary_diameters = compute_scaled_diameters_mm(
        planetary_diameters_km=planetary_diameters,
        mercury_target_mm=args.mercury_mm,
    )

    out_path = Path(args.out)

    generate_svg(
        out_path=out_path,
        page=page,
        planetary_symbols=planetary_symbols,
        scaled_diameters_mm=scaled_planetary_diameters,
        margin_mm=args.margin_mm,
        stroke_w_mm=args.stroke_mm,
        font_size_mm=args.font_mm,
        font_mode=args.font_mode,
        earth_font_fraction=args.earth_font_fraction,
        label_gap_mm=args.label_gap_mm,
        row_gap_mm=args.row_gap_mm,
        layout=args.layout,
        grid_cols=args.grid_cols,
        grid_col_gap_mm=args.grid_col_gap_mm,
        force_mercury_target=args.force_mercury_mm,
    )

    # Tell it like it is in terminal output.
    mercury_d = scaled_planetary_diameters[0]
    max_d = max(scaled_planetary_diameters)
    print(f"Wrote: {out_path.resolve()}")
    print(f"Initial scaling: Mercury = {mercury_d:.2f} mm (target {args.mercury_mm:.2f} mm)")
    print(f"Largest planet diameter (pre-fit): {max_d:.2f} mm")
    if not args.force_mercury_mm:
        print(f"Auto-fit to page is enabled (layout={args.layout}); output may be uniformly down-scaled to fit.")
    else:
        print(f"Auto-fit is DISABLED (layout={args.layout}); output may overflow the page if too large.")


if __name__ == "__main__":
    main()