#!/usr/bin/env python3
"""Build the "Looking back from the Moon" poster (18 x 24 in, portrait).

The observatory's 17-inch telescope, turned around: four panels at one
angular scale.
  1. Clavius as the PlaneWave CDK17 sees it from the observatory, blurred by
     the telescope and by the air above it.
  2. The observatory's surroundings as the same telescope would see them from
     Clavius, blurred by the telescope only (the air sits next to the target,
     so it barely blurs the view from 384,000 km away).
  3. Clavius drawn flat and laid over the Kenosha area.
  4. The whole Moon with the field of the observatory's Player One Uranus-C Pro
     camera on its Astro-Tech AT102EDL side scope, the field the same camera
     would have on the CDK17, and the frame of panels 1-3.

Source images are public domain and are not committed; fetch them once:

    python3 make_clavius_poster.py fetch
    python3 make_clavius_poster.py build --version v01

  Moon:  LROC WAC global mosaic, layer luna_wac_global (NASA/GSFC/Arizona
         State University), from the LROC WMS at wms.im-ldi.com.
  Earth: Landsat WELD true-color annual composite for 2000, from NASA GIBS.

Output goes to output/ (git-ignored): a print PDF with 0.125 in bleed and
embedded fonts, a 300 dpi PNG, and a small preview PNG.

Adapted from the figure generator first written for the ObservatoryDirectorship
workspace (moon-view/make_moon_view.py, 2026-11-28). Type is EB Garamond
(SIL Open Font License, posters/fonts/eb-garamond/); colors and logo follow the
Heide Observatory Style Guide, Version 1.0.
"""
import argparse
import math
import ssl
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUTPUT = HERE / "output"
FONTS = HERE.parent / "fonts" / "eb-garamond"
LOGOS = {
    "tile": HERE.parent / "assets" / "heide-observatory-logo-2026-black-on-white.png",
    "white": HERE.parent / "assets" / "heide-observatory-logo-2026-white-on-transparent.png",
}

# --- Physics and geometry -------------------------------------------------
ARCSEC = math.pi / 648000
EARTH_MOON_KM = 384400.0          # mean center-to-center distance
MOON_RADIUS_KM = 1737.4
EARTH_RADIUS_KM = 6371.0
APERTURE_M = 0.432                # PlaneWave CDK17
FOCAL_LENGTH_MM = 2939.0
WAVELENGTH_M = 550e-9
SEEING_ARCSEC = 2.0
CLAVIUS = (-58.62, -14.73, 231.0)  # latitude, longitude (deg), diameter (km)
OBSERVATORY = (42.6205, -87.8834)
TOWNS = {
    "Milwaukee": (43.0389, -87.9065),
    "Racine": (42.7261, -87.7829),
    "Kenosha": (42.5847, -87.8212),
    "Waukegan": (42.3636, -87.8448),
    "Chicago": (41.8781, -87.6298),
    "Lake Geneva": (42.5917, -88.4334),
}
SENSOR_MM = (3856 * 0.0029, 2180 * 0.0029)   # Player One Uranus-C Pro (IMX585)
SIDE_SCOPE_FOCAL_MM = 714.0                  # Astro-Tech AT102EDL, 102 mm f/7

FRAME_KM = (300.0, 225.0)
KM_PER_PIXEL = 0.125                         # 2400 x 1800 px panels
FIELD_PANEL_KM = (6600.0, 4950.0)
FIELD_KM_PER_PIXEL = 2.75

SOURCES = {
    "moon_clavius.png": (
        "https://wms.im-ldi.com/", "luna_wac_global", "IAU2000:30100",
        (-34.0, -70.0, 6.0, -48.0), (5120, 2816), None),
    "moon_nearside.png": (
        "https://wms.im-ldi.com/", "luna_wac_global", "IAU2000:30100",
        (-90.0, -90.0, 90.0, 90.0), (2880, 2880), None),
    "earth_kenosha.png": (
        "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi",
        "Landsat_WELD_CorrectedReflectance_TrueColor_Global_Annual", "EPSG:4326",
        (-89.80, 41.27, -85.97, 43.97), (4174, 2942), "2000-12-01"),
}


