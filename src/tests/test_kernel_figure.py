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
Tests of the figure of the smoothing of EnBiD of the README (docs/source/_static/kernel.svg). The script docs/make_kernel_figures.py draws it
from a port of the adaptive-metric spherical kernel of EnBiD, which these tests compare with the real EnBiD (run when the executables are
built, and skipped otherwise): the density of each particle has to be the one that EnBiD gives, in 3 and in 6 dimensions, with and without the
bias correction and the volume correction. They also check that the figure is what the script draws, and that what it shows of the particle
that it follows is what the smoothing makes of it.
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
NAME = "kernel.svg"
NUMBER = r"-?\d+(?:\.\d+)?"
HEIGHT = 310          # the height that the figure is not to go over: the figures are 680 wide, and not so tall that one takes the screen
built = CONSTANTS.enbid3d.is_file() and CONSTANTS.enbid6d.is_file()
needs_enbid = pytest.mark.skipif(not built, reason="EnBiD is not built (installing the package builds it)")


def load_generator():
    spec = importlib.util.spec_from_file_location("make_kernel_figures_of_the_tests", ROOT / "docs" / "make_kernel_figures.py")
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
    """A clump that is thin along some axes, a compact one and a background, with gaps wide enough for the volume correction to act."""
    g = np.random.default_rng(seed)
    scales = np.array([0.3, 1.0, 2.0, 0.5, 1.5, 1.0][:dimensions])
    return np.vstack([g.normal(size=(400, dimensions)) * scales, g.normal(5, 0.4, size=(80, dimensions)),
                      g.uniform(-30, 30, size=(50, dimensions))])


def read_gadget_positions(folder, dimensions):
    """The coordinates in the GADGET file that the package writes when there are masses: the positions, and the velocities as the other three
    coordinates, in single precision after a header of 256 bytes."""
    data = (folder / DEFAULT_FOR_PARAMFILE[TTAGS.fname]).read_bytes()
    count = int(np.frombuffer(data, dtype="<i4", count=6, offset=4).sum())          # (the numbers of particles of each type, in the header)
    offset = 4 + 256 + 4 + 4
    positions = np.frombuffer(data, dtype="<f4", count=3 * count, offset=offset).reshape(count, 3)
    offset += 3 * count * 4 + 4 + 4
    velocities = np.frombuffer(data, dtype="<f4", count=3 * count, offset=offset).reshape(count, 3)
    return np.hstack([positions, velocities]) if dimensions == 6 else positions


def followed():
    """What the figure follows: the positions as the code has them, the first box of the tree and its boxes, and the estimates of the particles."""
    positions, root, low, high, estimates, _, _, _ = GENERATOR.figure_data()
    return positions, root, low, high, estimates


# -- the port against the real EnBiD ---------------------------------------------------------------------------------------------------

@needs_enbid
@in_tmp_wd
@pytest.mark.parametrize("dimensions, neighbours", [(3, 16), (6, 32)])
@pytest.mark.parametrize("bias, volume", [(True, True), (False, True), (True, False), (False, False)])
@pytest.mark.parametrize("weighted", [False, True])
def test_the_port_gives_the_density_that_enbid_gives_with_its_default_smoothing(dimensions, neighbours, bias, volume, weighted):
    points = particles_for_tests(dimensions)
    velocities = points[:, 3:] if dimensions == 6 else None
    masses = np.random.default_rng(5).uniform(0.5, 2.0, size=len(points)).astype(np.float32) if weighted else None
    folder = run_enbid(points[:, :3], velocities=velocities, mass=masses, name="run", verbose=False, ngb=neighbours,
                       kernel_bias_correction=int(bias), vol_corr=int(volume))
    seen = np.loadtxt(folder / DEFAULT_FOR_PARAMFILE[TTAGS.fname]) if masses is None else read_gadget_positions(folder, dimensions)
    made = GENERATOR.densities(seen, masses=masses, neighbours=neighbours, bias=bias, volume=volume)
    np.testing.assert_allclose(made, return_enbid(folder), rtol=2e-5)


@needs_enbid
@in_tmp_wd
@pytest.mark.parametrize("dimensions, neighbours", [(3, 16), (6, 32)])
def test_the_corrections_change_the_densities_of_enbid_and_the_port_changes_them_the_same_way(dimensions, neighbours):
    points = particles_for_tests(dimensions)
    velocities = points[:, 3:] if dimensions == 6 else None
    results = {}
    for bias, volume in ((True, True), (False, True), (True, False)):
        folder = run_enbid(points[:, :3], velocities=velocities, name=f"run{int(bias)}{int(volume)}", verbose=False, ngb=neighbours,
                           kernel_bias_correction=int(bias), vol_corr=int(volume))
        results[bias, volume] = return_enbid(folder)
    assert np.abs(results[True, True] / results[False, True] - 1).max() > 0.01              # (the bias correction acts)
    assert (np.abs(results[True, True] / results[True, False] - 1) > 1e-3).sum() > 5          # (and the volume one, on some particles)


