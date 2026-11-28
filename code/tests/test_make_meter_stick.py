"""Tests for make_meter_stick.py.

Covers the exact unit lengths, tick placement limits, section splitting at
seams, the fit check at the default face width, and an end-to-end export.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ElementTree

import pytest

import make_meter_stick as stick

SVG_NAMESPACE = {"svg": "http://www.w3.org/2000/svg"}


def lane_by_label(fragment: str) -> stick.Lane:
    for face in stick.build_faces():
        for lane in face.lanes:
            if fragment in lane.label:
                return lane
    raise KeyError(fragment)


class TestUnitLengths:
    @pytest.mark.parametrize("fragment, expected_mm", [
        ("light-nanosecond", 299.792458),
        ("pico-AU", 149.5978707),
        ("atto-parsec", 30.85678),
        ("atto-light-year", 9.460730),
        ("nano-solar-radius", 695.7),
        ("nano-Earth-radii", 637.1),
        ("nano-lunar-distance", 384.4),
        ("micro-miles", 160.9344),
        ("micro-nautical-miles", 185.2),
    ])
    def test_unit_matches_exact_constants(self, fragment, expected_mm):
        assert lane_by_label(fragment).unit_mm == pytest.approx(
            expected_mm, rel=1e-6)

    def test_every_unit_fits_on_the_stick(self):
        for face in stick.build_faces():
            for lane in face.lanes:
                assert lane.unit_mm <= stick.DEFAULT_STICK_LENGTH_MM, lane.label

    def test_four_faces_in_order(self):
        assert [face.number for face in stick.build_faces()] == [1, 2, 3, 4]

    def test_labels_use_only_real_si_prefixes(self):
        forbidden = re.compile(r"decimicro|centimicro|millimicro", re.I)
        for face in stick.build_faces():
            for lane in face.lanes:
                assert not forbidden.search(lane.label), lane.label


class TestTicks:
    def test_no_tick_beyond_stick(self):
        for face in stick.build_faces():
            for lane in face.lanes:
                positions = stick.tick_positions(lane, 1000.0)
                assert max(x for x, _, _ in positions) <= 1000.0 + 1e-9

    def test_whole_unit_ticks_are_multiples(self):
        lane = lane_by_label("pico-AU")
        whole = [x for x, _, index in stick.tick_positions(lane, 1000.0)
                 if index is not None]
        assert len(whole) == 7
        assert whole[-1] == pytest.approx(6 * 149.5978707, rel=1e-9)

    def test_whole_unit_outranks_subdivision(self):
        lane = lane_by_label("inch")
        classes = {round(x, 6): tick_class
                   for x, tick_class, _ in stick.tick_positions(lane, 1000.0)}
        assert classes[25.4] == "major"
        assert classes[12.7] == "mid"
        assert classes[6.35] == "minor"

    def test_metric_millimeter_ticks(self):
        lane = lane_by_label("centimeter")
        positions = stick.tick_positions(lane, 1000.0)
        assert len(positions) == 1001


class TestSections:
    def test_single_section_by_default(self):
        assert stick.section_bounds(1000.0, None) == [(0.0, 1000.0)]

    def test_sections_cover_stick(self):
        bounds = stick.section_bounds(1000.0, 300.0)
        assert bounds[0][0] == 0.0
        assert bounds[-1][1] == 1000.0
        for (_, end), (start, _) in zip(bounds, bounds[1:]):
            assert end == start

    @pytest.mark.parametrize("section_length", [250.0, 300.0, 400.0])
    def test_each_tick_in_exactly_one_section(self, section_length):
        bounds = stick.section_bounds(1000.0, section_length)
        for face in stick.build_faces():
            ticks, _ = stick.layout_face(face, 1000.0)
            for tick in ticks:
                owners = [index for index, (start, end) in enumerate(bounds)
                          if stick.in_section(tick.x_mm, start, end,
                                              index == len(bounds) - 1)]
                assert len(owners) == 1, (face.number, tick.x_mm)


class TestFit:
    def test_no_problems_at_default_width(self):
        for face in stick.build_faces():
            assert stick.fit_problems(face, stick.DEFAULT_FACE_WIDTH_MM,
                                      1000.0) == []

    def test_no_seam_crossings_at_250_mm(self):
        bounds = stick.section_bounds(1000.0, 250.0)
        for face in stick.build_faces():
            assert stick.section_seam_problems(
                face, stick.DEFAULT_FACE_WIDTH_MM, 1000.0, bounds) == []

    def test_narrow_bar_is_reported(self):
        problems = []
        for face in stick.build_faces():
            problems += stick.fit_problems(face, 19.0, 1000.0)
        assert any("lanes need" in problem for problem in problems)


class TestExport:
    def test_writes_sections_and_preview(self, tmp_path):
        problems = stick.write_outputs(tmp_path, 25.4, 1000.0, 250.0,
                                       make_preview=False)
        assert problems == []
        files = sorted(path.name for path in tmp_path.glob("*.svg"))
        assert len(files) == 4 * 4 + 1
        root = ElementTree.parse(
            tmp_path / "meter_stick_face3_section2.svg").getroot()
        assert root.get("width") == "250.000mm"
        assert root.get("viewBox") == "0 0 250.000 25.400"
        lines = root.findall(".//svg:g[@id='engrave']/svg:line",
                             SVG_NAMESPACE)
        assert lines
        for line in lines:
            assert 0.0 <= float(line.get("x1")) <= 250.0
