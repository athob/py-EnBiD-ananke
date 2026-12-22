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
Makes the figure of the smoothing of EnBiD of the documentation, docs/source/_static/kernel.svg:

    python docs/make_kernel_figures.py

The figure follows one particle of a toy set of 100 particles in two dimensions through the smoothing of EnBiD: the metric that the boxes of
the tree around it give, the kernel that follows from it, and the weights that the kernel gives to its neighbours. The density is made by a
port of the adaptive-metric spherical kernel of EnBiD (``kernel_density``, with the tree of docs/make_tree_figures.py), whose densities are
those of the real EnBiD in 3 and in 6 dimensions: the tests of the figure (src/tests/test_kernel_figure.py) check that, and that the figure
is what this script draws. The style is the one of the figures of py-ananke (docs/figure_style.py, copied from the other repositories of the
suite).

Needs numpy.
"""
import importlib.util
import math
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
STATIC = ROOT / "docs" / "source" / "_static"


def load_module(name, path):
    """The module of a file, loaded from it."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


TREE = load_module("_tree_figures_of_the_kernel_figures", ROOT / "docs" / "make_tree_figures.py")
STYLE, text, base_head = TREE.STYLE, TREE.text, TREE.base_head

# -- the toy: the band, the clump and the background of the figure of the tree, with more particles -----------------------------------
SEED = 12
BAND, CLUMP, BACKGROUND = 50, 24, 26
PARTICLES = BAND + CLUMP + BACKGROUND
NEIGHBOURS = 10                 # (the neighbours of the smoothing of the toy: a set of 100 particles has not the 64 of the default)
FOLLOWED = 94                    # (the particle that the figure follows: one of the background, whose kernel is wider than tall but not much)


def toy_particles():
    """The particles of the toy: a band that is thin along y, a compact clump and a uniform background."""
    g = TREE.Generator(SEED)
    points = [(g.uniform(-3.0, 3.0), 0.4 * g.gaussian()) for _ in range(BAND)]
    points += [(1.5 + 0.25 * g.gaussian(), 1.2 + 0.25 * g.gaussian()) for _ in range(CLUMP)]
    points += [(g.uniform(-3.2, 3.2), g.uniform(-2.2, 2.2)) for _ in range(BACKGROUND)]
    return np.array(points)


# -- a port of the adaptive-metric spherical kernel of EnBiD -------------------------------------------------------------------------------
EPANECHNIKOV = [0.75000113, 0.63661975, 0.59683102, 0.60792705, 0.66492015, 0.77403670]      # (the normalization of the profile, in 1 to 6 dimensions)
TABLE = 1000                                                                                # (the profile is tabulated, and interpolated between the points)


def normalization(d):
    """The constant of the Epanechnikov profile in ``d`` dimensions, in single precision as EnBiD has it: 1 over the integral of
    1 - u^2 over the ball of radius 1."""
    return float(np.float32(EPANECHNIKOV[d - 1]))


def profile(u, d):
    """The weight of a neighbour at the distance ``u`` (in units of the radius of the kernel): f_d (1 - u^2) below 1, 0 above."""
    return normalization(d) * (1 - u * u) if u < 1 else 0.0


def table_profile(u, d):
    """The same weight as EnBiD reads it, in a table of 1000 points that it interpolates."""
    rad = np.arange(TABLE + 2) / TABLE
    kernel = normalization(d) * (1 - rad * rad)
    kernel[TABLE + 1] = 0.0
    k = int(u * TABLE)
    return float(kernel[k] + (kernel[k + 1] - kernel[k]) * (u - rad[k]) * TABLE)


def metric_scales(low, high, point, own):
    """The scale of the metric along each axis at a point: the mean side of the boxes that overlap a box around the point, which starts at
    1.2 times the box of the point, with its shape, and is doubled until the parts of the boxes that it holds add up to the volume of one
    box (each box of the tree counting for the fraction of it that falls inside). Returns the
    scales, the boxes that overlap and the half sides of the box around the point, and those of the boxes that were tried before it."""
    sides = high - low
    half = 1.2 * 0.5 * (0.5 * sides[own])
    tried = []
    while True:
        half = half * 2
        lowest, highest = np.maximum(point - half, low), np.minimum(point + half, high)
        overlap = np.all(highest > lowest, axis=1)
        if np.prod((highest - lowest)[overlap] / sides[overlap], axis=1).sum() >= 1:
            return sides[overlap].sum(axis=0) / overlap.sum(), overlap, half, tried
        tried.append(half)


