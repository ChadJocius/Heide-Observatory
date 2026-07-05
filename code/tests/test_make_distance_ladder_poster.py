"""Tests for make_distance_ladder_poster.py.

Covers the content data (rung ordering, science regression guards, word
budgets), the log-axis layout math, output versioning, icon rendering, and
end-to-end export smoke tests.
"""
from __future__ import annotations

import colorsys
import re

import matplotlib.pyplot as plt
import numpy as np
import pytest

import make_distance_ladder_poster as poster


# === Content data ===
class TestRungData:
    def test_nine_rungs_numbered_bottom_up(self):
        assert len(poster.RUNGS) == 9
        assert [rung.number for rung in poster.RUNGS] == list(range(1, 10))

    def test_distances_strictly_increase(self):
        distances = [rung.distance_m for rung in poster.RUNGS]
        assert distances == sorted(distances)
        assert len(set(distances)) == len(distances)

    def test_distances_within_axis_bounds(self):
        for rung in poster.RUNGS:
            exponent = np.log10(rung.distance_m)
            assert poster.LOG_M_MIN <= exponent <= poster.LOG_M_MAX

    def test_methods_have_colors_and_names(self):
        for rung in poster.RUNGS:
            assert rung.method in poster.METHOD_COLORS
            assert rung.method in poster.METHOD_NAMES

    def test_icons_registered(self):
        for rung in poster.RUNGS:
            assert rung.icon in poster.OBJECT_ICONS

    def test_caption_word_budget(self):
        # Museum-label budget: captions chunked well under 50 words.
        for rung in poster.RUNGS:
            assert len(rung.caption.split()) <= 45, rung.title

    def test_one_liner_word_budget(self):
        for rung in poster.RUNGS:
            assert len(rung.one_liner.split()) <= 12, rung.title

    def test_no_type_iia_regression(self):
        # The standard-candle supernovae are Type Ia; "Type IIa" is an error.
        all_text = " ".join(
            rung.title + " " + rung.one_liner + " " + rung.caption
            for rung in poster.RUNGS
        )
        assert "IIa" not in all_text

    def test_relative_map_precedes_absolute_au(self):
        # Science-audit ordering: Copernicus/Kepler relative map (rung 4)
        # must come before the transit/radar absolute scale (rung 5).
        titles = [rung.title for rung in poster.RUNGS]
        assert titles.index("A Map With No Scale Bar") < titles.index(
            "The Astronomical Unit"
        )

    def test_supernovae_and_redshift_are_separate_rungs(self):
        methods = [rung.method for rung in poster.RUNGS]
        assert "supernova" in methods
        assert "redshift" in methods


class TestCrosslinks:
    def test_reference_valid_rungs_low_to_high(self):
        numbers = {rung.number for rung in poster.RUNGS}
        for low, high in poster.CROSSLINKS:
            assert low in numbers
            assert high in numbers
            assert low < high

    def test_arc_count_within_design_cap(self):
        # Design research: at most 4-6 drawn cross-check arcs.
        assert 1 <= len(poster.CROSSLINKS) <= 6


class TestTimeline:
    @staticmethod
    def parse_year(label: str) -> int:
        text = label.lstrip("~")
        if text.endswith("BC"):
            return -int(re.sub(r"\D", "", text))
        return int(text.split("/")[0])

    def test_chronological_order(self):
        years = [self.parse_year(label) for label, _ in poster.TIMELINE]
        assert years == sorted(years)

    def test_events_are_short(self):
        for _, event in poster.TIMELINE:
            assert len(event.split()) <= 8, event


class TestColors:
    HEX_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")

    def all_meaningful_colors(self) -> dict[str, str]:
        colors = dict(poster.METHOD_COLORS)
        colors.update(ink=poster.INK, ink_dim=poster.INK_DIM,
                      arc=poster.ARC_COLOR)
        return colors

    def test_valid_hex(self):
        for name, value in self.all_meaningful_colors().items():
            assert self.HEX_PATTERN.match(value), name

    def test_no_saturated_red(self):
        # Red ink is invisible/ambiguous under red observatory lighting.
        for name, value in self.all_meaningful_colors().items():
            red, green, blue = poster.hex_to_rgb(value)
            hue, saturation, _ = colorsys.rgb_to_hsv(red, green, blue)
            is_red_hue = hue < 0.04 or hue > 0.96
            assert not (is_red_hue and saturation > 0.5), name


