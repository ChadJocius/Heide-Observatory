"""Checks for the Geminid poster's numbers, words and layout.

They read only the committed data file, so they run on a fresh clone:

    python3 -m pytest posters/geminids
"""
import copy as copying
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import make_geminid_poster as poster  # noqa: E402


@pytest.fixture(scope="module")
def data():
    return poster.load()


def every_word(text):
    """All the poster's words but the sources and the disclosure."""
    return json.dumps({key: value for key, value in text.items()
                       if key not in ("disclosure", "technical")}, ensure_ascii=False)


def test_values_come_from_the_imo_calendar_and_jpl(data):
    text = poster.copy(data)
    assert "35 km per second" in text["streak"]["answer"]
    assert "grain of sand and a pea" in text["streak"]["answer"]
    assert "1.7 million miles" in text["rock"]["answer"]
    assert "59 km per second" in text["streak"]["answer"]
    assert "about 6 km (4 miles) across" in text["rock"]["answer"]
    assert "(0.14 AU)" in text["rock"]["answer"]
    assert "Every 1.4 years" in text["rock"]["answer"]
    assert "about 150 an hour" in text["look"]["rate"]


def test_sky_answers(data):
    look = poster.copy(data)["look"]["answer"]
    assert look.startswith("About four times as many")
    assert "rises about 5:30 pm" in look and "80° up at about 2 am" in look


def test_poster_is_free_of_any_one_year(data):
    """Nothing in the body belongs to one year; years appear only in the sources
    and the disclosure."""
    assert not re.search(r"\b(19|20)\d\d\b", every_word(poster.copy(data)))


def test_phaethon_crosses_earth_orbit_where_earth_is_at_the_peak(data):
    crossing = data["phaethonNearestToEarthOrbit"]
    assert abs(crossing["heliocentricLongitudeDegrees"]
               - crossing["earthLongitudeAtMaximumDegrees"]) < 2
    assert crossing["distanceAU"] < 0.03


def test_no_figure_is_typed_in(data):
    """Rebuild the words from a doctored file: the real values must not survive."""
    doctored = copying.deepcopy(data)
    doctored["shower"]["entrySpeedKilometersPerSecond"] = 41
    doctored["shower"]["zhr"] = 170
    doctored["phaethon"]["diameterKilometers"] = 9.0
    words = every_word(poster.copy(doctored))
    assert "41 km per second" in words and "35 km" not in words
    assert "about 170 an hour" in words
    assert "about 9 km" in words


def test_preview_ends_inside_the_margins(tmp_path, data):
    bottom = poster.build("test", preview_only=True, data=data, output=tmp_path)
    assert bottom <= poster.TRIM_IN[1] - poster.MARGIN_IN + 0.05