def nearest(positions, point, metric, count):
    """The ``count`` particles nearest to a point, with their squared distances in the metric (the point itself, at 0, is one of them), from
    the nearest to the farthest. The order is that of a stable sort: the order in which ``np.argpartition`` gives them depends on the version
    of numpy and on the processor, and the figure that is drawn from them (the order of its elements) would too."""
    distances = (((positions - point) * metric) ** 2).sum(axis=1)
    chosen = np.argsort(distances, kind="stable")[:count]
    return chosen, distances[chosen]


class Estimate:
    """The density at a particle and what it is made of: the scales of the metric, the neighbours and their weights."""

    def __init__(self, density, scales, overlap, half, tried, neighbours, distances, radius, weights, corrected):
        self.density, self.scales, self.overlap, self.half, self.tried = density, scales, overlap, half, tried
        self.neighbours, self.distances, self.radius, self.weights, self.corrected = neighbours, distances, radius, weights, corrected


def kernel_density(positions, masses, low, high, own, index, neighbours=NEIGHBOURS, bias=True, volume=True):
    """The density at the particle ``index`` that EnBiD gives with its default smoothing (``type_of_smoothing`` 3): the metric of the boxes
    of the tree around it, its ``neighbours`` nearest particles in that metric, and the sum of their masses weighted by the profile of
    the kernel, over the volume that the metric and the size of the kernel give. With ``bias`` the particle is counted at d / (d + 1) of
    the radius of the kernel, and with ``volume`` the scales are taken from the extent of the neighbours, once, if they fill much less
    than the region that the metric searches."""
    d = positions.shape[1]
    point = positions[index]
    scales, overlap, half, tried = metric_scales(low, high, point, own[index])
    metric = 1.0 / scales
    corrected = False
    for attempt in range(2):
        chosen, distances = nearest(positions, point, metric, neighbours)
        radius2 = distances.max()
        if attempt or not volume:
            break
        found_low, found_high = positions[chosen].min(axis=0), positions[chosen].max(axis=0)
        reach = np.sqrt(radius2) / metric
        margin = (found_high - found_low) * 25.0 / neighbours
        if not np.any((point + reach - found_high > margin) & (found_low - (point - reach) > margin)):
            break
        corrected = True
        metric = np.where(found_high != found_low, 1 / ((found_high - found_low) * 0.5), 1 / (2 * reach))
    weights = []
    for distance2 in distances:
        u = math.sqrt(distance2 / radius2)
        if u == 0 and bias:
            u = d / (1.0 + d)
        weights.append(table_profile(u, d) if u < 1 else 0.0)
    weights = np.array(weights)
    radius = math.sqrt(radius2)
    density = float((weights * masses[chosen]).sum() * np.prod(metric) / radius ** d)
    return Estimate(density, 1.0 / metric if corrected else scales, overlap, half, tried, chosen, distances, radius, weights, corrected)


def densities(positions, masses=None, neighbours=NEIGHBOURS, entropy=True, bias=True, volume=True, part_boundary=7):
    """The density at each particle, from the tree of ``make_tree_figures.build_tree`` and the smoothing above."""
    positions = np.asarray(positions, dtype=np.float32).astype(np.float64)
    masses = np.ones(len(positions)) if masses is None else np.asarray(masses, dtype=np.float64)
    _, leaves, _ = TREE.build_tree(positions, masses=masses, entropy=entropy, part_boundary=part_boundary)
    low, high = np.array([leaf.low for leaf in leaves]), np.array([leaf.high for leaf in leaves])
    own = np.zeros(len(positions), dtype=int)
    for k, leaf in enumerate(leaves):
        own[leaf.indices[0]] = k
    return np.array([kernel_density(positions, masses, low, high, own, i, neighbours, bias, volume).density for i in range(len(positions))])


