"""Checks for the exoplanet poster's numbers, words and layout.

They read only the committed export, so they run on a fresh clone:

    python3 -m pytest posters/exoplanets
"""
import copy as copying
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import make_exoplanet_poster as poster  # noqa: E402


@pytest.fixture(scope="module")
def data():
    return poster.load()


def every_word(text):
    """All the poster's words but the disclosure, whose date is when the AI was used."""
    return json.dumps({key: value for key, value in text.items() if key != "disclosure"},
                      ensure_ascii=False)


def test_counts_come_from_the_2026_11_29_snapshot(data):
    text = poster.copy(data)
    assert text["intro"].startswith("6,473 planets have been found")
    assert "as of November 29, 2026" in text["intro"]
    found = [panel["found"] for panel in text["detect"]]
    assert found[0] == "4,800 planets found this way."
    assert found[1] == "1,204 planets found this way."
    assert dict(text["measured"])["Mass and size, so its density"] == 1754
    assert "About 4." in text["confirm_ratio_answer"]


def test_derived_answers_match_the_kiosk(data):
    answers = [panel["answer"] for panel in poster.copy(data)["detect"]]
    assert answers[0].startswith("About 1.0 percent") and "1 part in 12,000" in answers[0]
    assert answers[1].startswith("About 28 miles per hour (45 km/h), every 12 years")
    assert answers[2].startswith("About 4 billion times, half lit. Jupiter: about 720 million")
    assert "1992" in answers[4] and "1995" in answers[4]
    assert answers[5].startswith("About 7,400 km (4,600 miles)")


def test_methods_carry_the_kiosks_names_and_numbers(data):
    headings = [panel["heading"] for panel in poster.copy(data)["detect"]]
    names = [f"{card['number']}  {card['name']}" for card in data["methods"]["cards"]]
    assert all(heading.startswith(name) for heading, name in zip(headings, names, strict=True))


def test_no_snapshot_figure_is_typed_in(data):
    """Rebuild the words from an export with every count changed: none of the
    real counts may survive, so a yearly refresh updates the whole poster."""
    doctored = copying.deepcopy(data)
    doctored["snapshot"]["date"] = "2031-03-07"
    doctored["total"]["planets"] = 9137
    for index, card in enumerate(doctored["methods"]["cards"]):
        card["planets"] = 1111 * (index + 2) + 7
    for index, entry in enumerate(doctored["properties"]):
        entry["planets"] = 7011 + index * 101
    doctored["density"]["planets"] = 2913
    doctored["spectra"].update(transmission=211, emission=97)
    doctored["detectedBy"]["transitAndRadialVelocity"] = 2023
    doctored["confirm"]["kepler"]["bins"] = {"confirmed": 3001, "falsePositive": 5003,
                                             "undecided": 1007}
    real = every_word(poster.copy(data))
    fake = every_word(poster.copy(doctored))
    figures = ["6,473", "4,800", "1,204", "2,748", "4,839", "1,977", "1,347",
               "November 29, 2026"]
    for figure in figures:
        assert figure in real, figure
        assert not re.search(rf"(^|[^0-9,]){re.escape(figure)}($|[^0-9,])", fake), figure
    assert "9,137" in fake and "March 7, 2031" in fake
    measured = dict(poster.copy(doctored)["measured"])
    assert measured["Mass and size, so its density"] == 2913
    assert measured["Starlight through its air"] == 211


def test_large_numbers_round_to_two_figures():
    assert poster.large(7.24e8) == "720 million"
    assert poster.large(3.99e9) == "4 billion"
    assert poster.large(3.3e6) == "3.3 million"
    assert poster.significant(724.1, 2) == "720"
    assert poster.significant(1.01, 2) == "1.0"


def test_every_panel_fits(data):
    poster.check_fit(poster.copy(data))


def test_no_red_ink():
    """The poster must read under the observatory's red lights."""
    for colour in (poster.MIDNIGHT, poster.WHITE, poster.LIGHT_GRAY, poster.LIGHT_INDIGO):
        red, green, blue = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
        assert not (red > 150 and green < 100 and blue < 100), colour


def test_preview_builds_within_the_margins(tmp_path, data):
    bottom = poster.build("test", preview_only=True, data=data, output=tmp_path)
    assert bottom <= poster.TRIM_IN[1] - poster.MARGIN_IN + 0.05
    assert (tmp_path / "exoplanet-poster-test-preview.png").exists()