# -- what the figure follows ---------------------------------------------------------------------------------------------------------------

def test_the_toy_has_a_hundred_particles_and_the_smoothing_of_the_figure_has_ten_neighbours():
    assert len(GENERATOR.toy_particles()) == GENERATOR.PARTICLES == 100
    assert GENERATOR.NEIGHBOURS == 10 and len(followed()[4][GENERATOR.FOLLOWED].neighbours) == 10


def test_the_density_that_the_figure_follows_is_the_one_of_the_port_for_that_particle():
    positions, _, _, _, estimates = followed()
    assert estimates[GENERATOR.FOLLOWED].density == pytest.approx(GENERATOR.densities(positions)[GENERATOR.FOLLOWED], rel=1e-12)


def test_the_metric_is_the_mean_side_of_the_boxes_that_overlap_the_box_that_was_grown_until_it_holds_one_box():
    positions, _, low, high, estimates = followed()
    estimate = estimates[GENERATOR.FOLLOWED]
    point = positions[GENERATOR.FOLLOWED]
    sides = high - low
    assert np.allclose(estimate.scales, sides[estimate.overlap].mean(axis=0))

    def held(half):
        lowest, highest = np.maximum(point - half, low), np.minimum(point + half, high)
        overlap = np.all(highest > lowest, axis=1)
        return np.prod((highest - lowest)[overlap] / sides[overlap], axis=1).sum()

    assert held(estimate.half) >= 1 and all(held(half) < 1 for half in estimate.tried)          # (the first of the sizes that holds one box)
    assert all(np.allclose(2 * before, after) for before, after in zip(estimate.tried, estimate.tried[1:] + [estimate.half]))       # (each one doubles)
    assert estimate.overlap.sum() > 1
    assert 1.5 < estimate.scales[0] / estimate.scales[1] < 3          # (a kernel that is not round, and not so thin that the figure is hard to read)


def test_the_neighbours_are_the_nearest_in_the_metric_and_fill_an_ellipse_that_is_round_in_it_with_the_farthest_on_its_edge():
    positions, _, _, _, estimates = followed()
    estimate = estimates[GENERATOR.FOLLOWED]
    point = positions[GENERATOR.FOLLOWED]
    distance = np.sqrt((((positions - point) / estimate.scales) ** 2).sum(axis=1))
    inside = np.sort(distance)[:GENERATOR.NEIGHBOURS]
    assert sorted(int(i) for i in estimate.neighbours) == sorted(int(i) for i in np.argsort(distance)[:GENERATOR.NEIGHBOURS])
    assert estimate.radius == pytest.approx(inside[-1]) and (distance < estimate.radius * (1 - 1e-9)).sum() == GENERATOR.NEIGHBOURS - 1
    assert not estimate.corrected                                           # (the toy is not one where the volume correction acts)


def test_the_weights_are_the_profile_at_the_distance_in_radii_the_farthest_has_none_and_the_particle_is_counted_at_two_thirds():
    _, _, _, _, estimates = followed()
    estimate = estimates[GENERATOR.FOLLOWED]
    ratios = np.sqrt(estimate.distances / estimate.distances.max())
    for index, ratio, weight in zip(estimate.neighbours, ratios, estimate.weights):
        if ratio == 1:
            assert weight == 0
        elif int(index) == GENERATOR.FOLLOWED:
            assert ratio == 0 and weight == pytest.approx(GENERATOR.profile(2 / 3, 2), rel=1e-3)           # (d / (d + 1), with d = 2)
        else:
            assert weight == pytest.approx(GENERATOR.profile(ratio, 2), rel=1e-3)
    assert GENERATOR.normalization(2) == pytest.approx(2 / math.pi, rel=1e-6)                           # (the profile integrates to 1 over the unit disk)
    assert GENERATOR.normalization(3) == pytest.approx(15 / (8 * math.pi), rel=1e-6) and GENERATOR.normalization(6) == pytest.approx(24 / math.pi ** 3, rel=1e-6)


def test_the_other_kernels_of_the_second_panel_are_those_of_five_other_particles_of_the_toy_with_other_shapes():
    _, _, _, _, estimates = followed()
    shapes = {i: estimate.radius * estimate.scales for i, estimate in estimates.items()}
    assert GENERATOR.FOLLOWED not in GENERATOR.OTHERS and len(set(GENERATOR.OTHERS)) == len(GENERATOR.OTHERS) == 5
    assert sum(not np.allclose(shapes[other], shapes[GENERATOR.FOLLOWED], rtol=0.2) for other in GENERATOR.OTHERS) >= 4


# -- what the smoothing does to the density of every particle ---------------------------------------------------------------------