# -- the figure ---------------------------------------------------------------------------------------------------------------------------
PANELS = ["the metric", "the kernel", "the smoothed density"]
OTHERS = [18, 44, 60, 66, 90]       # (particles whose kernels are drawn faintly in the second panel: two of the band, two of the clump, one of the background)
ZOOM = 1.2                          # (how much larger the toy is in the first panel than in the two others: the most that shows whole all the boxes of the tree that the box around the particle overlaps)
STRETCH = 1.2                       # (the two last panels are this much taller than the toy is, which stretches it along y by the same factor in all three)
ROW = 15.0                          # (the height of a row of a legend)
RAMP = TREE.RAMP
LEGENDS = [[("own", "box of the particle in the tree"), ("tried", "1.2 times it: {first} of a box held"), ("dashed", "doubled: {second} boxes held"),
            ("held", "parts of the boxes that it holds"), ("tint", "boxes of the tree that it overlaps"), ("mean", "box of their mean sides")],
           [("ellipse", "kernel of the particle"), ("other", "kernels of other particles"), ("neighbour", "neighbour, larger if heavier")],
           [("line", "weight applied, thicker if larger"), ("arrow", "bias correction on the particle")]]
EXTRA_CSS = (".pt{fill:%s}\n.frame{fill:none}\n.faint{fill:%s;fill-opacity:0.55}\n.leafbox{fill:none}\n.tint{fill-opacity:0.28;stroke-width:0.5}\n"
             ".search{fill:none;stroke:%s;stroke-width:1;stroke-dasharray:4 3}\n.tried{stroke:%s;stroke-width:1.4}\n.meanbox{fill:none;stroke-width:1.8}\n"
             ".ellipse{fill:none;stroke-width:1.8}\n.other{fill:none;stroke:%s;stroke-width:1}\n.mark{fill:none;stroke:%s;stroke-width:1.4}\n"
             ".link{fill:none;stroke:%s;stroke-width:0.8;stroke-dasharray:1.5 3}\n.region{fill:none;stroke:%s;stroke-width:1;stroke-dasharray:1.5 3}\n"
             ".weight{fill:none;stroke:%s;stroke-opacity:0.6;stroke-linecap:round}\n.ownbox{fill:none;stroke:%s;stroke-width:1.4}\n"
             ".held{fill-opacity:0.65;stroke-width:0}\n.inset{fill:%s;fill-opacity:0.92}\n.curve{fill:none;stroke:%s;stroke-width:1.2}\n.tiny{font-size:10px}\n%s\n"
             "@media (prefers-color-scheme:dark){.pt{fill:%s}.faint{fill:%s}.search{stroke:%s}.tried{stroke:%s}.other{stroke:%s}.mark{stroke:%s}"
             ".link{stroke:%s}.region{stroke:%s}.weight{stroke:%s}.ownbox{stroke:%s}.inset{fill:%s}.curve{stroke:%s}%s}\n")


def extra_css():
    light, dark, muted = STYLE.INK[0], STYLE.INK[1], STYLE.MUTED
    surface = STYLE.SURFACE
    violet = STYLE.PALETTE[5]
    return EXTRA_CSS % (light, muted[0], light, violet[0], muted[0], light, muted[0], muted[0], light, light, surface[0], light, TREE.ramp_css(0),
                        dark, muted[1], dark, violet[1], muted[1], dark, muted[1], muted[1], dark, dark, surface[1], dark, TREE.ramp_css(1))


def bias_css():
    """The arrow of the bias correction, in a color of its own (pink), with its head."""
    pink = STYLE.PALETTE[4]
    return (f".bias{{fill:none;stroke:{pink[0]};stroke-width:2.2;stroke-dasharray:4 2.5;marker-end:url(#arrow-bias)}}\n#arrow-bias path{{stroke:{pink[0]}}}\n"
            f"@media (prefers-color-scheme:dark){{.bias{{stroke:{pink[1]}}}#arrow-bias path{{stroke:{pink[1]}}}}}\n")


BIAS_HEAD = ('<marker id="arrow-bias" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">'
             '<path d="M2 1L8 5L2 9" fill="none" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>')


def head(total, title, description):
    return base_head(total, title, description).replace("</style>", extra_css() + bias_css() + "</style>", 1).replace("</defs>", BIAS_HEAD, 1)


def held(low, high, point, half):
    """What the box around ``point`` with the half sides ``half`` holds of the boxes of the tree: the boxes that it overlaps, and the volume
    of the parts of them that it holds, as a sum of the fractions of the boxes that they are."""
    lowest, highest = np.maximum(point - half, low), np.minimum(point + half, high)
    overlap = np.all(highest > lowest, axis=1)
    return overlap, lowest, highest, float(np.prod((highest - lowest)[overlap] / (high - low)[overlap], axis=1).sum())


