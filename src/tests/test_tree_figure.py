#!/usr/bin/env python
#
# Author: Adrien CR Thob
# Copyright (C) 2026  Adrien CR Thob
#
# This file is part of the py-EnBiD-ananke project,
# <https://github.com/athob/py-EnBiD-ananke>,  which is licensed
# under the GNU General Public License v2.0 or later (GPL-2.0-or-later).
#
# The full copyright notice, including terms governing use, modification,
# and redistribution, is contained in the files LICENSE and COPYRIGHT,
# which can be found at the root of the source code distribution tree:
# - LICENSE <https://github.com/athob/py-EnBiD-ananke/blob/main/LICENSE>
# - COPYRIGHT <https://github.com/athob/py-EnBiD-ananke/blob/main/COPYRIGHT>
#
"""
Tests of the figure of the tree of EnBiD of the README (docs/source/_static/tree.svg). The script docs/make_tree_figures.py draws it from a
port of the tree of EnBiD, which these tests compare with the real EnBiD (run when the executables are built, and skipped otherwise): the
density of each particle, the mass over the volume of its box, has to be the one that EnBiD gives without smoothing, in 3 and in 6
dimensions, with the cuts of the lowest entropy and with the cuts in turn, with and without the correction of the faces. They also
check that the figure is what the script draws, and that what it shows is what the tree is.
"""
import importlib.util
import math
import pathlib
import re
import sys
import xml.etree.ElementTree

import numpy as np
import pytest

from ..enbid_ananke import CONSTANTS, DEFAULT_FOR_PARAMFILE, TTAGS, return_enbid, run_enbid
from .utils import in_tmp_wd

ROOT = pathlib.Path(__file__).resolve().parents[2]
STATIC = ROOT / "docs" / "source" / "_static"
README = (ROOT / "README.md").read_text(encoding="utf-8")
NAME = "tree.svg"
NUMBER = r"-?\d+(?:\.\d+)?"
HEIGHT = 250          # the height that the figure is not to go over: the figures are 680 wide, and not so tall that one takes the screen
built = CONSTANTS.enbid3d.is_file() and CONSTANTS.enbid6d.is_file()
needs_enbid = pytest.mark.skipif(not built, reason="EnBiD is not built (installing the package builds it)")