def km_per_arcsec(distance_km=EARTH_MOON_KM):
    return distance_km * ARCSEC


def airy_fwhm_arcsec(aperture_m=APERTURE_M, wavelength_m=WAVELENGTH_M):
    return 1.029 * wavelength_m / aperture_m / ARCSEC


def ground_fwhm_km(seeing_arcsec=SEEING_ARCSEC):
    return math.hypot(seeing_arcsec, airy_fwhm_arcsec()) * km_per_arcsec()


def space_fwhm_km():
    return airy_fwhm_arcsec() * km_per_arcsec()


def frame_arcsec(width_km=FRAME_KM[0], distance_km=EARTH_MOON_KM):
    return width_km / distance_km / ARCSEC


def camera_field_arcsec(focal_length_mm):
    return tuple(size / focal_length_mm / ARCSEC for size in SENSOR_MM)


def camera_field_km(focal_length_mm):
    return tuple(angle * km_per_arcsec() for angle in camera_field_arcsec(focal_length_mm))


def moon_to_sky(latitude, longitude):
    """Orthographic position (km) seen from the mean sub-Earth point."""
    phi, lam = math.radians(latitude), math.radians(longitude)
    return (MOON_RADIUS_KM * math.cos(phi) * math.sin(lam),
            MOON_RADIUS_KM * math.sin(phi))


def sky_to_moon(x_km, y_km):
    phi = np.arcsin(np.clip(y_km / MOON_RADIUS_KM, -1, 1))
    lam = np.arcsin(np.clip(x_km / (MOON_RADIUS_KM * np.cos(phi)), -1, 1))
    return np.degrees(phi), np.degrees(lam)


def plan_to_moon(east_km, north_km, centre=CLAVIUS):
    """Inverse orthographic projection centered on a point of the Moon."""
    phi0, lam0 = math.radians(centre[0]), math.radians(centre[1])
    rho = np.hypot(east_km, north_km)
    c = np.arcsin(np.clip(rho / MOON_RADIUS_KM, -1, 1))
    safe_rho = np.where(rho == 0, 1.0, rho)
    phi = np.arcsin(np.cos(c) * math.sin(phi0)
                    + north_km * np.sin(c) * math.cos(phi0) / safe_rho)
    lam = lam0 + np.arctan2(east_km * np.sin(c),
                            rho * np.cos(c) * math.cos(phi0)
                            - north_km * np.sin(c) * math.sin(phi0))
    return np.degrees(phi), np.degrees(lam)


def slant_factor(centre=CLAVIUS):
    """How much a feature is squashed toward the limb, seen from Earth."""
    return math.cos(math.radians(centre[0])) * math.cos(math.radians(centre[1]))


def earth_offset_km(latitude, longitude, centre=OBSERVATORY):
    """East and north offsets (km) of a place from the center point."""
    east = (EARTH_RADIUS_KM * math.radians(longitude - centre[1])
            * math.cos(math.radians(centre[0])))
    north = EARTH_RADIUS_KM * math.radians(latitude - centre[0])
    return east, north


# --- Fetching --------------------------------------------------------------
def wms_url(base, layer, srs, box, size, time=None):
    query = {"SERVICE": "WMS", "VERSION": "1.1.1", "REQUEST": "GetMap",
             "LAYERS": layer, "STYLES": "", "SRS": srs,
             "BBOX": ",".join(f"{value:g}" for value in box),
             "WIDTH": size[0], "HEIGHT": size[1], "FORMAT": "image/png"}
    if time:
        query["TIME"] = time
    return base + "?" + urllib.parse.urlencode(query)


def tls_context():
    """Use certifi's certificates when present (python.org builds on macOS ship none)."""
    try:
        import certifi
    except ImportError:
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=certifi.where())


def fetch(force=False):
    DATA.mkdir(exist_ok=True)
    context = tls_context()
    for name, (base, layer, srs, box, size, time) in SOURCES.items():
        target = DATA / name
        if target.exists() and not force:
            print(f"{name}: present")
            continue
        url = wms_url(base, layer, srs, box, size, time)
        print(f"{name}: fetching {url}")
        with urllib.request.urlopen(url, timeout=600, context=context) as response:
            target.write_bytes(response.read())


