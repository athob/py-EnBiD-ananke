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
Makes the figure of the tree of EnBiD of the documentation, docs/source/_static/tree.svg:

    python docs/make_tree_figures.py

The figure cuts a toy set of 44 particles in two dimensions in a box for each of them, the way EnBiD does: its first cut, with the
entropy of the particles along each axis, and the boxes that the cuts of the lowest entropy and the cuts that alternate between the axes
end with. The tree is made by a port of the tree of EnBiD (``build_tree``, the cuts at the median and the correction of the faces of the
nodes), whose densities, the mass of each particle over the volume of its box, are those of the real EnBiD in 3 and in 6 dimensions: the
tests of the figure (src/tests/test_tree_figure.py) check that, and that the figure is what this script draws. The style is the one of
the figures of py-ananke (docs/figure_style.py, copied from the other repositories of the suite).

Needs numpy.
"""
import ctypes
import ctypes.util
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


STYLE = load_module("_figure_style_of_the_tree_figures", ROOT / "docs" / "figure_style.py")
text, base_head = STYLE.text, STYLE.base_head


class Generator:
    """A generator of pseudo-random numbers in [0, 1) that is the same on any machine (SplitMix64), as the figures have to be."""

    def __init__(self, seed):
        self.state = seed

    def random(self):
        mask = (1 << 64) - 1
        self.state = (self.state + 0x9E3779B97F4A7C15) & mask
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & mask
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & mask
        return ((z ^ (z >> 31)) >> 11) / (1 << 53)

    def uniform(self, low, high):
        return low + (high - low) * self.random()

    def gaussian(self):
        """A number of the normal distribution (Box-Muller)."""
        return float(np.sqrt(-2 * np.log(1 - self.random())) * np.cos(2 * np.pi * self.random()))


# -- the toy: a thin band, a clump and a background, 44 particles in two dimensions ----------------------------------------------------
SEED = 27
BAND, CLUMP, BACKGROUND = 22, 10, 12
PARTICLES = BAND + CLUMP + BACKGROUND


def toy_particles():
    """The particles of the toy: a band that is thin along y, a compact clump and a uniform background."""
    g = Generator(SEED)
    points = [(g.uniform(-3.0, 3.0), 0.4 * g.gaussian()) for _ in range(BAND)]
    points += [(1.5 + 0.25 * g.gaussian(), 1.2 + 0.25 * g.gaussian()) for _ in range(CLUMP)]
    points += [(g.uniform(-3.2, 3.2), g.uniform(-2.2, 2.2)) for _ in range(BACKGROUND)]
    return np.array(points)


# -- a port of the tree of EnBiD ------------------------------------------------------------------------------------------------------
class Node:
    """A box of the tree: the particles that it holds, its faces, the axis of the last cut that made it, and its cut and children."""

    def __init__(self, indices, low, high, last_axis, depth):
        self.indices, self.low, self.high, self.last_axis, self.depth = indices, low, high, last_axis, depth
        self.axis = self.cut = self.left = self.right = self.entropies = None


def correct_faces(node, positions, total, part_boundary):
    """The correction of the faces of a node of at least ``part_boundary`` particles: a face that is farther from the particles than
    2 N^(1/d) of their mean spacing, together with the opposite one, or than 10 N^(1/d), is brought to 2 spacings from the outermost one."""
    d, count = len(node.low), len(node.indices)
    if not (part_boundary > 1 and count >= part_boundary):
        return
    points = positions[node.indices]
    lowest, highest = points.min(axis=0), points.max(axis=0)
    single = 10 * total ** (1.0 / d)
    both = single / 5
    for j in range(d):
        if (highest[j] - lowest[j]) / (node.high[j] - node.low[j]) > 1.0 / total:
            spacing = (highest[j] - lowest[j]) / (count - 1)
            gap_high, gap_low = node.high[j] - highest[j], lowest[j] - node.low[j]
            if gap_high > both * spacing and gap_low > both * spacing:
                node.high[j], node.low[j] = highest[j] + 2.0 * spacing, lowest[j] - 2.0 * spacing
            else:
                if gap_high > single * spacing:
                    node.high[j] = highest[j] + 2.0 * spacing
                if gap_low > single * spacing:
                    node.low[j] = lowest[j] - 2.0 * spacing


def load_log10f():
    """The logarithm in base 10 of a single precision number, as the C library of the machine computes it, which is what EnBiD calls. The one
    of numpy does not do: on a processor with AVX512 numpy takes the logarithm of single precision numbers from another library, which
    rounds some of them the other way, and an entropy that differs by that much can change the axis of a cut."""
    name = ctypes.util.find_library("m")
    if name is None:
        raise RuntimeError("The C library of the mathematics (libm) is not found: the port of the tree needs the logarithm that EnBiD calls")
    function = ctypes.CDLL(name).log10f
    function.restype, function.argtypes = ctypes.c_float, [ctypes.c_float]
    return lambda x: np.float32(function(float(x)))


LOG10F = load_log10f()


def entropies_of(node, positions, masses):
    """The Shannon entropy of the masses of the particles of a node along each axis, in as many equal bins as there are particles, with
    the arithmetic of EnBiD (the masses and their fractions in single precision, and the logarithm of a single precision number, that of the C
    library: ``LOG10F``)."""
    count = len(node.indices)
    points, mass = positions[node.indices], masses[node.indices]
    total = float(mass.sum())
    entropies = []
    for j in range(len(node.low)):
        width = (node.high[j] - node.low[j]) / count
        bins = ((points[:, j] - node.low[j]) / width).astype(int)
        if bins.max() >= count:
            raise ValueError("a particle is on the upper face of its node: EnBiD then counts it in a bin that it does not use, which is not in this port")
        weights = np.zeros(count, dtype=np.float32)
        for k, m in zip(bins, mass):
            weights[k] = np.float32(weights[k] + np.float32(m))
        entropy = 0.0
        for k in range(count):
            if weights[k] > 0:
                fraction = np.float32(float(weights[k]) / total)
                entropy -= float(fraction * LOG10F(fraction))
        entropies.append(entropy)
    return np.array(entropies)


def build_tree(positions, masses=None, entropy=True, part_boundary=7):
    """The tree that EnBiD makes of the particles with the median cuts (``median_splitting_on`` 1) and the general cells (``cubic_cells`` 0):
    the root node, the leaves, and the first estimate of the density of each particle, its mass over the volume of its box. The axis of a
    cut is the one of lowest entropy if ``entropy`` is true, and the axes are taken in turn otherwise."""
    if part_boundary == 1:
        raise NotImplementedError("the correction of the leaves only (part_boundary 1) is not in this port")
    positions = np.asarray(positions, dtype=np.float32).astype(np.float64)
    total, d = positions.shape
    masses = np.ones(total) if masses is None else np.asarray(masses, dtype=np.float64)
    margin = (0.5 if part_boundary != 0 else 1.0) / (total - 1.0)
    extent = positions.max(axis=0) - positions.min(axis=0)
    root = Node(np.arange(total), positions.min(axis=0) - extent * margin, positions.max(axis=0) + extent * margin, d, 0)
    leaves = []

    def cut(node):
        count = len(node.indices)
        if count == 1:
            leaves.append(node)
            return
        correct_faces(node, positions, total, part_boundary)
        points = positions[node.indices]
        if entropy:
            node.entropies = entropies_of(node, positions, masses)
            lowest, highest = points.min(axis=0), points.max(axis=0)
            smallest, axis, spread = -math.log10(1.0 / count), 0, False
            for j in range(d):
                if (highest[j] - lowest[j]) / (node.high[j] - node.low[j]) >= count * 0.01 / total:
                    if node.entropies[j] == smallest and node.last_axis == axis:
                        smallest, axis = node.entropies[j], j
                    if node.entropies[j] < smallest:
                        smallest, axis = node.entropies[j], j
                    spread = True
            if not spread:
                raise ValueError("no axis is spread enough: EnBiD then picks one at random")
        else:
            axis = (node.last_axis + 1) % d
        order = np.argsort(points[:, axis], kind="stable")
        below = count // 2
        node.axis = axis
        node.cut = (points[order[below - 1], axis] + points[order[below], axis]) / 2.0
        high_below, low_above = node.high.copy(), node.low.copy()
        high_below[axis] = low_above[axis] = node.cut
        node.left = Node(node.indices[order[:below]], node.low.copy(), high_below, axis, node.depth + 1)
        node.right = Node(node.indices[order[below:]], low_above, node.high.copy(), axis, node.depth + 1)
        cut(node.left)
        cut(node.right)

    cut(root)
    densities = np.zeros(total)
    for leaf in leaves:
        densities[leaf.indices[0]] = masses[leaf.indices[0]] / np.prod(leaf.high - leaf.low)
    return root, leaves, densities


def internal_nodes(node):
    """The nodes that are cut, from the root, each followed by those of its two halves."""
    if node.left is None:
        return []
    return [node] + internal_nodes(node.left) + internal_nodes(node.right)


# -- the figure --------------------------------------------------------------------------------------------------------------------------
PANELS = ["the first cut", "entropy cuts", "alternating cuts"]
RESULT = "the first estimate"
GROUP_LABEL = "the rest of the cuts as"
LEGEND = [("particle", None, "particle"), ("cut", 0, "cut at a value of x"), ("cut", 1, "cut at a value of y")]
STRETCH = 1.2                                 # (the panels are this much taller than the toy is, which stretches it along y by the same factor in all of them)
WIDTHS = [1.6, 1.3, 1.0, 0.75, 0.55]          # the width of a cut, by its depth in the tree (the cuts of a deeper level are thinner)
# the shades of the density of a particle, from the sparsest to the densest (in the light mode, then in the dark one: the densest is the
# most prominent on either background)
RAMP = [("#d6e6f5", "#1a3552"), ("#a9cbe8", "#27567f"), ("#74a9d8", "#3a7bb0"), ("#3e7fc1", "#5fa0d6"), ("#1f559b", "#9cc7ee"), ("#0b2d63", "#d6e9fb")]
EXTRA_CSS = (".pt{fill:%s}\n.hist{fill-opacity:0.35}\n.frame{fill:none}\n.cutline{fill:none;stroke-linecap:round}\n"
             ".grp{fill:none;stroke:%s;stroke-width:1.2;stroke-dasharray:1.5 4.5;stroke-linecap:round}\n%s\n"
             "@media (prefers-color-scheme:dark){.pt{fill:%s}.grp{stroke:%s}%s}\n")


def ramp_css(mode):
    """The rules of the shades of the density, for the light mode (0) or the dark one (1)."""
    return "".join(f".r{k}{{fill:{colors[mode]}}}" for k, colors in enumerate(RAMP))


def shades_of(densities, reference=None):
    """The shade of each density: the logarithm of the densities of ``reference`` (the densities themselves by default), from its fifth
    to its ninety-fifth percentile, is cut in as many equal parts as there are shades, and the densities outside are in the last ones."""
    logs = np.log10(densities if reference is None else reference)
    edges = np.linspace(*np.percentile(logs, [5, 95]), len(RAMP) + 1)[1:-1]
    return np.digitize(np.log10(densities), edges)


def extra_css():
    return EXTRA_CSS % (STYLE.INK[0], STYLE.MUTED[0], ramp_css(0), STYLE.INK[1], STYLE.MUTED[1], ramp_css(1))


def head(total, title, description):
    return base_head(total, title, description).replace("</style>", extra_css() + "</style>", 1)


def tree_figure():
    """The figure: the first cut, which both ways to cut start with, with its entropies, and the boxes that each way ends with."""
    points = toy_particles()
    root_e, leaves_e, first = build_tree(points, entropy=True)
    root_a, leaves_a, _ = build_tree(points, entropy=False)
    shades = shades_of(first)
    box_width, left, top = 134.0, 26.0, 8.0
    scale = box_width / (root_e.high[0] - root_e.low[0])
    box_height = STRETCH * scale * (root_e.high[1] - root_e.low[1])
    body = []

    def place(x0, y0):
        """The pixel of a point of the toy, for a panel whose box has its top left corner at (x0, y0)."""
        return (lambda x: x0 + scale * (x - root_e.low[0])), (lambda y: y0 + STRETCH * scale * (root_e.high[1] - y))

    def frame(x0, y0):
        return f'<rect class="axis frame" x="{x0}" y="{y0}" width="{box_width}" height="{box_height:.1f}"/>'

    def dots(x0, y0):
        px, py = place(x0, y0)
        return [f'<circle class="pt" cx="{px(x):.1f}" cy="{py(y):.1f}" r="1.7"/>' for x, y in points]

    def cut_line(node, x0, y0, width, dashed=False):
        px, py = place(x0, y0)
        if node.axis == 0:
            x1 = x2 = px(node.cut)
            y1, y2 = py(node.low[1]), py(node.high[1])
        else:
            y1 = y2 = py(node.cut)
            x1, x2 = px(node.low[0]), px(node.high[0])
        dash = ' stroke-dasharray="4 3"' if dashed else ""
        return (f'<line class="cutline b{node.axis}" x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                f'stroke-width="{width}"{dash}/>')

    y0 = top + 48.0
    title_y = top + 16.0                                # (the baseline of the title of the first cut and of the label of the frame)
    panels_x = [left, left + box_width + 34.0, left + 2 * box_width + 34.0 + 22.0]
    group_x, group_end = panels_x[1] - 12, panels_x[2] + box_width + 10
    panels_x.append(group_end + 24.0)                   # (the map of the first estimate, after the two ways to cut)
    # the two ways to go on, which start from the first cut, are grouped
    body.append(f'<rect class="grp" x="{group_x}" y="{top - 2}" width="{group_end - group_x}" height="{y0 + box_height + 10 - top + 2:.1f}" rx="12"/>')
    body.append(text(panels_x[1] + box_width + 11, y0 + box_height / 2 + 4, "or", "ts", "middle"))
    # the first cut: the particles, their counts in as many equal bins as particles along each axis, and the entropies
    body.append(text(panels_x[0], title_y, PANELS[0], "th"))
    body.append(text(group_x + 14, title_y, GROUP_LABEL, "th"))
    body.append(frame(panels_x[0], y0))
    body += dots(panels_x[0], y0)
    bins = PARTICLES
    for axis in (0, 1):
        counts = np.bincount(np.minimum(((points[:, axis] - root_e.low[axis]) / ((root_e.high[axis] - root_e.low[axis]) / bins)).astype(int),
                                        bins - 1), minlength=bins)
        for k, count in enumerate(counts):
            if not count:
                continue
            if axis == 0:
                step = box_width / bins
                body.append(f'<rect class="s{axis} hist" x="{panels_x[0] + k * step:.1f}" y="{y0 - 2 * count - 3:.1f}" width="{step:.1f}" '
                            f'height="{2 * count}"/>')
            else:
                step = box_height / bins
                body.append(f'<rect class="s{axis} hist" x="{panels_x[0] + box_width + 3:.1f}" y="{y0 + box_height - (k + 1) * step:.1f}" '
                            f'width="{2 * count}" height="{step:.1f}"/>')
    body.append(cut_line(root_e, panels_x[0], y0, WIDTHS[0], dashed=True))
    # the axes, named
    bottom = y0 + box_height
    body.append(f'<line class="arr" x1="{panels_x[0]}" y1="{bottom + 9:.1f}" x2="{panels_x[0] + 26}" y2="{bottom + 9:.1f}"/>')
    body.append(text(panels_x[0] + 33, bottom + 13, "x", "ts"))
    body.append(f'<line class="arr" x1="{panels_x[0] - 9}" y1="{bottom:.1f}" x2="{panels_x[0] - 9}" y2="{bottom - 26:.1f}"/>')
    body.append(text(panels_x[0] - 9, bottom - 31, "y", "ts", "middle"))
    entropies = root_e.entropies
    body.append(text(panels_x[0], bottom + 30, f"entropy along x: {entropies[0]:.2f}", "ts"))
    body.append(text(panels_x[0], bottom + 45, f"along y: {entropies[1]:.2f}, the lowest", "ts"))
    # the boxes of the two ways to cut
    for column, (root, name) in enumerate(((root_e, PANELS[1]), (root_a, PANELS[2])), start=1):
        x = panels_x[column]
        body.append(text(x + box_width / 2, (title_y + y0) / 2 + 4, name, "ts", "middle"))     # (a subtitle, halfway between the label and the box)
        body.append(frame(x, y0))
        for node in internal_nodes(root):
            body.append(cut_line(node, x, y0, WIDTHS[min(node.depth, len(WIDTHS) - 1)]))
        body += dots(x, y0)
    # the first estimate of each particle, from the boxes of the entropy cuts, in shades, with the way it comes from them
    body.append(text(panels_x[3], title_y, RESULT, "th"))
    body.append(frame(panels_x[3], y0))
    mx, my = place(panels_x[3], y0)
    for (x, y), shade in zip(points, shades):
        body.append(f'<circle class="r{shade}" cx="{mx(x):.1f}" cy="{my(y):.1f}" r="2.4"/>')
    start, end = panels_x[1] + box_width / 2, panels_x[3] + box_width / 2
    body.append(f'<path class="arr" d="M{start:.1f} {bottom + 5:.1f}V{bottom + 17:.1f}H{end:.1f}V{bottom + 6:.1f}"/>')
    sub_y = (title_y + y0) / 2 + 4                                   # (the scale of the shades, above the map, on the line of the subtitles: sparser, the shades, denser)
    scale_x = panels_x[3] + (box_width - 10 * len(RAMP)) / 2
    body.append(text(scale_x - 5, sub_y, "sparser", "ts", "end"))
    for k in range(len(RAMP)):
        body.append(f'<rect class="r{k}" x="{scale_x + 10 * k:.1f}" y="{sub_y - 9:.1f}" width="10" height="10"/>')
    body.append(text(scale_x + 10 * len(RAMP) + 5, sub_y, "denser", "ts"))
    # the legend, in the room to the right of the entropies: the particles, which the panels have, and then the cuts
    legend_y = bottom + 42
    lx = panels_x[0] + 168
    for kind, axis, label in LEGEND:
        if kind == "cut":
            body.append(f'<line class="cutline b{axis}" x1="{lx}" y1="{legend_y - 4}" x2="{lx + 16}" y2="{legend_y - 4}" stroke-width="2"/>')
        else:
            body.append(f'<circle class="pt" cx="{lx + 8}" cy="{legend_y - 4}" r="2.5"/>')
        body.append(text(lx + 24, legend_y, label))
        lx += 24 + int(len(label) * 6.0) + 22
    total = bottom + 58
    return (head(total, "The tree of EnBiD on a toy set of 44 particles in two dimensions",
                 "A toy set of 44 particles in two dimensions: a band that is thin along y, a clump and a background. First, the first cut of the "
                 "tree, which both ways to cut start with: the particles are counted in as many equal bins as there are particles along each axis, "
                 "which gives the entropy of each (a lower value along y than along x), and the root box is cut along y, at the median, halfway "
                 "between the two middle particles. Then, one way or the other, the rest of the cuts: the 44 boxes, one for each particle, that "
                 "the cuts of the lowest entropy make, which are long and thin where the particles are in a band, or the boxes that the cuts "
                 "that alternate between the axes make. Last, the first estimate of the density of each particle, its mass over the volume of its "
                 "box, from the boxes of the cuts of the lowest entropy, in shades from the sparsest to the densest.")
            + "\n".join(body) + "\n</svg>\n")


def figures():
    """The figures of the documentation: the file name of each, and what it holds."""
    return {"tree.svg": tree_figure()}


def main():
    STATIC.mkdir(parents=True, exist_ok=True)
    for name, svg in figures().items():
        (STATIC / name).write_text(svg, encoding="utf-8")
        print(f"wrote {STATIC / name}")


if __name__ == "__main__":
    main()