def test_the_first_estimate_is_the_mass_over_the_volume_of_the_box_and_the_smoothed_one_is_that_of_the_port():
    positions, _, low, high, _, first, smoothed, _ = GENERATOR.figure_data()
    root, leaves, _ = GENERATOR.TREE.build_tree(positions)
    for leaf in leaves:
        assert first[leaf.indices[0]] == pytest.approx(1 / np.prod(leaf.high - leaf.low))
    assert smoothed == pytest.approx(GENERATOR.densities(positions))


def test_the_smoothing_makes_the_densities_of_close_particles_closer_than_the_first_estimate_does():
    positions, _, _, _, _, first, smoothed, _ = GENERATOR.figure_data()
    nearest = np.array([np.argsort(((positions - point) ** 2).sum(axis=1))[1] for point in positions])
    jumps = [np.abs(np.log10(values) - np.log10(values[nearest])).mean() for values in (first, smoothed)]
    assert jumps[1] < 0.5 * jumps[0]


def test_the_shades_are_one_scale_of_the_logarithm_of_both_densities_from_the_fifth_to_the_ninety_fifth_percentile():
    _, _, _, _, _, first, smoothed, shades = GENERATOR.figure_data()
    logs = np.log10(np.concatenate([first, smoothed]))
    edges = np.linspace(*np.percentile(logs, [5, 95]), 7)[1:-1]
    assert len(edges) == len(GENERATOR.RAMP) - 1 == 5
    for values, found in zip((first, smoothed), shades):
        assert list(found) == [int(np.sum(np.log10(v) >= edges)) for v in values]
    assert len({int(shade) for shade in shades[1]}) >= 4                    # (the smoothed densities use most of the shades)
    assert shades[0][GENERATOR.FOLLOWED] != shades[1][GENERATOR.FOLLOWED]    # (the particle that is followed changes shade)


# -- the figure -------------------------------------------------------------------------------------------------------------------------------

def test_the_figure_of_the_repository_is_what_the_script_draws():
    again = f"{NAME} has to be drawn again: python docs/make_kernel_figures.py"
    assert re.sub(NUMBER, "#", committed()) == re.sub(NUMBER, "#", FIGURE), again
    differences = [abs(float(a) - float(b)) for a, b in zip(re.findall(NUMBER, committed()), re.findall(NUMBER, FIGURE))]
    assert max(differences) < 0.11, again


def test_the_figure_does_not_depend_on_the_order_in_which_numpy_partitions_which_depends_on_its_version_and_on_the_processor(monkeypatch):
    real = np.argpartition

    def shuffled(a, kth, *args, **kwargs):
        """Another valid partition: the same two sets, each in another order."""
        out = real(a, kth, *args, **kwargs).copy()
        rng = np.random.default_rng(5)
        rng.shuffle(out[:kth + 1])
        rng.shuffle(out[kth + 1:])
        return out

    monkeypatch.setattr(np, "argpartition", shuffled)
    assert GENERATOR.figures()[NAME] == FIGURE
    positions, _, low, high, estimates = followed()
    assert all(np.all(np.diff(estimate.distances) >= 0) for estimate in estimates.values())          # (the neighbours are from the nearest to the farthest)


def test_the_figure_is_well_formed_680_wide_and_not_too_tall_and_has_its_dark_mode():
    root = xml.etree.ElementTree.fromstring(committed())
    assert root.tag.endswith("svg") and root.get("role") == "img" and root.get("aria-labelledby") == "title desc"
    assert root.get("width") is None and root.get("height") is None
    ids = {element.get("id"): "".join(element.itertext()) for element in root.iter() if element.get("id")}
    assert len(ids["title"]) > 20 and len(ids["desc"]) > 100 and "$" not in committed()
    _, _, width, height = (float(value) for value in root.get("viewBox").split())
    assert width == 680 and 0.7 * HEIGHT < height <= HEIGHT
    assert "prefers-color-scheme:dark" in committed()


def test_the_figure_has_its_three_panels_titled_a_legend_under_each_and_the_axes_of_the_first_named():
    texts = sentences(committed())
    assert texts[:3] == ["the metric", "the kernel", "the smoothed density"] == GENERATOR.PANELS
    assert {"x", "y", "sparser", "denser"} <= set(texts)
    _, _, low, high, estimates = followed()
    point = followed()[0][GENERATOR.FOLLOWED]
    estimate = estimates[GENERATOR.FOLLOWED]
    first, second = (GENERATOR.held(low, high, point, size)[3] for size in (estimate.tried[0], estimate.half))
    labels = [label.format(first=f"{first:.1f}", second=f"{second:.1f}") for entries in GENERATOR.LEGENDS for _, label in entries]
    assert [text for text in texts if text in labels] == labels
    assert labels == ["box of the particle in the tree", "1.2 times it: 0.6 of a box held", "doubled: 2.5 boxes held", "parts of the boxes that it holds",
                      "boxes of the tree that it overlaps", "box of their mean sides", "kernel of the particle", "kernels of other particles",
                      "neighbour, larger if heavier", "weight applied, thicker if larger", "bias correction on the particle"]
    assert "weight" in texts and "distance, in radii" in texts                 # (the labels of the inset)
    assert committed().count('class="arr"') == 2                              # (the two axes)