def figure_data():
    """What the figure draws: the particles, the boxes of the tree, the estimates of the particle that it follows and of some others, and
    the first estimate of every particle (its mass over the volume of its box) and its smoothed density, with their shades."""
    positions = toy_particles().astype(np.float32).astype(np.float64)
    root, leaves, first = TREE.build_tree(positions)
    low, high = np.array([leaf.low for leaf in leaves]), np.array([leaf.high for leaf in leaves])
    own = np.zeros(len(positions), dtype=int)
    for k, leaf in enumerate(leaves):
        own[leaf.indices[0]] = k
    masses = np.ones(len(positions))
    estimates = {i: kernel_density(positions, masses, low, high, own, i) for i in [FOLLOWED] + OTHERS}
    smoothed = densities(positions)
    both = np.concatenate([first, smoothed])
    shades = [TREE.shades_of(values, both) for values in (first, smoothed)]
    return positions, root, low, high, estimates, first, smoothed, shades


def kernel_figure():
    """The figure: how the box around a particle grows and gives the metric, the kernel that follows, and the weights that the neighbours are
    given to make the smoothed density of every particle of the first estimates of the tree."""
    positions, root, low, high, estimates, first, smoothed, shades = figure_data()
    followed = estimates[FOLLOWED]
    d = 2
    box_width, left, gap, top = 190.0, 26.0, 24.0, 8.0
    scale = box_width / (root.high[0] - root.low[0])
    y_scale = STRETCH * scale
    height = y_scale * (root.high[1] - root.low[1])                                       # (of the kernel and of the smoothed density)
    height_metric = height - ROW * (len(LEGENDS[0]) - len(LEGENDS[1]))                    # (of the metric: its legend has the rows that make the difference)
    title_y, y0 = top + 16.0, top + 34.0
    panels_x = [left + k * (box_width + gap) for k in range(3)]
    bottom, bottom_metric = y0 + height, y0 + height_metric
    # the part of the toy that the metric shows: with the shape of its frame, ZOOM times smaller than the toy, and placed along y so that the particle
    # is at the same height in the three panels
    depth = y_scale * (root.high[1] - positions[FOLLOWED][1])                            # (of the particle under the top of the kernel, and of the metric)
    region_width, region_height = box_width / ZOOM, height_metric / ZOOM
    region_top = y0 + depth * (1 - 1 / ZOOM)
    zoom_x, zoom_y = ZOOM * scale, ZOOM * y_scale
    half_window = region_width / scale / 2                                               # (along x it is centered on the particle, and moved back into the toy if it comes out)
    window_x = min(max(positions[FOLLOWED][0], root.low[0] + half_window), root.high[0] - half_window)
    body = []
    point = positions[FOLLOWED]

    def frame(x0, y, frame_height):
        return f'<rect class="axis frame" x="{x0}" y="{y:.1f}" width="{box_width}" height="{frame_height:.1f}"/>'

    for k, name in enumerate(PANELS):
        body.append(text(panels_x[k], title_y, name, "th"))
    # the metric, in the part of the toy around the particle: the box of the particle in the tree, the box around it that starts as 1.2 times it
    # and is doubled until it holds one box of the tree (the fractions of the boxes that it holds add up to one), the boxes that it then
    # overlaps and the box of their mean sides
    assert len(followed.tried) == 1
    own = int(np.flatnonzero(np.all((low <= point) & (point <= high), axis=1))[0])
    first_size, final_size = followed.tried[0], followed.half
    first_held, final_held = held(low, high, point, first_size)[3], held(low, high, point, final_size)[3]

    def zoomed(x, y):
        return panels_x[0] + box_width / 2 + zoom_x * (x - window_x), y0 + depth - zoom_y * (y - point[1])

    def box(low_corner, high_corner, cls):
        x1, y1 = zoomed(low_corner[0], high_corner[1])
        return (f'<rect class="{cls}" x="{x1:.1f}" y="{y1:.1f}" width="{zoom_x * (high_corner[0] - low_corner[0]):.1f}" '
                f'height="{zoom_y * (high_corner[1] - low_corner[1]):.1f}"/>')

    body.append(f'<clipPath id="metric-box"><rect x="{panels_x[0]}" y="{y0}" width="{box_width}" height="{height_metric:.1f}"/></clipPath>')
    body.append(frame(panels_x[0], y0, height_metric))
    body.append('<g clip-path="url(#metric-box)">')
    _, lowest, highest, _ = held(low, high, point, final_size)
    for k in range(len(low)):
        body.append(box(low[k], high[k], "tint s2" if followed.overlap[k] else "leafbox axis"))
    for k in np.flatnonzero(followed.overlap):
        body.append(box(lowest[k], highest[k], "held s2"))
    body.append(box(low[own], high[own], "ownbox"))
    body.append(box(point - first_size, point + first_size, "search tried"))
    body.append(box(point - final_size, point + final_size, "search"))
    scales = followed.scales
    body.append(box(point - scales / 2, point + scales / 2, "meanbox b1"))
    for x, y in positions:
        cx, cy = zoomed(x, y)
        body.append(f'<circle class="pt" cx="{cx:.1f}" cy="{cy:.1f}" r="1.8"/>')
    cx, cy = zoomed(*point)
    body.append(f'<circle class="mark" cx="{cx:.1f}" cy="{cy:.1f}" r="4.5"/>')
    body.append("</g>")
    body.append(f'<line class="arr" x1="{panels_x[0]}" y1="{bottom_metric + 9:.1f}" x2="{panels_x[0] + 26}" y2="{bottom_metric + 9:.1f}"/>')
    body.append(text(panels_x[0] + 33, bottom_metric + 13, "x", "ts"))
    body.append(f'<line class="arr" x1="{panels_x[0] - 9}" y1="{bottom_metric:.1f}" x2="{panels_x[0] - 9}" y2="{bottom_metric - 26:.1f}"/>')
    body.append(text(panels_x[0] - 9, bottom_metric - 31, "y", "ts", "middle"))
    # the kernel: the particles, the kernels of others, the kernel of the particle and its neighbours, larger when their weight is, and the part
    # of the toy that the first panel shows
    def mapping(x0, y_top):
        return (lambda x: x0 + scale * (x - root.low[0])), (lambda y: y_top + y_scale * (root.high[1] - y))

    px, py = mapping(panels_x[1], y0)
    body.append(f'<clipPath id="kernel-box"><rect x="{panels_x[1]}" y="{y0}" width="{box_width}" height="{height:.1f}"/></clipPath>')
    body.append(frame(panels_x[1], y0, height))
    body.append('<g clip-path="url(#kernel-box)">')
    for other in OTHERS:
        estimate, center = estimates[other], positions[other]
        body.append(f'<ellipse class="other" cx="{px(center[0]):.1f}" cy="{py(center[1]):.1f}" rx="{scale * estimate.radius * estimate.scales[0]:.1f}" '
                    f'ry="{y_scale * estimate.radius * estimate.scales[1]:.1f}"/>')
    scales = followed.scales
    body.append(f'<ellipse class="ellipse b0" cx="{px(point[0]):.1f}" cy="{py(point[1]):.1f}" rx="{scale * followed.radius * scales[0]:.1f}" '
                f'ry="{y_scale * followed.radius * scales[1]:.1f}"/>')
    body.append("</g>")
    chosen = set(int(i) for i in followed.neighbours)
    for k, (x, y) in enumerate(positions):
        if k not in chosen:
            body.append(f'<circle class="faint" cx="{px(x):.1f}" cy="{py(y):.1f}" r="1.6"/>')
    for index, weight in zip(followed.neighbours, followed.weights):
        x, y = positions[int(index)]
        if weight > 0:
            body.append(f'<circle class="s0" cx="{px(x):.1f}" cy="{py(y):.1f}" r="{1.5 + 6 * weight:.1f}" fill-opacity="0.75" stroke-width="0"/>')
        else:
            body.append(f'<circle class="dot" cx="{px(x):.1f}" cy="{py(y):.1f}" r="2.5"/>')
    body.append(f'<circle class="mark" cx="{px(point[0]):.1f}" cy="{py(point[1]):.1f}" r="4.5"/>')
    region_x, region_y = px(window_x) - region_width / 2, region_top
    body.append(f'<rect class="region" x="{region_x:.1f}" y="{region_y:.1f}" width="{region_width:.1f}" height="{region_height:.1f}"/>')
    body.append(f'<line class="link" x1="{panels_x[0] + box_width}" y1="{y0}" x2="{region_x:.1f}" y2="{region_y:.1f}"/>')
    body.append(f'<line class="link" x1="{panels_x[0] + box_width}" y1="{bottom_metric:.1f}" x2="{region_x:.1f}" y2="{region_y + region_height:.1f}"/>')
    # the smoothed density of every particle, in shades, and how the particle that is followed gets its own: from its neighbours, with the weights
    mx, my = mapping(panels_x[2], y0)
    body.append(frame(panels_x[2], y0, height))
    for index, weight in zip(followed.neighbours, followed.weights):
        if weight > 0 and int(index) != FOLLOWED:
            x, y = positions[int(index)]
            body.append(f'<line class="weight" x1="{mx(x):.1f}" y1="{my(y):.1f}" x2="{mx(point[0]):.1f}" y2="{my(point[1]):.1f}" '
                        f'stroke-width="{0.6 + 5 * weight:.1f}"/>')
    for (x, y), shade in zip(positions, shades[1]):
        body.append(f'<circle class="r{shade}" cx="{mx(x):.1f}" cy="{my(y):.1f}" r="2.6"/>')
    body.append(f'<circle class="mark" cx="{mx(point[0]):.1f}" cy="{my(point[1]):.1f}" r="4.5"/>')
    # the weights of the particle that is followed, as an inset, in a corner where there are no neighbours: the profile of the kernel, its neighbours on it, and the
    # particle itself (circled), which is counted at d / (d + 1) of the radius of the kernel
    inset_w, inset_h = 100.0, 64.0
    inset_x = panels_x[2] + box_width - inset_w - 5.0
    inset_y = bottom - inset_h - 5.0
    plot_left, plot_right, plot_top, plot_bottom = inset_x + 17.0, inset_x + inset_w - 6.0, inset_y + 12.0, inset_y + inset_h - 15.0
    f_d = normalization(d)
    ux = lambda u: plot_left + (plot_right - plot_left) * u / 1.08                 # noqa: E731
    wy = lambda w: plot_bottom - (plot_bottom - plot_top) * w / (f_d * 1.08)       # noqa: E731
    body.append(f'<rect class="inset axis" x="{inset_x}" y="{inset_y:.1f}" width="{inset_w}" height="{inset_h}" rx="3"/>')
    body.append(f'<line class="axis" x1="{plot_left}" y1="{plot_bottom:.1f}" x2="{plot_right}" y2="{plot_bottom:.1f}"/>')
    body.append(f'<line class="axis" x1="{plot_left}" y1="{plot_top:.1f}" x2="{plot_left}" y2="{plot_bottom:.1f}"/>')
    curve = " ".join(f"{ux(u / 100):.1f},{wy(profile(u / 100, d)):.1f}" for u in range(0, 101))
    body.append(f'<polyline class="curve" points="{curve}"/>')
    moved = d / (1.0 + d)
    ratios = np.sqrt(followed.distances / followed.distances.max())
    for u, weight, index in zip(ratios, followed.weights, followed.neighbours):
        if int(index) == FOLLOWED:
            u = moved                                           # (the particle itself is counted at d / (d + 1) of the radius of the kernel)
        if weight > 0:
            body.append(f'<circle class="s0" cx="{ux(u):.1f}" cy="{wy(weight):.1f}" r="{1.2 + 3.5 * weight:.1f}" fill-opacity="0.75" stroke-width="0"/>')
        else:
            body.append(f'<circle class="dot" cx="{ux(u):.1f}" cy="{wy(weight):.1f}" r="1.8"/>')
        if int(index) == FOLLOWED:
            body.append(f'<circle class="mark" cx="{ux(u):.1f}" cy="{wy(weight):.1f}" r="3.4"/>')
    body.append(f'<line class="bias" x1="{ux(0) + 3:.1f}" y1="{wy(f_d) + 2:.1f}" x2="{ux(moved) - 4:.1f}" y2="{wy(profile(moved, d)) - 3:.1f}"/>')
    body.append(f'<circle class="mark" cx="{ux(0):.1f}" cy="{wy(f_d):.1f}" r="3.2"/>')
    body.append(text(inset_x + 4, inset_y + 9, "weight", "ts tiny"))
    body.append(text((plot_left + plot_right) / 2, inset_y + inset_h - 4, "distance, in radii", "ts tiny", "middle"))
    # the legend of each panel, under it, and the scale of the shades
    for k, entries in enumerate(LEGENDS):
        for row, (sign, label) in enumerate(entries):
            lx, ly = panels_x[k], (bottom_metric if k == 0 else bottom) + 28 + ROW * row
            if sign == "own":
                body.append(f'<rect class="ownbox" x="{lx}" y="{ly - 9}" width="16" height="8"/>')
            elif sign == "tried":
                body.append(f'<rect class="search tried" x="{lx}" y="{ly - 9}" width="16" height="8"/>')
            elif sign == "held":
                body.append(f'<rect class="held s2" x="{lx}" y="{ly - 9}" width="16" height="8"/>')
            elif sign == "dashed":
                body.append(f'<rect class="search" x="{lx}" y="{ly - 9}" width="16" height="8"/>')
            elif sign == "tint":
                body.append(f'<rect class="tint s2" x="{lx}" y="{ly - 9}" width="16" height="8"/>')
            elif sign == "mean":
                body.append(f'<rect class="meanbox b1" x="{lx}" y="{ly - 9}" width="16" height="8"/>')
            elif sign == "ellipse":
                body.append(f'<ellipse class="ellipse b0" cx="{lx + 8}" cy="{ly - 5}" rx="8" ry="3.5"/>')
            elif sign == "other":
                body.append(f'<ellipse class="other" cx="{lx + 8}" cy="{ly - 5}" rx="8" ry="3.5"/>')
            elif sign == "neighbour":
                body.append(f'<circle class="s0" cx="{lx + 8}" cy="{ly - 5}" r="4" fill-opacity="0.75" stroke-width="0"/>')
            elif sign == "line":
                body.append(f'<line class="weight" x1="{lx}" y1="{ly - 4}" x2="{lx + 16}" y2="{ly - 4}" stroke-width="3"/>')
            elif sign == "arrow":
                body.append(f'<line class="bias" x1="{lx}" y1="{ly - 4}" x2="{lx + 16}" y2="{ly - 4}"/>')
            else:
                raise ValueError(sign)
            body.append(text(lx + 24, ly, label.format(first=f"{first_held:.1f}", second=f"{final_held:.1f}")))
    scale_y = bottom + 28 + ROW * len(LEGENDS[2])
    body.append(text(panels_x[2], scale_y, "sparser", "ts"))
    for k in range(len(RAMP)):
        body.append(f'<rect class="r{k}" x="{panels_x[2] + 52 + 12 * k}" y="{scale_y - 10}" width="12" height="12"/>')
    body.append(text(panels_x[2] + 52 + 12 * len(RAMP) + 6, scale_y, "denser", "ts"))
    total = max(bottom_metric + 28 + ROW * len(LEGENDS[0]), bottom + 28 + ROW * len(LEGENDS[1])) + 6
    return (head(total, "The smoothing of the density of EnBiD, followed on one particle of a toy set of 100 particles in two dimensions",
                 "One particle of a toy set of 100 particles in two dimensions, followed through the smoothing of EnBiD, which turns the first estimates "
                 "of the tree into smoothed densities. The metric, in the part of the toy around the particle that the second panel marks: a box around "
                 "the particle, with the shape of its own box in the tree, starts at 1.2 times it and is doubled until it holds one box of the tree in "
                 "all, counting the fraction of each box that falls inside it, and the box of the mean of the sides of the boxes that it then overlaps, "
                 "gives the scales. The "
                 "kernel: the ten particles nearest to it in that metric, which fill an ellipse that is round in the metric, with weights that are "
                 "larger for the nearer ones, among the ellipses of other particles. The smoothed density: the density of every particle, in shades, "
                 "and for the particle that is followed the weights of its neighbours, as lines, which give its density, a shade that differs from its "
                 "first estimate, with an inset of the profile of the kernel, the neighbours on it, and the particle itself, counted a little farther "
                 "than it is.")
            + "\n".join(body) + "\n</svg>\n")


def figures():
    """The figures of the documentation: the file name of each, and what it holds."""
    return {"kernel.svg": kernel_figure()}


def main():
    STATIC.mkdir(parents=True, exist_ok=True)
    for name, svg in figures().items():
        (STATIC / name).write_text(svg, encoding="utf-8")
        print(f"wrote {STATIC / name}")


if __name__ == "__main__":
    main()