def load_generator():
    spec = importlib.util.spec_from_file_location("make_tree_figures_of_the_tests", ROOT / "docs" / "make_tree_figures.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


GENERATOR = load_generator()
FIGURE = GENERATOR.figures()[NAME]


def committed():
    return (STATIC / NAME).read_text(encoding="utf-8")


def sentences(svg):
    return ["".join(text.itertext()) for text in xml.etree.ElementTree.fromstring(svg).iter() if text.tag.endswith("}text")]


def particles_for_tests(dimensions, seed=31):
    """A clump that is thin along two axes, a compact one and a background, with gaps wide enough for the correction of the faces."""
    g = np.random.default_rng(seed)
    scales = np.array([0.3, 1.0, 2.0, 0.5, 1.5, 1.0][:dimensions])
    return np.vstack([g.normal(size=(300, dimensions)) * scales, g.normal(5, 0.4, size=(60, dimensions)),
                      g.uniform(-30, 30, size=(40, dimensions))])


# -- the port against the real EnBiD -----------------------------------------------------------------------------------------------

@needs_enbid
@in_tmp_wd
@pytest.mark.parametrize("dimensions", [3, 6])
@pytest.mark.parametrize("entropy", [True, False])
@pytest.mark.parametrize("part_boundary", [7, 0])
def test_the_port_gives_the_estimate_of_the_tree_that_enbid_gives_without_smoothing(dimensions, entropy, part_boundary):
    points = particles_for_tests(dimensions)
    velocities = points[:, 3:] if dimensions == 6 else None
    folder = run_enbid(points[:, :3], velocities=velocities, name="run", verbose=False, ngb=8, type_of_smoothing=0,
                       node_splitting_criterion=int(entropy), part_boundary=part_boundary)
    seen = np.loadtxt(folder / DEFAULT_FOR_PARAMFILE[TTAGS.fname])          # (the coordinates as EnBiD read them: the package centers the positions)
    _, leaves, densities = GENERATOR.build_tree(seen, entropy=entropy, part_boundary=part_boundary)
    np.testing.assert_allclose(densities, return_enbid(folder), rtol=2e-5)
    assert len(leaves) == len(points)


@pytest.mark.parametrize("dimensions", [3, 6])
def test_the_tree_of_the_port_does_not_depend_on_the_logarithm_of_numpy_which_another_library_rounds_otherwise_on_some_processors(monkeypatch, dimensions):
    points = particles_for_tests(dimensions)
    wanted = GENERATOR.build_tree(points)[2]
    real = np.log10

    def other_rounding(x, *args, **kwargs):
        """The logarithm of a single precision number, one ulp higher for about a third of the numbers: what another library may give."""
        result = real(x, *args, **kwargs)
        if isinstance(result, np.float32) and int(np.float32(x).view(np.int32)) * 2654435761 % 97 < 30:
            return np.nextafter(result, np.float32(np.inf))
        return result

    monkeypatch.setattr(np, "log10", other_rounding)
    fractions = [np.float32(k / 997) for k in range(1, 997)]
    assert 200 < sum(other_rounding(f) != real(f) for f in fractions) < 500          # (the logarithms that it changes are a third of them, not none or all)
    np.testing.assert_array_equal(GENERATOR.build_tree(points)[2], wanted)


def test_the_port_says_when_it_does_not_find_the_c_library_that_gives_it_the_logarithm_and_gives_what_the_library_gives_otherwise(monkeypatch):
    log10f = GENERATOR.LOG10F
    assert isinstance(log10f(np.float32(0.25)), np.float32) and log10f(np.float32(0.1)) == pytest.approx(-1.0, abs=1e-6) and log10f(np.float32(1.0)) == 0.0
    monkeypatch.setattr(GENERATOR.ctypes.util, "find_library", lambda name: None)
    with pytest.raises(RuntimeError, match="libm"):
        GENERATOR.load_log10f()


@needs_enbid
@in_tmp_wd
def test_the_correction_of_the_faces_changes_the_densities_of_those_particles_and_the_port_does_it_too():
    points = particles_for_tests(3)
    folder = run_enbid(points, name="run", verbose=False, ngb=8, type_of_smoothing=0, part_boundary=7)
    seen = np.loadtxt(folder / DEFAULT_FOR_PARAMFILE[TTAGS.fname])
    corrected = GENERATOR.build_tree(seen, part_boundary=7)[2]
    not_corrected = GENERATOR.build_tree(seen, part_boundary=0)[2]
    assert np.abs(np.log(corrected / not_corrected)).max() > 1            # (this set has faces that are pulled in)


def test_the_port_does_not_do_the_correction_of_the_leaves_only():
    with pytest.raises(NotImplementedError):
        GENERATOR.build_tree(GENERATOR.toy_particles(), part_boundary=1)


# -- what the figure shows is what the tree is ------------------------------------------------------------------------------------------

def test_each_box_of_the_toy_holds_one_particle_and_together_they_are_the_first_box():
    points = GENERATOR.toy_particles()
    for entropy in (True, False):
        root, leaves, _ = GENERATOR.build_tree(points, entropy=entropy)
        assert len(points) == GENERATOR.PARTICLES == 44 and len(leaves) == 44
        assert sorted(int(leaf.indices[0]) for leaf in leaves) == list(range(44)) and all(len(leaf.indices) == 1 for leaf in leaves)
        assert sum(float(np.prod(leaf.high - leaf.low)) for leaf in leaves) == pytest.approx(float(np.prod(root.high - root.low)))
        assert len(GENERATOR.internal_nodes(root)) == 43


def test_a_cut_is_halfway_between_the_two_middle_particles_and_halves_them_with_the_extra_one_above():
    points = GENERATOR.toy_particles().astype(np.float32).astype(np.float64)
    for entropy in (True, False):
        root = GENERATOR.build_tree(points, entropy=entropy)[0]
        for node in GENERATOR.internal_nodes(root):
            along = np.sort(points[node.indices, node.axis])
            below = len(along) // 2
            assert node.cut == pytest.approx((along[below - 1] + along[below]) / 2)
            assert len(node.left.indices) == below and len(node.right.indices) == len(along) - below


def test_the_first_cut_of_the_entropy_tree_is_along_the_axis_of_lowest_entropy_and_that_of_the_other_tree_along_the_second_axis():
    points = GENERATOR.toy_particles()
    entropy_root, alternating_root = GENERATOR.build_tree(points, entropy=True)[0], GENERATOR.build_tree(points, entropy=False)[0]
    assert entropy_root.axis == int(np.argmin(entropy_root.entropies)) == 1 and entropy_root.entropies[1] < entropy_root.entropies[0]
    assert alternating_root.axis == 1                                      # (the code starts with the axis after the first: (2 + 1) % 2)
    for node in GENERATOR.internal_nodes(alternating_root):
        for child in (node.left, node.right):
            if child.left is not None:
                assert child.axis == (node.axis + 1) % 2
    assert any(node.axis != (parent.axis + 1) % 2 for parent in GENERATOR.internal_nodes(entropy_root)
               for node in (parent.left, parent.right) if node.left is not None)       # (the cuts of the entropy do not alternate)


def test_the_entropy_of_the_first_cut_is_that_of_the_particles_in_as_many_equal_bins_as_particles():
    points = GENERATOR.toy_particles().astype(np.float32).astype(np.float64)
    root = GENERATOR.build_tree(points)[0]
    for axis in (0, 1):
        counts = np.bincount(((points[:, axis] - root.low[axis]) / ((root.high[axis] - root.low[axis]) / 44)).astype(int), minlength=44)
        fractions = counts[counts > 0] / 44.0
        assert -np.sum(fractions * np.log10(fractions)) == pytest.approx(root.entropies[axis], rel=1e-5)


# -- the figure ---------------------------------------------------------------------------------------------------------------------------

def test_the_figure_of_the_repository_is_what_the_script_draws():
    again = f"{NAME} has to be drawn again: python docs/make_tree_figures.py"
    assert re.sub(NUMBER, "#", committed()) == re.sub(NUMBER, "#", FIGURE), again
    differences = [abs(float(a) - float(b)) for a, b in zip(re.findall(NUMBER, committed()), re.findall(NUMBER, FIGURE))]
    assert max(differences) < 0.11, again


def test_the_figure_is_well_formed_680_wide_and_not_too_tall_and_has_its_dark_mode():
    root = xml.etree.ElementTree.fromstring(committed())
    assert root.tag.endswith("svg") and root.get("role") == "img" and root.get("aria-labelledby") == "title desc"
    assert root.get("width") is None and root.get("height") is None
    ids = {element.get("id"): "".join(element.itertext()) for element in root.iter() if element.get("id")}
    assert len(ids["title"]) > 20 and len(ids["desc"]) > 100 and "$" not in committed()
    _, _, width, height = (float(value) for value in root.get("viewBox").split())
    assert width == 680 and 0.7 * HEIGHT < height <= HEIGHT
    assert "prefers-color-scheme:dark" in committed()


def test_the_figure_draws_the_particles_and_the_cuts_of_each_panel():
    svg = committed()
    assert svg.count('<circle class="pt"') == 3 * 44 + 1                  # (the particles of the three panels, and the legend)
    assert len(re.findall(r'<circle class="r\d" ', svg)) == 44            # (and those of the map of the first estimate, in shades)
    assert svg.count('class="cutline') == 1 + 43 + 43 + 2                 # (the first cut, the cuts of the two trees, and the legend)
    assert svg.count('stroke-dasharray="4 3"') == 1                         # (the first cut is dashed)
    assert svg.count('class="grp"') == 1                                    # (the frame of the two ways that go on from the first cut)
    texts = sentences(svg)
    assert {"the first cut", "entropy cuts", "alternating cuts", GENERATOR.GROUP_LABEL, "or", "x", "y"} <= set(texts)
    assert texts.index("the first cut") < texts.index(GENERATOR.GROUP_LABEL) < texts.index("entropy cuts") < texts.index("alternating cuts")


def test_the_first_cut_is_the_same_for_both_ways_to_cut_which_is_why_the_figure_shows_it_once_before_the_two():
    points = GENERATOR.toy_particles()
    entropy_root, alternating_root = GENERATOR.build_tree(points, entropy=True)[0], GENERATOR.build_tree(points, entropy=False)[0]
    assert entropy_root.axis == alternating_root.axis == 1 and entropy_root.cut == alternating_root.cut
    assert GENERATOR.GROUP_LABEL in sentences(committed())


def test_the_label_of_the_frame_is_a_title_like_the_first_cut_and_the_two_ways_have_a_subtitle_halfway_below_it_over_their_panel():
    svg = committed()
    found = {content: (cls, float(x), float(y), anchor) for cls, x, y, anchor, content in re.findall(
        r'<text class="([^"]+)" x="(%s)" y="(%s)" text-anchor="(\w+)">([^<]+)</text>' % (NUMBER, NUMBER), svg)}
    assert GENERATOR.GROUP_LABEL == "the rest of the cuts as"
    first, group = found["the first cut"], found[GENERATOR.GROUP_LABEL]
    frame_x = float(re.search(r'<rect class="grp" x="(%s)"' % NUMBER, svg).group(1))
    assert first[0] == group[0] == "th" and first[2] == group[2] and first[3] == group[3] == "start"     # (the same style and the same baseline)
    assert group[1] > frame_x and group[1] - frame_x < 20                                                 # (left aligned in the frame)
    frames = [tuple(float(v) for v in match) for match in re.findall(r'<rect class="axis frame" x="(%s)" y="(%s)" width="(%s)" height="(%s)"/>' % ((NUMBER,) * 4), svg)]
    for name, (x0, y0, width, _) in zip(("entropy cuts", "alternating cuts"), frames[1:3]):
        cls, x, y, anchor = found[name]
        assert cls == "ts" and anchor == "middle" and x == pytest.approx(x0 + width / 2, abs=0.06)          # (a subtitle, centered on its panel)
        assert y - 4 == pytest.approx((group[2] + y0) / 2, abs=0.06)                                          # (halfway between the label and the panel)


def test_the_figure_says_the_entropies_of_the_first_cut_and_the_counts_of_its_bars_are_those_of_the_particles():
    root = GENERATOR.build_tree(GENERATOR.toy_particles())[0]
    texts = sentences(committed())
    assert f"entropy along x: {root.entropies[0]:.2f}" in texts and f"along y: {root.entropies[1]:.2f}, the lowest" in texts
    for axis, key in ((0, "height"), (1, "width")):
        bars = re.findall(rf'class="s{axis} hist" [^>]*{key}="({NUMBER})"', committed())
        assert sum(float(size) for size in bars) / 2 == 44                  # (the bars are 2 pixels for each particle: all of them are counted)


def test_the_legend_names_the_two_kinds_of_cuts_and_the_particles():
    assert sentences(committed())[-3:] == ["particle", "cut at a value of x", "cut at a value of y"]            # (the particles come first: all panels have them)


def test_the_figure_is_in_the_readme_in_the_subsection_of_the_tree_after_its_four_points_with_a_caption():
    link = f"](docs/source/_static/{NAME})"          # (a relative path: GitHub shows the figure of the branch that is read, and setup.py and the documentation make the raw address)
    assert README.count(link) == 1
    start, end = README.index("### The tree"), README.index("### The smoothing")
    assert README.index("**The faces of a box**") < README.index(link) < README.index("Each particle then has a box") < end and start < README.index(link)
    caption = re.search(r"^\*(The tree of EnBiD on a toy set of 44 particles in two dimensions: .*)\*$", README, flags=re.MULTILINE)
    assert caption and README.index(link) < caption.start() < README.index("Each particle then has a box")
    root = GENERATOR.build_tree(GENERATOR.toy_particles())[0]
    said = caption.group(1)
    assert f"an entropy of {root.entropies[0]:.2f} along x and {root.entropies[1]:.2f} along y" in said
    assert "44 equal bins" in said and "the 44 boxes, one for each particle" in said and "starting with y, which is also where the first cut is here" in said
    assert "Right, the first estimate of the density of each particle" in said and "in the shades of the scale" in said
    assert "which both ways of going on start with" in said and "In the dotted frame, the rest of the cuts as the cuts of the lowest entropy (middle)" in said
    assert "or as the cuts that alternate between the axes (`node_splitting_criterion` 0, right)" in said and "each ends with the 44 boxes, one for each particle" in said
    assert math.isclose(root.entropies[1], min(root.entropies))


def test_the_lines_and_the_dots_of_the_figure_are_the_cuts_and_the_particles_of_the_tree_in_the_box_of_each_panel():
    svg = committed()
    frames = [tuple(float(v) for v in match) for match in re.findall(r'<rect class="axis frame" x="(%s)" y="(%s)" width="(%s)" height="(%s)"/>' % ((NUMBER,) * 4), svg)]
    lines = [tuple(float(v) for v in match) for match in re.findall(r'<line class="cutline b\d" x1="(%s)" y1="(%s)" x2="(%s)" y2="(%s)" stroke-width' % ((NUMBER,) * 4), svg)]
    dots = [tuple(float(v) for v in match) for match in re.findall(r'<circle class="pt" cx="(%s)" cy="(%s)" r="1.7"/>' % ((NUMBER,) * 2), svg)]
    points = GENERATOR.toy_particles().astype(np.float32).astype(np.float64)
    entropy_root, alternating_root = GENERATOR.build_tree(points)[0], GENERATOR.build_tree(points, entropy=False)[0]
    assert len(frames) == 4 and len(lines) == 1 + 43 + 43 + 2 and len(dots) == 3 * 44                  # (the map of the first estimate is the fourth)
    assert len({frame[2:] for frame in frames}) == 1                                                    # (the four panels have the same size)
    for k, (x0, y0, width, height) in enumerate(frames[:3]):
        scale = width / (entropy_root.high[0] - entropy_root.low[0])
        assert height == pytest.approx(1.2 * scale * (entropy_root.high[1] - entropy_root.low[1]), abs=0.06)          # (the panels are 20% taller than the toy: y is stretched)
        px = lambda x: x0 + scale * (x - entropy_root.low[0])           # noqa: E731
        py = lambda y: y0 + 1.2 * scale * (entropy_root.high[1] - y)          # noqa: E731
        np.testing.assert_allclose(np.array(dots[44 * k:44 * (k + 1)]), np.array([(px(x), py(y)) for x, y in points]), atol=0.06)   # (in the order of the particles)
        root = (entropy_root, entropy_root, alternating_root)[k]
        nodes = GENERATOR.internal_nodes(root)
        shown = lines[0:1] if k == 0 else lines[1:44] if k == 1 else lines[44:87]
        expected = []
        for node in (nodes[:1] if k == 0 else nodes):
            if node.axis == 0:
                expected.append((px(node.cut), py(node.low[1]), px(node.cut), py(node.high[1])))
            else:
                expected.append((px(node.low[0]), py(node.cut), px(node.high[0]), py(node.cut)))
        assert len(shown) == len(expected)
        np.testing.assert_allclose(np.array(shown), np.array(expected), atol=0.06)


def test_the_fourth_panel_draws_the_first_estimate_of_each_particle_in_shades_from_the_entropy_tree_and_an_arrow_comes_from_its_boxes():
    svg = committed()
    points = GENERATOR.toy_particles()
    _, leaves, first = GENERATOR.build_tree(points, entropy=True)
    assert first == pytest.approx(np.array([1 / np.prod(next(leaf for leaf in leaves if leaf.indices[0] == i).high - next(leaf for leaf in leaves if leaf.indices[0] == i).low)
                                            for i in range(44)]))                                 # (the mass of a particle over the volume of its box)
    drawn = [int(shade) for shade in re.findall(r'<circle class="r(\d)" cx="%s" cy="%s" r="2.4"/>' % ((NUMBER,) * 2), svg)]
    logs = np.log10(first)
    edges = np.linspace(*np.percentile(logs, [5, 95]), 7)[1:-1]
    assert drawn == [int(np.sum(np.log10(value) >= edges)) for value in first] and len(set(drawn)) >= 4
    assert GENERATOR.RESULT == "the first estimate" and "the first estimate" in sentences(svg)
    frames = [tuple(float(v) for v in match) for match in re.findall(r'<rect class="axis frame" x="(%s)" y="(%s)" width="(%s)" height="(%s)"/>' % ((NUMBER,) * 4), svg)]
    path = re.search(r'<path class="arr" d="M(%s) (%s)V(%s)H(%s)V(%s)"/>' % ((NUMBER,) * 5), svg)
    start, _, down, end, up = (float(v) for v in path.groups())
    assert start == pytest.approx(frames[1][0] + frames[1][2] / 2, abs=0.06)                       # (from the middle of the boxes of the entropy cuts)
    assert end == pytest.approx(frames[3][0] + frames[3][2] / 2, abs=0.06) and down > up            # (to the middle of the map, from under the other panel)
    assert up == pytest.approx(frames[3][1] + frames[3][3] + 6, abs=0.06)
    swatches = re.findall(r'<rect class="r(\d)" x="(%s)" y="(%s)" width="10" height="10"/>' % ((NUMBER,) * 2), svg)
    assert [int(shade) for shade, _, _ in swatches] == [0, 1, 2, 3, 4, 5] and "sparser" in sentences(svg) and "denser" in sentences(svg)
    xs, ys = [float(x) for _, x, _ in swatches], {float(y) for _, _, y in swatches}
    assert len(ys) == 1 and xs == pytest.approx([xs[0] + 10 * k for k in range(6)], abs=0.06)
    assert xs[0] + 30 == pytest.approx(frames[3][0] + frames[3][2] / 2, abs=0.06)                  # (centered above the map)
    assert min(ys) + 10 < frames[3][1] and min(ys) > 0                                           # (in the space between its title and the map, not under it)
    subtitles = re.findall(r'<text class="ts" x="%s" y="(%s)" text-anchor="middle">(?:entropy|alternating) cuts</text>' % ((NUMBER,) * 2), svg)
    assert len(subtitles) == 2 and float(subtitles[0]) == pytest.approx(min(ys) + 9, abs=0.06)    # (on the line of the subtitles of the other panels)
