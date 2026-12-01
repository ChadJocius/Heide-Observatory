"""Checks for the Clavius poster's numbers, copy, and source requests.

None of these need the source images, so they run on a fresh clone:

    python3 -m pytest posters/clavius
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import make_clavius_poster as poster  # noqa: E402


def test_frame_angle_matches_caption():
    assert round(poster.frame_arcsec()) == 161


def test_one_arcsecond_spans_about_1_86_km():
    assert math.isclose(poster.km_per_arcsec(), 1.864, abs_tol=0.001)


def test_diffraction_spot_is_half_a_kilometer_at_the_earth():
    assert math.isclose(poster.airy_fwhm_arcsec(), 0.270, abs_tol=0.002)
    assert math.isclose(poster.space_fwhm_km(), 0.50, abs_tol=0.01)


def test_ground_blur_rounds_to_4_km():
    assert round(poster.ground_fwhm_km()) == 4


def test_clavius_is_seen_at_half_height():
    assert math.isclose(poster.slant_factor(), 0.50, abs_tol=0.01)


def test_camera_fields_in_arcminutes():
    side = [round(angle / 60) for angle in poster.camera_field_arcsec(714.0)]
    main = [round(angle / 60) for angle in poster.camera_field_arcsec(2939.0)]
    assert side == [54, 30]
    assert main == [13, 7]


def test_moon_overflows_the_short_side_of_the_side_scope_field():
    moon_arcmin = 2 * poster.MOON_RADIUS_KM / poster.km_per_arcsec() / 60
    short_side = poster.camera_field_arcsec(714.0)[1] / 60
    assert short_side < moon_arcmin < 2 * short_side


def test_observatory_is_the_frame_centre():
    assert poster.earth_offset_km(*poster.OBSERVATORY) == (0.0, 0.0)


def test_towns_fall_inside_the_frame():
    half_width, half_height = poster.FRAME_KM[0] / 2, poster.FRAME_KM[1] / 2
    for latitude, longitude in poster.TOWNS.values():
        east, north = poster.earth_offset_km(latitude, longitude)
        assert abs(east) < half_width and abs(north) < half_height


def test_captions_fit_four_lines():
    for _, body in poster.copy()["panels"]:
        lines = poster.wrap(body, "EBGaramond-Regular.ttf", 22, poster.PANEL_IN[0])
        assert len(lines) <= 4


def test_copy_follows_the_style_guide():
    copy = poster.copy()
    panels = [part for panel in copy.pop("panels") for part in panel]
    text = " ".join(list(copy.values()) + panels)
    for british in ("colour", "centre", "modelled", "metre"):
        assert british not in text.lower()
    assert "'" not in text
    assert "Charles and Kathryn Heide Observatory" in text
    assert "Wonder. Observe. Understand." in text
    assert "17-inch telescope" in text


def test_wms_request_carries_box_size_and_time():
    url = poster.wms_url(*poster.SOURCES["earth_kenosha.png"])
    assert "BBOX=-89.8%2C41.27%2C-85.97%2C43.97" in url
    assert "WIDTH=4174" in url and "HEIGHT=2942" in url
    assert "TIME=2000-12-01" in url