def load(name):
    with Image.open(DATA / name) as image:
        return np.asarray(image.convert("RGB"), dtype=float)


# --- Panels ------------------------------------------------------------------
def frame_grid():
    width = int(FRAME_KM[0] / KM_PER_PIXEL)
    height = int(FRAME_KM[1] / KM_PER_PIXEL)
    columns, rows = np.meshgrid(np.arange(width), np.arange(height))
    east = (columns - width / 2) * KM_PER_PIXEL
    north = (height / 2 - rows) * KM_PER_PIXEL
    return east, north


def sample(image, rows, columns):
    channels = [ndimage.map_coordinates(image[..., k], [rows, columns], order=1)
                for k in range(3)]
    return np.stack(channels, axis=-1)


def sample_moon(moon, latitude, longitude):
    height, width = moon.shape[:2]
    lon_min, lat_min, lon_max, lat_max = SOURCES["moon_clavius.png"][3]
    columns = (longitude - lon_min) * width / (lon_max - lon_min)
    rows = (lat_max - latitude) * height / (lat_max - lat_min)
    return sample(moon, rows, columns)


def render_moon(moon):
    east, north = frame_grid()
    x0, y0 = moon_to_sky(CLAVIUS[0], CLAVIUS[1])
    return sample_moon(moon, *sky_to_moon(x0 + east, y0 + north))


def render_moon_plan(moon):
    return sample_moon(moon, *plan_to_moon(*frame_grid()))


def render_earth(earth):
    east, north = frame_grid()
    latitude = OBSERVATORY[0] + np.degrees(north / EARTH_RADIUS_KM)
    longitude = OBSERVATORY[1] + np.degrees(
        east / (EARTH_RADIUS_KM * np.cos(np.radians(latitude))))
    height, width = earth.shape[:2]
    lon_min, lat_min, lon_max, lat_max = SOURCES["earth_kenosha.png"][3]
    columns = (longitude - lon_min) * width / (lon_max - lon_min)
    rows = (lat_max - latitude) * height / (lat_max - lat_min)
    return sample(earth, rows, columns)


def blur(image, fwhm_km):
    sigma = fwhm_km / KM_PER_PIXEL / 2.355
    return np.stack([ndimage.gaussian_filter(image[..., k], sigma)
                     for k in range(3)], axis=-1)


def to_pixel(east, north):
    width, height = FRAME_KM[0] / KM_PER_PIXEL, FRAME_KM[1] / KM_PER_PIXEL
    return width / 2 + east / KM_PER_PIXEL, height / 2 - north / KM_PER_PIXEL


def label_font(size):
    return ImageFont.truetype(str(FONTS / "EBGaramond-SemiBold.ttf"), size)