# === Layout math ===
class TestLayout:
    def test_distance_to_y_endpoints(self):
        assert poster.distance_to_y(10.0**poster.LOG_M_MIN) == pytest.approx(
            poster.AXIS_Y_BOTTOM
        )
        assert poster.distance_to_y(10.0**poster.LOG_M_MAX) == pytest.approx(
            poster.AXIS_Y_TOP
        )

    def test_distance_to_y_monotonic(self):
        samples = [poster.distance_to_y(10.0**e)
                   for e in np.linspace(poster.LOG_M_MIN, poster.LOG_M_MAX, 40)]
        assert samples == sorted(samples)

    def test_rung_centers_evenly_spaced_within_axis(self):
        centers = [poster.rung_center_y(i) for i in range(len(poster.RUNGS))]
        assert centers == sorted(centers)
        assert centers[0] > poster.AXIS_Y_BOTTOM
        assert centers[-1] < poster.AXIS_Y_TOP
        gaps = np.diff(centers)
        assert np.allclose(gaps, gaps[0])

    def test_cards_fit_between_title_and_bottom_band(self):
        top_edge = poster.rung_center_y(len(poster.RUNGS) - 1) \
            + poster.CARD_HEIGHT / 2
        bottom_edge = poster.rung_center_y(0) - poster.CARD_HEIGHT / 2
        assert top_edge < poster.TRIM_HEIGHT_IN - 2.0   # title band
        assert bottom_edge > poster.BOTTOM_BAND_TOP - 0.5


# === Versioning ===
class TestNextVersion:
    def test_empty_directory_starts_at_one(self, tmp_path, monkeypatch):
        monkeypatch.setattr(poster, "OUTPUT_DIR", tmp_path)
        assert poster.next_version() == 1

    def test_increments_past_highest(self, tmp_path, monkeypatch):
        monkeypatch.setattr(poster, "OUTPUT_DIR", tmp_path)
        for version in (1, 2, 9, 10):
            (tmp_path / f"distance_ladder_v{version:02d}.pdf").touch()
        assert poster.next_version() == 11

    def test_ignores_preview_and_pngs(self, tmp_path, monkeypatch):
        monkeypatch.setattr(poster, "OUTPUT_DIR", tmp_path)
        (tmp_path / "distance_ladder_preview.png").touch()
        (tmp_path / "distance_ladder_v03.png").touch()
        assert poster.next_version() == 1


# === Rendering ===
class TestIconRendering:
    def test_every_object_icon_draws_without_error(self):
        figure, ax = plt.subplots()
        try:
            for draw_icon in poster.OBJECT_ICONS.values():
                draw_icon(ax, 0.0, 0.0, 1.0)
        finally:
            plt.close(figure)

    def test_every_method_icon_draws_without_error(self):
        figure, ax = plt.subplots()
        try:
            for method in poster.METHOD_COLORS:
                poster.draw_method_icon(ax, method, 0.0, 0.0, 0.2)
            poster.draw_crosscheck_badge(ax, 0.0, 0.0)
        finally:
            plt.close(figure)


class TestExport:
    def test_preview_export_writes_png(self, tmp_path, monkeypatch):
        monkeypatch.setattr(poster, "OUTPUT_DIR", tmp_path)
        monkeypatch.setattr(poster, "PREVIEW_DPI", 20)
        figure = poster.build_poster(version=None)
        try:
            path = poster.export_preview(figure)
        finally:
            plt.close(figure)
        assert path.exists()
        assert path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"

    def test_versioned_export_writes_pdf_and_png(self, tmp_path, monkeypatch):
        monkeypatch.setattr(poster, "OUTPUT_DIR", tmp_path)
        monkeypatch.setattr(poster, "POSTER_DPI", 20)
        figure = poster.build_poster(version=1)
        try:
            paths = poster.export_poster(figure, version=1)
        finally:
            plt.close(figure)
        suffixes = {path.suffix for path in paths}
        assert suffixes == {".pdf", ".png"}
        for path in paths:
            assert path.exists()
            assert "v01" in path.name
        pdf_bytes = next(p for p in paths if p.suffix == ".pdf").read_bytes()
        assert pdf_bytes[:5] == b"%PDF-"