def frames_of(svg):
    return [tuple(float(v) for v in match) for match in re.findall(r'<rect class="axis frame" x="(%s)" y="(%s)" width="(%s)" height="(%s)"/>' % ((NUMBER,) * 4), svg)]


def geometry(svg):
    """What the drawing is made of, read from the figure: the pixels per unit of the toy in the two last panels along x and along y, the region
    of the second panel that the first shows (left, top, width, height), and the pixels per unit of the toy in the first, along x and along y."""
    _, root, *_ = followed()
    frames = frames_of(svg)
    region = re.search(r'<rect class="region" x="(%s)" y="(%s)" width="(%s)" height="(%s)"/>' % ((NUMBER,) * 4), svg)
    rx, ry, rw, rh = (float(v) for v in region.groups())
    sx, sy = frames[1][2] / (root.high[0] - root.low[0]), frames[1][3] / (root.high[1] - root.low[1])
    return sx, sy, (rx, ry, rw, rh), sx * frames[0][2] / rw, sy * frames[0][2] / rw


def test_the_first_panel_is_one_frame_with_the_box_of_the_particle_the_box_that_grows_in_its_shape_and_the_mean_sides_of_what_it_overlaps():
    svg = committed()
    positions, _, low, high, estimates = followed()
    estimate = estimates[GENERATOR.FOLLOWED]
    point = positions[GENERATOR.FOLLOWED]
    own = int(np.flatnonzero(np.all((low <= point) & (point <= high), axis=1))[0])
    sizes = list(estimate.tried) + [estimate.half]
    fractions = [GENERATOR.held(low, high, point, size)[3] for size in sizes]
    assert len(estimate.tried) == 1 and fractions[0] < 1 <= fractions[1]       # (too small once, then enough)
    assert np.allclose(estimate.tried[0], 0.6 * (high[own] - low[own])) and np.allclose(estimate.half, 2 * estimate.tried[0])          # (1.2 times its box, in its shape, then doubled)
    assert len(frames_of(svg)) == 3                                           # (one frame for the first panel, as the others)
    _, _, _, zoom_x, zoom_y = geometry(svg)
    boxes = [(float(w), float(h)) for w, h in re.findall(r'<rect class="search(?: tried)?" x="%s" y="%s" width="(%s)" height="(%s)"/>' % ((NUMBER,) * 4), svg)]
    assert len(boxes) == 2 + 2                                                # (the box that was tried and the last, and the two swatches of the legend)
    for (width, height), size in zip(boxes[:2], sizes):
        assert width == pytest.approx(zoom_x * 2 * size[0], abs=0.1) and height == pytest.approx(zoom_y * 2 * size[1], abs=0.1)
    assert svg.count('class="search tried"') == 1 + 1 and svg.count('class="search"') == 1 + 1
    own_box = re.search(r'<rect class="ownbox" x="%s" y="%s" width="(%s)" height="(%s)"/>' % ((NUMBER,) * 4), svg)
    assert float(own_box.group(1)) == pytest.approx(zoom_x * (high[own] - low[own])[0], abs=0.1) and float(own_box.group(2)) == pytest.approx(zoom_y * (high[own] - low[own])[1], abs=0.1)
    assert svg.count('class="ownbox"') == 1 + 1
    overlap, lowest, highest, _ = GENERATOR.held(low, high, point, estimate.half)
    assert (overlap == estimate.overlap).all() and estimate.overlap.sum() == 8 and own in np.flatnonzero(estimate.overlap)
    assert svg.count('class="tint s2"') == int(estimate.overlap.sum()) + 1     # (the boxes of the tree that the last box overlaps, and the legend)
    assert svg.count('class="held s2"') == int(estimate.overlap.sum()) + 1     # (the part of each that it holds, and the legend)
    parts = [(float(w), float(h)) for w, h in re.findall(r'<rect class="held s2" x="%s" y="%s" width="(%s)" height="(%s)"/>' % ((NUMBER,) * 4), svg)][:-1]
    wanted = sorted((zoom_x * (highest[k] - lowest[k])[0], zoom_y * (highest[k] - lowest[k])[1]) for k in np.flatnonzero(overlap))
    np.testing.assert_allclose(sorted(parts), wanted, atol=0.1)                # (what the last box holds of each, not what the first one does)
    assert all(0 < width <= zoom_x * (high - low)[k][0] + 0.1 for (width, _), k in zip(parts, np.flatnonzero(overlap)))
    assert svg.count('class="leafbox axis"') == len(low) - int(estimate.overlap.sum())          # (the others, as outlines)
    mean = re.search(r'<rect class="meanbox b1" x="(%s)" y="(%s)" width="(%s)" height="(%s)"/>' % ((NUMBER,) * 4), svg)
    assert float(mean.group(3)) == pytest.approx(zoom_x * estimate.scales[0], abs=0.06) and float(mean.group(4)) == pytest.approx(zoom_y * estimate.scales[1], abs=0.06)
    assert svg.count('class="meanbox b1"') == 1 + 1
    final = boxes[1]
    frame = frames_of(svg)[0]
    assert final[0] < frame[2] and final[1] < frame[3]                              # (the frame shows the last box, and more of the toy around it)