def label(draw, xy, text, size=64, anchor="la"):
    draw.text(xy, text, font=label_font(size), fill="white", anchor=anchor,
              stroke_width=max(3, size // 9), stroke_fill=(11, 23, 52))


def scale_bar(draw, height):
    x, y = 80, height - 120
    for length_km, text, dy in ((50, "50 km", 0), (30 * 1.609344, "30 miles", 70)):
        end = x + length_km / KM_PER_PIXEL
        draw.line([(x, y + dy), (end, y + dy)], fill=(11, 23, 52), width=22)
        draw.line([(x, y + dy), (end, y + dy)], fill="white", width=12)
        label(draw, (end + 24, y + dy), text, size=56, anchor="lm")


def mark_towns(draw):
    for name, (latitude, longitude) in TOWNS.items():
        u, v = to_pixel(*earth_offset_km(latitude, longitude))
        draw.ellipse([u - 13, v - 13, u + 13, v + 13], fill="white",
                     outline=(11, 23, 52), width=4)
        left = name == "Lake Geneva"
        label(draw, (u - 26 if left else u + 26, v), name, size=70,
              anchor="rm" if left else "lm")
    u, v = to_pixel(0, 0)
    for width, colour in ((16, (11, 23, 52)), (8, "white")):
        draw.ellipse([u - 30, v - 30, u + 30, v + 30], outline=colour, width=width)
        draw.line([(u - 22, v - 22), (u - 84, v - 84)], fill=colour, width=width)
    label(draw, (u - 92, v - 92), "Heide Observatory", size=74, anchor="rb")


def field_pixel(x_km, y_km):
    width = FIELD_PANEL_KM[0] / FIELD_KM_PER_PIXEL
    height = FIELD_PANEL_KM[1] / FIELD_KM_PER_PIXEL
    return width / 2 + x_km / FIELD_KM_PER_PIXEL, height / 2 - y_km / FIELD_KM_PER_PIXEL


def field_box(draw, centre_km, size_km, colour, width=9, dashed=False):
    left, upper = field_pixel(centre_km[0] - size_km[0] / 2, centre_km[1] + size_km[1] / 2)
    right, lower = field_pixel(centre_km[0] + size_km[0] / 2, centre_km[1] - size_km[1] / 2)
    if not dashed:
        draw.rectangle([left, upper, right, lower], outline=colour, width=width)
        return left, upper, right, lower
    edges = [((left, upper), (right, upper)), ((right, upper), (right, lower)),
             ((right, lower), (left, lower)), ((left, lower), (left, upper))]
    for (x0, y0), (x1, y1) in edges:
        length = math.hypot(x1 - x0, y1 - y0)
        for start in np.arange(0, length, 44):
            end = min(start + 26, length)
            draw.line([(x0 + (x1 - x0) * start / length, y0 + (y1 - y0) * start / length),
                       (x0 + (x1 - x0) * end / length, y0 + (y1 - y0) * end / length)],
                      fill=colour, width=width)
    return left, upper, right, lower


def render_full_moon(nearside):
    width = int(FIELD_PANEL_KM[0] / FIELD_KM_PER_PIXEL)
    height = int(FIELD_PANEL_KM[1] / FIELD_KM_PER_PIXEL)
    columns, rows = np.meshgrid(np.arange(width), np.arange(height))
    x_km = (columns - width / 2) * FIELD_KM_PER_PIXEL
    y_km = (height / 2 - rows) * FIELD_KM_PER_PIXEL
    on_disk = np.hypot(x_km, y_km) < MOON_RADIUS_KM
    latitude, longitude = sky_to_moon(x_km, y_km)
    size = nearside.shape[0]
    image = sample(nearside, (90 - latitude) * size / 180, (longitude + 90) * size / 180)
    return np.where(on_disk[..., None], image, 0.0)


def field_panel(nearside):
    image = Image.fromarray(np.clip(render_full_moon(nearside), 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(image)
    left, upper, _, _ = field_box(draw, (0, 0), camera_field_km(SIDE_SCOPE_FOCAL_MM), "white")
    label(draw, (left + 30, upper + 24), "Camera on the side telescope", size=58)
    clavius = moon_to_sky(CLAVIUS[0], CLAVIUS[1])
    dashed_left, _, right, lower = field_box(draw, clavius, camera_field_km(FOCAL_LENGTH_MM),
                                             "white", dashed=True)
    label(draw, (right + 20, lower + 10), "Same camera on the 17-inch", size=54, anchor="lt")
    small_left, small_upper, _, small_lower = field_box(draw, clavius, FRAME_KM,
                                                        (226, 230, 240), width=6)
    middle = (small_upper + small_lower) / 2
    draw.line([(dashed_left - 30, middle), (small_left - 8, middle)],
              fill=(226, 230, 240), width=5)
    label(draw, (dashed_left - 44, middle), "Pictures 1–3", size=50, anchor="rm")
    return image


def panel_images(moon, earth, nearside):
    moon_view = render_moon(moon)
    earth_view = render_earth(earth)
    first = blur(moon_view, ground_fwhm_km())
    second = blur(earth_view, space_fwhm_km())
    third = 0.55 * earth_view + 0.45 * render_moon_plan(moon).mean(axis=-1, keepdims=True)
    images = [Image.fromarray(np.clip(p, 0, 255).astype(np.uint8))
              for p in (first, second, third)]
    draw = ImageDraw.Draw(images[0])
    u, v = to_pixel(0, 0)
    label(draw, (u, v + 190), "Clavius", size=68, anchor="mm")
    scale_bar(draw, images[0].height)
    for image in images[1:]:
        draw = ImageDraw.Draw(image)
        mark_towns(draw)
        scale_bar(draw, image.height)
    images.append(field_panel(nearside))
    return images


# --- Copy ---------------------------------------------------------------------
def copy():
    """All poster text, with the computed numbers filled in."""
    ground = ground_fwhm_km()
    space = space_fwhm_km()
    side = camera_field_arcsec(SIDE_SCOPE_FOCAL_MM)
    main = camera_field_arcsec(FOCAL_LENGTH_MM)
    return {
        "title": "Looking back from the Moon",
        "question": ("Our 17-inch telescope shows craters on the Moon. Carry it to the "
                     "Moon, point it back at Kenosha, and could it see the observatory? "
                     "Make a guess, then read picture 2."),
        "simulated": ("All four pictures are simulations at true scale, built from "
                      "spacecraft and satellite images."),
        "panels": [
            ("1  Clavius, seen from here",
             f"Clavius is a crater {CLAVIUS[2]:.0f} km ({CLAVIUS[2] / 1.609344:.0f} miles) "
             f"across. It lies near the Moon’s southern edge, so we see it at a slant and "
             f"it looks half as tall as it is wide. The air above the telescope blurs away "
             f"anything smaller than about {ground:.0f} km."),
            ("2  Home, seen from the Moon",
             f"The same telescope, standing in Clavius and aimed back at us. Our air is "
             f"now at the far end, where it barely blurs the view, so the finest detail is "
             f"about {space:.1f} km, a third of a mile. The whole observatory is far "
             f"smaller. From the Moon, our telescope could not see us."),
            ("3  Clavius laid over home",
             "Clavius drawn flat at the same scale, centered on the observatory. Its rim "
             "would enclose the lakeshore from Chicago to Milwaukee."),
            ("4  The Moon in our camera",
             "Our camera rides on a small telescope beside the big one. Its view (solid "
             "box) is just too short for the whole Moon, which spills over the top and "
             "bottom. On the 17-inch telescope it would see only the dashed box. The small "
             "box marks pictures 1–3."),
        ],
        "technical": (
            f"How this was made. Pictures 1–3 are each {FRAME_KM[0]:.0f} km wide, an angle "
            f"of {frame_arcsec():.0f} arcseconds from either end of the "
            f"{EARTH_MOON_KM:,.0f} km Earth–Moon distance (which varies by about 7 percent). "
            f"Telescope: PlaneWave CDK17, {APERTURE_M * 1000:.0f} mm aperture, "
            f"{FOCAL_LENGTH_MM:,.0f} mm focal length; diffraction spot "
            f"{airy_fwhm_arcsec():.2f} arcsecond at 550 nm; seeing {SEEING_ARCSEC:g} "
            f"arcseconds; blur modeled as a Gaussian. Camera: Player One Uranus-C Pro "
            f"({SENSOR_MM[0]:.1f} × {SENSOR_MM[1]:.1f} mm sensor) on an Astro-Tech AT102EDL "
            f"({SIDE_SCOPE_FOCAL_MM:.0f} mm), a {side[0] / 60:.0f} × {side[1] / 60:.0f} "
            f"arcminute field; on the CDK17, {main[0] / 60:.0f} × {main[1] / 60:.0f}. "
            f"Moon: LROC WAC global mosaic (NASA/GSFC/Arizona State University), seen from "
            f"the mean sub-Earth point, north up; picture 3 drawn flat. Earth: Landsat WELD "
            f"true-color annual composite, 2000 (NASA GIBS), seen straight down."),
        "credit": ("Charles and Kathryn Heide Observatory, "
                   "Hawthorn Hollow Nature Sanctuary and Arboretum, Kenosha, Wisconsin"),
        "tagline": "Wonder. Observe. Understand.",
        "disclosure": (
            "Disclosure of AI Use. Prepared with Claude Opus 5.5 (model ID "
            "claude-opus-5-5), made by Anthropic, on November 28, 2026. The AI wrote and "
            "tested the generator, computed the scales and resolution limits, composed "
            "the pictures and layout, and drafted the text, working from public NASA and "
            "Arizona State University imagery, PlaneWave’s CDK17 specifications, and the "
            "observatory’s equipment records. The highest data classification under SYS "
            "1031 of anything provided is Low Risk. William Parker, Associate Professor "
            "of Physics, is the author; he reviewed, edited, and takes responsibility for "
            "the final content."),
    }


# --- Layout -------------------------------------------------------------------
TRIM_IN = (18.0, 24.0)
BLEED_IN = 0.125
MARGIN_IN = 0.75
GAP_IN = 0.5
PANEL_IN = ((TRIM_IN[0] - 2 * MARGIN_IN - GAP_IN) / 2,
            (TRIM_IN[0] - 2 * MARGIN_IN - GAP_IN) / 2 * 0.75)
MIDNIGHT = "#0B1734"
WHITE = "#FFFFFF"
LIGHT_GRAY = "#E2E6F0"
LIGHT_INDIGO = "#80879F"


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


def build(version, preview_only=False, logo_style="white"):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import font_manager
    import matplotlib.pyplot as plt

    for path in FONTS.glob("*.ttf"):
        font_manager.fontManager.addfont(str(path))
    matplotlib.rcParams["pdf.fonttype"] = 42
    regular = font_manager.FontProperties(fname=str(FONTS / "EBGaramond-Regular.ttf"))
    medium = font_manager.FontProperties(fname=str(FONTS / "EBGaramond-Medium.ttf"))
    semibold = font_manager.FontProperties(fname=str(FONTS / "EBGaramond-SemiBold.ttf"))
    italic = font_manager.FontProperties(fname=str(FONTS / "EBGaramond-Italic.ttf"))

    text = copy()
    images = panel_images(load("moon_clavius.png"), load("earth_kenosha.png"),
                          load("moon_nearside.png"))

    width, height = TRIM_IN[0] + 2 * BLEED_IN, TRIM_IN[1] + 2 * BLEED_IN
    figure = plt.figure(figsize=(width, height), facecolor=MIDNIGHT)

    def put(x_in, top_in, string, size, colour, props, **kwargs):
        """Place text by its top edge, in trim inches from the top-left corner."""
        figure.text((x_in + BLEED_IN) / width, 1 - (top_in + BLEED_IN) / height, string,
                    fontsize=size, color=colour, fontproperties=props, va="top",
                    **kwargs)

    def paragraph(x_in, top_in, string, size, colour, props, font_file, width_in,
                  leading=1.3):
        lines = wrap(string, font_file, size, width_in)
        for number, line in enumerate(lines):
            put(x_in, top_in + number * size * leading / 72, line, size, colour, props)
        return top_in + len(lines) * size * leading / 72

    def image_axes(left_in, top_in, size_in):
        return figure.add_axes([(left_in + BLEED_IN) / width,
                                1 - (top_in + size_in[1] + BLEED_IN) / height,
                                size_in[0] / width, size_in[1] / height])

    content = TRIM_IN[0] - 2 * MARGIN_IN
    put(MARGIN_IN, MARGIN_IN, text["title"], 98, WHITE, semibold)
    y = paragraph(MARGIN_IN, MARGIN_IN + 1.6, text["question"], 30, LIGHT_GRAY, regular,
                  "EBGaramond-Regular.ttf", content, leading=1.25)
    y = paragraph(MARGIN_IN, y + 0.08, text["simulated"], 22, LIGHT_GRAY, regular,
                  "EBGaramond-Regular.ttf", content)

    grid_top = y + 0.3
    caption_height = 2.45
    caption_lines = 4
    for index, (image, (heading, body)) in enumerate(zip(images, text["panels"])):
        left = MARGIN_IN + (index % 2) * (PANEL_IN[0] + GAP_IN)
        top = grid_top + (index // 2) * (PANEL_IN[1] + caption_height)
        axes = image_axes(left, top, PANEL_IN)
        axes.imshow(np.asarray(image), interpolation="lanczos", aspect="auto")
        axes.set_axis_off()
        if len(wrap(body, "EBGaramond-Regular.ttf", 22, PANEL_IN[0])) > caption_lines:
            raise ValueError(f"caption {index + 1} runs past {caption_lines} lines")
        put(left, top + PANEL_IN[1] + 0.18, heading, 32, WHITE, semibold)
        paragraph(left, top + PANEL_IN[1] + 0.74, body, 22, LIGHT_GRAY, regular,
                  "EBGaramond-Regular.ttf", PANEL_IN[0])

    footer_top = grid_top + 2 * (PANEL_IN[1] + caption_height) - 0.1
    tile = 1.9
    text_width = content - tile - 0.4
    y = paragraph(MARGIN_IN, footer_top, text["technical"], 13, LIGHT_INDIGO, regular,
                  "EBGaramond-Regular.ttf", text_width, leading=1.25)
    put(MARGIN_IN, y + 0.1, text["credit"], 18, WHITE, medium)
    put(MARGIN_IN, y + 0.42, text["tagline"], 18, LIGHT_GRAY, italic)
    y = paragraph(MARGIN_IN, y + 0.8, text["disclosure"], 10.5, LIGHT_INDIGO, regular,
                  "EBGaramond-Regular.ttf", text_width, leading=1.25)
    if y > TRIM_IN[1] - MARGIN_IN + 0.05:
        raise ValueError(f"footer ends {y:.2f} in from the top, past the bottom margin")

    logo_left = TRIM_IN[0] - MARGIN_IN - tile
    logo_top = TRIM_IN[1] - MARGIN_IN - tile
    with Image.open(LOGOS[logo_style]) as logo:
        axes = image_axes(logo_left, logo_top, (tile, tile))
        # Resample once, here, to the exact print size: Pillow premultiplies
        # alpha, while matplotlib's resampling rings on the logo's thin strokes.
        side = round(tile * 300)
        if logo_style == "tile":
            pixels = np.asarray(logo.convert("RGB").resize((side, side), Image.LANCZOS))
        else:
            pixels = np.asarray(logo.convert("RGBA").resize((side, side), Image.LANCZOS)).copy()
            pixels[..., :3] = 255
        axes.imshow(pixels, interpolation="none")
        axes.set_axis_off()

    OUTPUT.mkdir(exist_ok=True)
    stem = OUTPUT / f"clavius-poster-{version}"
    figure.savefig(OUTPUT / f"clavius-poster-{version}-preview.png", dpi=50, facecolor=MIDNIGHT)
    if not preview_only:
        for suffix in (".pdf", ".png"):
            # Write beside the target and rename, so a synced or indexed old copy
            # is never overwritten in place.
            partial = stem.with_name(stem.name + ".partial" + suffix)
            figure.savefig(partial, dpi=300, facecolor=MIDNIGHT)
            partial.replace(stem.with_suffix(suffix))
    plt.close(figure)
    return footer_top, y


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    fetch_command = commands.add_parser("fetch", help="download the source images")
    fetch_command.add_argument("--force", action="store_true")
    build_command = commands.add_parser("build", help="render the poster")
    build_command.add_argument("--version", default="v01")
    build_command.add_argument("--preview-only", action="store_true")
    build_command.add_argument("--logo", choices=sorted(LOGOS), default="white",
                               help="tile: approved black-on-white mark on its own white "
                                    "square; white: the white-on-transparent 2026 mark")
    arguments = parser.parse_args()
    if arguments.command == "fetch":
        fetch(arguments.force)
    else:
        build(arguments.version, arguments.preview_only, arguments.logo)
        print(f"Frame {frame_arcsec():.0f} arcsec; from the ground {ground_fwhm_km():.2f} km; "
              f"from the Moon {space_fwhm_km():.2f} km; output in {OUTPUT}")


if __name__ == "__main__":
    main()
