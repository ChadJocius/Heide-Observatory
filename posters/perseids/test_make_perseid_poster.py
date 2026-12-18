"""Checks for the Perseid poster's numbers, words and layout.

They read only the committed data file, so they run on a fresh clone:

    python3 -m pytest posters/perseids
"""
import copy as copying
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import make_perseid_poster as poster  # noqa: E402


@pytest.fixture(scope="module")
def data():
    return poster.load()


def every_word(text):
    """All the poster's words but the sources and the disclosure."""
    return json.dumps({key: value for key, value in text.items()
                       if key not in ("disclosure", "technical")}, ensure_ascii=False)


def test_values_come_from_the_imo_calendar_and_jpl(data):
    text = poster.copy(data)
    assert "July 17 to August 24" in text["intro"]
    assert "109P/Swift-Tuttle, about 26 km (16 miles) across" in text["comet"]["answer"]
    assert "every 133 years" in text["comet"]["answer"]
    assert "59 km per second" in text["comet"]["speed"]
    assert "Geminids arrive at 35" in text["comet"]["speed"]
    assert "about two days" in text["season"]["answer"]


def test_sky_and_moon_answers(data):
    look = poster.copy(data)["look"]
    assert look["answer"].startswith("About three times as many")
    assert "never sets" in look["answer"] and "61° up by 4 am" in look["answer"]
    assert "full Moon 30° up hides more than half" in look["moon"]
    assert "half-lit Moon about a quarter" in look["moon"]


def test_peak_date_holds_across_the_yearly_table(data):
    """The date in the words covers every year in the table, not just one."""
    text = poster.copy(data)
    dates = {row["maximumCentral"][5:10] for row in data["yearly"]}
    assert dates == {"08-12", "08-13"}
    assert "August 12 or 13" in text["intro"] and "August 12 or 13" in text["season"]["answer"]


def test_poster_is_free_of_any_one_year(data):
    """Nothing in the body belongs to one year; years appear only in the sources
    and the disclosure."""
    assert not re.search(r"\b(19|20)\d\d\b", every_word(poster.copy(data)))


def test_comet_node_matches_the_shower(data):
    assert abs(data["comet"]["ascendingNodeDegrees"] - data["shower"]["maximumSolarLongitude"]) < 1.5


def test_no_figure_is_typed_in(data):
    """Rebuild the words from a doctored file: the real values must not survive."""
    doctored = copying.deepcopy(data)
    doctored["shower"]["speedKilometersPerSecond"] = 61
    doctored["comet"]["diameterKilometers"] = 30.0
    doctored["moonRuleOfThumb"][0]["shareLeft"] = 0.75
    words = every_word(poster.copy(doctored))
    assert "61 km per second" in words and "59 km" not in words
    assert "about 30 km" in words
    assert "hides about a quarter of them" in words


def test_preview_ends_inside_the_margins(tmp_path, data):
    bottom = poster.build("test", preview_only=True, data=data, output=tmp_path)
    assert bottom <= poster.TRIM_IN[1] - poster.MARGIN_IN + 0.05