def test_the_ellipse_of_the_figure_is_the_kernel_of_the_particle_in_the_second_panel_and_its_neighbours_are_sized_by_their_weights():
    svg = committed()
    _, root, _, _, estimates = followed()
    estimate = estimates[GENERATOR.FOLLOWED]
    scale = 190.0 / (root.high[0] - root.low[0])
    y_scale = 1.2 * scale
    ellipses = re.findall(r'<ellipse class="(ellipse b0|other)" cx="(%s)" cy="(%s)" rx="(%s)" ry="(%s)"/>' % ((NUMBER,) * 4), svg)
    main = [e for e in ellipses if e[0] == "ellipse b0"][0]
    assert float(main[3]) == pytest.approx(scale * estimate.radius * estimate.scales[0], abs=0.06)
    assert float(main[4]) == pytest.approx(y_scale * estimate.radius * estimate.scales[1], abs=0.06)
    assert len([e for e in ellipses if e[0] == "other"]) == 5 + 1             # (five others in the panel, and the one of the legend)
    sizes = [float(r) for r in re.findall(r'<circle class="s0" cx="%s" cy="%s" r="(%s)" fill-opacity="0.75"' % ((NUMBER,) * 3), svg)]
    weights = [weight for weight in estimate.weights if weight > 0]
    count = len(weights)
    assert count == 9 and len(sizes) == count + count + 1                      # (the neighbours of the panel, those of the inset, and the legend)
    assert np.allclose(sorted(sizes[:count]), sorted(1.5 + 6 * weight for weight in weights), atol=0.06) and sizes[-1] == 4.0


def test_the_inset_of_the_third_panel_is_the_profile_of_the_kernel_with_the_neighbours_on_it_and_the_particle_at_two_thirds_of_the_radius():
    svg = committed()
    _, _, _, _, estimates = followed()
    estimate = estimates[GENERATOR.FOLLOWED]
    curve = re.search(r'<polyline class="curve" points="([^"]+)"/>', svg).group(1).split()
    assert len(curve) == 101
    xs, ys = (np.array([float(pair.split(",")[i]) for pair in curve]) for i in (0, 1))
    assert (np.diff(xs) > 0).all() and (np.diff(ys) >= 0).all() and ys[-1] > ys[0]          # (in image coordinates: the weight goes down as the distance goes up)
    left, right = xs[0], xs[-1]
    x_of = lambda u: left + (right - left) * u                                  # noqa: E731
    weights = [float(w) for w in estimate.weights if w > 0]
    dots = re.findall(r'<circle class="s0" cx="(%s)" cy="(%s)" r="(%s)" fill-opacity="0.75"' % ((NUMBER,) * 3), svg)
    inset = [tuple(float(v) for v in dot) for dot in dots[len(weights):-1]]
    ratios = np.sqrt(estimate.distances / estimate.distances.max())
    ratios[estimate.neighbours == GENERATOR.FOLLOWED] = 2 / 3                   # (the particle itself, counted at d / (d + 1) of the radius)
    wanted = sorted((x_of(u), 1.2 + 3.5 * w) for u, w in zip(ratios, estimate.weights) if w > 0)
    assert len(inset) == len(weights) == len(wanted)
    np.testing.assert_allclose(sorted((x, r) for x, _, r in inset), wanted, atol=0.15)
    for x, y, _ in inset:                                                       # (each on the curve)
        assert min(abs(xs - x) + abs(ys - y)) < 0.8
    marks = [tuple(float(v) for v in m) for m in re.findall(r'<circle class="mark" cx="(%s)" cy="(%s)" r="3.4"/>' % ((NUMBER,) * 2), svg)]
    assert len(marks) == 1 and marks[0][0] == pytest.approx(x_of(2 / 3), abs=0.06)          # (the particle, circled, at d / (d + 1))
    start = [tuple(float(v) for v in m) for m in re.findall(r'<circle class="mark" cx="(%s)" cy="(%s)" r="3.2"/>' % ((NUMBER,) * 2), svg)]
    assert len(start) == 1 and start[0][0] == pytest.approx(left, abs=0.06) and start[0][1] < marks[0][1]          # (and where it is, at 0, on the top of the curve)
    arrows = [tuple(float(v) for v in m) for m in re.findall(r'<line class="bias" x1="(%s)" y1="(%s)" x2="(%s)" y2="(%s)"/>' % ((NUMBER,) * 4), svg)]
    assert len(arrows) == 1 + 1 and arrows[0][0] > start[0][0] and arrows[0][2] < marks[0][0] and arrows[0][1] > start[0][1] and arrows[0][3] < marks[0][1]          # (from the first to the second, and the legend)
    assert arrows[0][2] - arrows[0][0] > 20 and arrows[1][2] - arrows[1][0] == 16


def test_each_legend_starts_28_under_its_own_panel_and_the_two_last_rows_of_the_left_one_and_of_the_middle_one_are_level():
    svg = committed()
    frames = frames_of(svg)
    own = [float(y) for y in re.findall(r'<rect class="ownbox" x="%s" y="(%s)" width="16" height="8"/>' % ((NUMBER,) * 2), svg)][-1]
    mean = [float(y) for y in re.findall(r'<rect class="meanbox b1" x="%s" y="(%s)" width="16" height="8"/>' % ((NUMBER,) * 2), svg)][-1]
    kernel = float(re.findall(r'<ellipse class="ellipse b0" cx="%s" cy="(%s)" rx="8" ry="3.5"/>' % ((NUMBER,) * 2), svg)[-1])
    neighbour = float(re.findall(r'<circle class="s0" cx="%s" cy="(%s)" r="4" fill-opacity="0.75" stroke-width="0"/>' % ((NUMBER,) * 2), svg)[-1])
    assert own == pytest.approx(frames[0][1] + frames[0][3] + 28 - 9, abs=0.06) and kernel == pytest.approx(frames[1][1] + frames[1][3] + 28 - 5, abs=0.06)
    assert mean + 9 - 15 * 5 == pytest.approx(own + 9, abs=0.06) and mean + 9 == pytest.approx(neighbour + 5, abs=0.06)          # (the left legend has 6 rows, the middle one 3 from 3 rows lower: they end level)


def test_the_first_panel_is_the_part_of_the_second_that_a_dotted_box_marks_and_the_particle_is_at_the_same_height_in_the_three_panels():
    svg = committed()
    positions, root, low, high, estimates = followed()
    estimate = estimates[GENERATOR.FOLLOWED]
    frames = frames_of(svg)
    (x1, y1, w1, h1), (x2, y2, w2, h2) = frames[0], frames[1]
    sx, sy, (rx, ry, rw, rh), zoom_x, zoom_y = geometry(svg)
    point = positions[GENERATOR.FOLLOWED]
    assert sy == pytest.approx(1.2 * sx, rel=1e-3) and zoom_y / zoom_x == pytest.approx(1.2, rel=1e-3)          # (y is stretched by the same factor in the three panels)
    assert zoom_x / sx == pytest.approx(1.2, abs=2e-3) and rw == pytest.approx(w1 / 1.2, abs=0.06)           # (the first panel is a zoom of the dotted box, a little)
    assert rh == pytest.approx(rw * h1 / w1, abs=0.1)                                                        # (which has the shape of its frame)
    assert x2 - 0.06 <= rx and rx + rw <= x2 + w2 + 0.06 and y2 - 0.06 <= ry and ry + rh <= y2 + h2 + 0.06   # (inside the kernel)
    centered = x2 + sx * (point[0] - root.low[0])
    assert rx + rw / 2 == pytest.approx(centered, abs=0.06) or rx == pytest.approx(x2, abs=0.06) or rx + rw == pytest.approx(x2 + w2, abs=0.06)
    circles = [(float(x), float(y)) for x, y in re.findall(r'<circle class="mark" cx="(%s)" cy="(%s)" r="4.5"/>' % ((NUMBER,) * 2), svg)]
    assert len(circles) == 3 and max(y for _, y in circles) - min(y for _, y in circles) < 0.06                 # (the particle circled, at the same height in the three panels)
    assert circles[1][1] == pytest.approx(y2 + sy * (root.high[1] - point[1]), abs=0.06)
    assert (circles[1][1] - ry) * 1.2 == pytest.approx(circles[0][1] - y1, abs=0.15)                         # (the particle is where the dotted box puts it, zoomed: the box is moved along y for that)
    particle_x = x1 + w1 / 2 + zoom_x * (point[0] - (root.low[0] + (rx + rw / 2 - x2) / sx))
    assert circles[0][0] == pytest.approx(particle_x, abs=0.1) and x1 < particle_x < x1 + w1                  # (at its place in the region)
    boxes = [tuple(float(v) for v in m) for m in re.findall(r'<rect class="tint s2" x="(%s)" y="(%s)" width="(%s)" height="(%s)"/>' % ((NUMBER,) * 4), svg)][:-1]
    assert len(boxes) == estimate.overlap.sum() == 8                                                         # (all the boxes of the tree that the last box overlaps)
    for x, y, width, height in boxes:                                                                         # (each whole in the frame)
        assert x1 <= x and x + width <= x1 + w1 and y1 <= y and y + height <= y1 + h1
    links = [tuple(float(v) for v in match) for match in re.findall(r'<line class="link" x1="(%s)" y1="(%s)" x2="(%s)" y2="(%s)"/>' % ((NUMBER,) * 4), svg)]
    assert len(links) == 2
    np.testing.assert_allclose(np.array(links), np.array([(x1 + w1, y1, rx, ry), (x1 + w1, y1 + h1, rx, ry + rh)]), atol=0.1)
    assert (h2 - h1) / 15 == pytest.approx(3, abs=0.01) and len(GENERATOR.LEGENDS[0]) - len(GENERATOR.LEGENDS[1]) == 3                         # (the legends end together: the rows that the left one has more)
    assert h1 + 15 * len(GENERATOR.LEGENDS[0]) == pytest.approx(h2 + 15 * len(GENERATOR.LEGENDS[1]), abs=0.06) and frames[2][3] == h2


def test_the_third_panel_draws_the_smoothed_densities_in_shades_and_the_weights_applied_to_the_neighbours_as_lines_to_the_particle():
    svg = committed()
    positions, root, _, _, estimates, _, _, shades = GENERATOR.figure_data()
    estimate = estimates[GENERATOR.FOLLOWED]
    frames = frames_of(svg)
    drawn = [int(shade) for shade in re.findall(r'<circle class="r(\d)" cx="%s" cy="%s" r="2.6"/>' % ((NUMBER,) * 2), svg)]
    assert drawn == [int(shade) for shade in shades[1]]
    x3, y3, w3, _ = frames[2]
    scale = w3 / (root.high[0] - root.low[0])
    lines = [tuple(float(v) for v in match) for match in re.findall(r'<line class="weight" x1="(%s)" y1="(%s)" x2="(%s)" y2="(%s)" stroke-width="(%s)"/>' % ((NUMBER,) * 5), svg)]
    assert len(lines) == 8 + 1                                                # (the neighbours with a weight, and the legend)
    point = positions[GENERATOR.FOLLOWED]
    wanted = sorted((round(0.6 + 5 * weight, 1), index) for index, weight in zip((int(i) for i in estimate.neighbours), estimate.weights)
                    if weight > 0 and index != GENERATOR.FOLLOWED)
    found = sorted((width, None) for *_, width in lines[:-1])
    assert [width for width, _ in found] == pytest.approx([width for width, _ in wanted], abs=0.06)
    for x_start, y_start, x_end, y_end, _ in lines[:-1]:
        assert x_end == pytest.approx(x3 + scale * (point[0] - root.low[0]), abs=0.06) and y_end == pytest.approx(frames[2][1] + 1.2 * scale * (root.high[1] - point[1]), abs=0.06)
    starts = sorted((round(x, 1), round(y, 1)) for x, y, *_ in lines[:-1])
    expected = sorted((round(x3 + scale * (positions[int(index)][0] - root.low[0]), 1), round(frames[2][1] + 1.2 * scale * (root.high[1] - positions[int(index)][1]), 1))
                      for index, weight in zip(estimate.neighbours, estimate.weights) if weight > 0 and int(index) != GENERATOR.FOLLOWED)
    np.testing.assert_allclose(np.array(starts), np.array(expected), atol=0.15)


def test_the_inset_is_in_the_corner_of_the_third_panel_where_it_hides_no_neighbour_of_the_particle_and_no_weight_line():
    svg = committed()
    positions, root, _, _, estimates, *_ = GENERATOR.figure_data()
    estimate = estimates[GENERATOR.FOLLOWED]
    x3, y3, w3, h3 = frames_of(svg)[2]
    x, y, w, h = (float(v) for v in re.search(r'<rect class="inset axis" x="(%s)" y="(%s)" width="(%s)" height="(%s)" rx="3"/>' % ((NUMBER,) * 4), svg).groups())
    assert x >= x3 and x + w <= x3 + w3 and y >= y3 and y + h <= y3 + h3          # (inside the panel)
    scale = w3 / (root.high[0] - root.low[0])
    for index in estimate.neighbours:
        px, py = x3 + scale * (positions[int(index)][0] - root.low[0]), y3 + 1.2 * scale * (root.high[1] - positions[int(index)][1])
        assert not (x - 3 <= px <= x + w + 3 and y - 3 <= py <= y + h + 3), index


def test_the_legend_of_the_third_panel_is_the_line_of_the_weights_the_arrow_and_the_scale_of_the_shades_and_nothing_else():
    svg = committed()
    scale = [int(shade) for shade in re.findall(r'<rect class="r(\d)" x="%s" y="%s" width="12" height="12"/>' % ((NUMBER,) * 2), svg)]
    assert scale == [0, 1, 2, 3, 4, 5] and len(GENERATOR.LEGENDS[2]) == 2
    line_y = float(re.search(r'<line class="weight" x1="%s" y1="(%s)" x2="%s" y2="%s" stroke-width="3"/>' % ((NUMBER,) * 4), svg).group(1))
    swatch_y = float(re.search(r'<rect class="r0" x="%s" y="(%s)" width="12" height="12"/>' % ((NUMBER,) * 2), svg).group(1))
    assert swatch_y == pytest.approx(line_y + 2 * 15 - 6, abs=0.06)              # (the scale is on the row right under the line of the weights and the arrow, no row is left empty)
    assert 'r="4.5"/><circle class="mark"' not in svg and "first estimate of the particle" not in sentences(svg)


def test_the_arrow_of_the_bias_correction_has_a_color_of_its_own_that_stands_out_with_a_head_of_that_color_in_the_light_and_dark_modes():
    svg = committed()
    css = re.search(r"<style>(.*?)</style>", svg, flags=re.DOTALL).group(1)
    pink = GENERATOR.STYLE.PALETTE[4]
    others = {color for pair in GENERATOR.STYLE.PALETTE[:4] + GENERATOR.STYLE.PALETTE[5:] for color in pair} | set(GENERATOR.STYLE.INK) | set(GENERATOR.STYLE.MUTED)
    assert not {pink[0], pink[1]} & others                                                                    # (a color that no other thing of the figure has)
    assert f".bias{{fill:none;stroke:{pink[0]}" in css and f"#arrow-bias path{{stroke:{pink[0]}}}" in css
    assert f"@media (prefers-color-scheme:dark){{.bias{{stroke:{pink[1]}}}#arrow-bias path{{stroke:{pink[1]}}}}}" in css
    assert svg.count('marker-end:url(#arrow-bias)') == 1 and svg.count('<marker id="arrow-bias"') == 1 and 'class="dash"' not in svg


def test_the_box_that_is_tried_first_has_a_color_of_its_own_in_the_light_and_dark_modes():
    css = re.search(r"<style>(.*?)</style>", committed(), flags=re.DOTALL).group(1)
    violet = GENERATOR.STYLE.PALETTE[5]
    for color in violet:
        assert f".tried{{stroke:{color}" in css or f".tried{{stroke:{color}}}" in css
    assert violet[0] not in (GENERATOR.STYLE.INK[0], GENERATOR.STYLE.MUTED[0]) and "stroke-opacity:0.5" not in css


def test_the_figure_is_in_the_readme_in_the_subsection_of_the_smoothing_after_its_points_with_a_caption():
    link = f"](docs/source/_static/{NAME})"          # (a relative path: GitHub shows the figure of the branch that is read, and setup.py and the documentation make the raw address)
    assert README.count(link) == 1
    smoothing, options = README.index("### The smoothing"), README.index("### The options")
    assert smoothing < README.index("**The volume correction**") < README.index(link) < README.index("How much an estimate scatters") < options
    caption = re.search(r"^\*(The smoothing of EnBiD on one particle \(circled\) of a toy set of 100 particles in two dimensions, .*)\*$", README, flags=re.MULTILINE)
    assert caption and README.index(link) < caption.start() < README.index("How much an estimate scatters")
    said = caption.group(1)
    assert "with 10 neighbours" in said and "(large dots)" in said and "the farthest has no weight" in said
    assert "the ellipses of other particles (gray)" in said and "the part of the toy that the dotted box of the second panel marks" in said
    assert "the smoothed density of every particle" in said and "the first estimates of the first figure" in said
    assert "a box of the same shape that is 1.2 times as large (light dashed)" in said and "(dark dashed)" in said and "the box of these mean sides (orange)" in said
    positions, _, low, high, estimates = followed()
    estimate = estimates[GENERATOR.FOLLOWED]
    fractions = [GENERATOR.held(low, high, positions[GENERATOR.FOLLOWED], size)[3] for size in list(estimate.tried) + [estimate.half]]
    assert f"holds {fractions[0]:.1f} of a box, counting for each box of the tree the fraction of it that falls inside, which is too little, so it is doubled" in said
    assert f"and holds {fractions[1]:.1f} boxes, enough" in said
    assert "The inset is the profile of the kernel" in said and "(circled) is counted at $d / (d + 1) = 2/3$ of a radius instead of 0 (the pink arrow), as the bias correction says" in said
    assert "wider than tall for this particle" in said and estimate.scales[0] > estimate.scales[1] and "long and thin" not in said
    assert f"its {sum(weight > 0 for index, weight in zip(estimate.neighbours, estimate.weights) if index != GENERATOR.FOLLOWED)} neighbours with a weight" in said
