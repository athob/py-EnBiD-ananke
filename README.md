# py-EnBiD-ananke

[![PyPI - Version](https://img.shields.io/pypi/v/enbid_ananke)](https://pypi.org/project/enbid-ananke/)
[![CI](https://github.com/athob/py-EnBiD-ananke/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/athob/py-EnBiD-ananke/actions/workflows/ci.yml)
[![Documentation Status](https://readthedocs.org/projects/py-enbid-ananke/badge/?version=latest)](https://py-enbid-ananke.readthedocs.io/en/latest/?badge=latest)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.13937082.svg)](https://doi.org/10.5281/zenodo.13937082)
[![License](https://img.shields.io/badge/license-GPL--2.0--or--later-blue.svg)](https://github.com/athob/py-EnBiD-ananke/blob/main/LICENSE)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/15711/badge)](https://www.bestpractices.dev/projects/15711)
[![Slack](https://img.shields.io/badge/slack-chat-green.svg)](https://join.slack.com/t/ananke-users/shared_invite/zt-37wmyn7ki-kmroxUul2W_VdFlEt0qCig)

Python wrapper for EnBiD ([Sharma & Steinmetz 2011](http://ascl.net/1109.012)), which estimates densities of discretely sampled data based on a binary space partitioning tree, to be used by [py-ananke](https://github.com/athob/py-ananke).

## Installation

The package can be installed from PyPI:

```bash
pip install enbid_ananke
```

To use a version available on the repository instead, give the branch of your choice (here [main](https://github.com/athob/py-EnBiD-ananke/tree/main)):

```bash
pip install git+https://github.com/athob/py-EnBiD-ananke@main
```

A last option is to clone the repository, check out the branch of your choice and run `pip install .` from its root.

### Requirements

Python 3.8 to 3.15, on a Unix system: Windows is not supported. Whenever pip has to build the package (from the repository, or where no ready-made wheel is available), the build downloads the EnBiD source (from SourceForge), checks it against its SHA-256 and compiles it, which needs network access, `tar`, GNU make (3.82 or later) and g++ (8.5 or later).

`enbid_ananke` requires the use of the following modules:

- numpy v1.22 and after, before v3
- pandas v2 and after, before v4
- scikit-learn v1.1 and after, before v2

## Usage

Visit the [jupyter](https://github.com/athob/py-EnBiD-ananke/tree/main/jupyter) directory for example uses, and the [documentation](https://py-enbid-ananke.readthedocs.io) for the API reference.

## What's under the hood

`py-EnBiD-ananke` wraps EnBiD ([Sharma & Steinmetz 2011](http://ascl.net/1109.012)), whose algorithm is described in [Sharma & Steinmetz (2006)](https://doi.org/10.1111/j.1365-2966.2006.11043.x) and builds on the FiEstAS algorithm of [Ascasibar & Binney (2005)](https://doi.org/10.1111/j.1365-2966.2004.08480.x). This section says how the density that `enbid` returns is determined, with the values that this package gives to the options of EnBiD. The options that it lets you change are listed at the end.

### The density

For each particle, `enbid` returns an estimate of the density of the whole set of particles at the position of that particle. With 3D positions only, it is a density in space: the number of particles per unit of volume, or, if each particle has a mass, the mass per unit of volume. With 3D velocities as well, each particle is a point of a 6D space, its position and its velocity together, and the density is a density in phase space, per unit of volume of the positions and of volume of the velocities. The units are those of the coordinates as given.

The estimate is made in two steps: a tree cuts the space in a box for each particle, which gives a first, noisy estimate, and a smoothing then averages it over the neighbours of the particle. With the default options, neither needs a scale that relates a position to a velocity, or one axis to another, since both take their scales from the particles: changing the unit of an axis changes the density by the factor of the volume, and by nothing else.

### The tree

The tree cuts the space until each particle is alone in a box.

- **The first box** is the smallest box that holds all the particles, made larger on each side by half of the mean spacing of the particles along that axis (the extent of the particles divided by $N - 1$, with $N$ the number of particles), or by the whole spacing if `part_boundary` is 0.
- **A cut** divides a box that holds more than one particle in two, by a plane perpendicular to one axis, at the median of the particles of the box along that axis: halfway between the two middle ones, so that each half holds half of the particles (the half above has one more when their number is odd). The two boxes are cut in turn, and so on until each box holds one particle: these $N$ boxes are the leaves of the tree.
- **The axis of a cut** is the one along which the particles of the box are the most structured, which is the one of lowest Shannon entropy. Along each axis, the particles of the box are counted, weighted by their masses, in as many equal bins as the box holds particles, and the entropy is $S = -\sum_i p_i \log p_i$, with $p_i$ the fraction of the mass that falls in the bin $i$. An axis along which the particles are spread evenly has the highest entropy, and one along which they are clustered the lowest. The cuts are made where the density varies, and an axis along which it does not is cut less.
- **The faces of a box** are corrected when the box holds at least 7 particles (`part_boundary`): a face that is far from the particles of the box, compared with their spacing, is pulled in. A box at the edge of the distribution would otherwise extend over empty space, and the density at its particles would be underestimated. With $s$ the mean spacing of the particles of the box along an axis (their extent divided by their number minus one), $d$ the number of dimensions and $N$ the number of particles of the whole set, a pair of faces that are both farther than $2 N^{1/d} s$ from the outermost particles are both brought to $2 s$ from them, and a single face farther than $10 N^{1/d} s$ is brought to $2 s$. It is only made along an axis where the particles of the box fill more than a fraction $1/N$ of its extent.

![The tree of EnBiD on a toy set of 44 particles in two dimensions: the first cut, which both ways to cut start with, with the entropy of the particles along each axis, then, one way or the other, the 44 boxes that the cuts of the lowest entropy make, or the boxes that the cuts that alternate between the axes make](https://raw.githubusercontent.com/athob/py-EnBiD-ananke/main/docs/source/_static/tree.svg)

*The tree of EnBiD on a toy set of 44 particles in two dimensions: a band along x, a clump and a background. Left, the first cut, which both ways of going on start with: the particles are counted in 44 equal bins along each axis (bars), which gives an entropy of 1.46 along x and 1.31 along y; the box is cut along y, the axis of lowest entropy, at the median (dashed), halfway between the two middle particles. In the dotted frame, the rest of the cuts as the cuts of the lowest entropy (middle), whose boxes are long and thin where the particles are in a band, or as the cuts that alternate between the axes (`node_splitting_criterion` 0, right), starting with y, which is also where the first cut is here; each ends with the 44 boxes, one for each particle. Right, the first estimate of the density of each particle, its mass over the volume of its box, from the boxes of the cuts of the lowest entropy, in the shades of the scale. The lines of the first cuts are the thicker ones.*

Each particle then has a box, of volume $V$, the product of its sides, and a first estimate of its density, $m / V$ with $m$ its mass (1 if there are no masses). It scatters around the density that the particles sample by a factor of about 3 (0.5 dex), however many particles there are: with more of them the boxes are smaller, and the scatter the same.

### The smoothing

By default, the first estimate is smoothed with a kernel whose shape follows the boxes around the particle: it is the adaptive-metric spherical kernel (`type_of_smoothing` 3), with the Epanechnikov profile (`type_of_kernel` 3).

- **The metric.** Along each axis $k$, the scale around a particle is the mean side $s_k$ of the boxes that are near it: those that overlap a small box centered on the particle, which has the shape of the box of the particle, starts at 1.2 times it and is doubled until it holds one box of the tree in all, counting for each box the fraction of it that falls inside. A distance is measured in units of these sides, so that the boxes around the particle are cubes. The kernel is then round in these units, and elongated along the axes where the boxes are, which makes the smoothing follow the local shape of the distribution without a scale chosen by hand.
- **The neighbours.** They are the `ngb` particles nearest to the particle in this metric, itself included (64 by default; a set has to hold at least that many particles). With $h$ the distance of the farthest, which sets the size of the kernel, and $r_i$ that of the neighbour $i$,

  $$
  \rho = \frac{1}{h^{d} \prod_{k=1}^{d} s_k} \sum_i m_i\, W\!\left(\frac{r_i}{h}\right), \qquad
  W(u) = f_d \, (1 - u^2) \quad (u < 1),
  $$

  where $W$ is the Epanechnikov profile, with $f_d$ such that it integrates to 1 over the ball of radius 1 in $d$ dimensions: $f_3 = 15 / 8\pi = 0.597$ and $f_6 = 24 / \pi^3 = 0.774$. The farthest neighbour has no weight, since $W(1) = 0$.
- **The bias correction** (`kernel_bias_correction`, on). At the position of its own particle, the kernel gives that particle the highest weight, which makes the estimate too high on average when the particles are scattered at random, by a factor $1 + d / (2\,\mathtt{ngb})$: 2.3% in 3D and 4.7% in 6D with 64 neighbours. The particle is therefore counted as if it were at a distance $h\,d / (d + 1)$, the mean distance of the points of a ball of radius $h$.
- **The volume correction** (`vol_corr`, on). Near the edge of the distribution, the metric can be too wide for the neighbours: if along an axis the nearest neighbours fill much less than the region that the metric searches, on each side (the gap is more than $25\,$ times their extent divided by `ngb`), the scale along each axis is taken from half the extent of the neighbours instead, and the search is made once more.

![The smoothing of EnBiD on one particle of a toy set of 100 particles in two dimensions, which turns the first estimates of the tree into smoothed densities: the metric, in steps, from the boxes of the tree around the particle, the kernel that follows from it, and the smoothed density of every particle, with the weights that its neighbours are given for the particle that is followed](https://raw.githubusercontent.com/athob/py-EnBiD-ananke/main/docs/source/_static/kernel.svg)

*The smoothing of EnBiD on one particle (circled) of a toy set of 100 particles in two dimensions, with 10 neighbours, which turns the first estimates of the first figure into smoothed densities. Left, the metric, in the part of the toy that the dotted box of the second panel marks: around the box of the particle in the tree (black), a box of the same shape that is 1.2 times as large (light dashed) holds 0.6 of a box, counting for each box of the tree the fraction of it that falls inside, which is too little, so it is doubled (dark dashed) and holds 2.5 boxes, enough; the scale along each axis is the mean side of the boxes that it then overlaps (light green, and the parts that it holds darker), and the box of these mean sides (orange) is what the metric is made of, wider than tall for this particle. Middle, the kernel: the 10 particles nearest to the particle in that metric (large dots) fill an ellipse that is round in it (blue), whose size the farthest sets; the ellipses of other particles (gray) have other shapes and sizes. Right, the smoothed density of every particle, in the shades of the first figure; for the particle that is followed, its 8 neighbours with a weight, joined to it by lines that are thicker for a larger weight, give it a smoothed density of another shade than its first estimate. The inset is the profile of the kernel, which gives the weights: the neighbours are on it, the farthest has no weight, and the particle itself (circled) is counted at $d / (d + 1) = 2/3$ of a radius instead of 0 (the pink arrow), as the bias correction says.*

How much an estimate scatters depends on the number of neighbours, not on that of the particles: for particles that sample a uniform density, the scatter around it is about $\sqrt{2(d + 2) / ((d + 4)\,\mathtt{ngb})}$ of the density, which is 0.15 in 3D and 0.16 in 6D with 64 neighbours, and it falls as $1 / \sqrt{\mathtt{ngb}}$. A run with 20,000 particles in 3D scattered by 0.16. The estimates are the least reliable at the edge of the distribution, where fewer particles surround each one, and in 6D, where the fraction of the particles that are near an edge is large.

### The options

The values below are those of this package, and `run_enbid` documents each option.

| Option | Default | What it does |
| --- | --- | --- |
| `ngb` | 64 | The number of neighbours of the smoothing. |
| `type_of_smoothing` | 3 | 0: none (the estimate of the tree), 1: FiEstAS smoothing (the density of a box around the particle that holds `ngb` particle masses, a few of them), 2: a spherical kernel in the coordinates as given, 3: the adaptive-metric spherical kernel described above, 4 and 5: the same two, the first in the coordinates as given and the second with the adaptive metric, with a kernel that is a product of the profile along each axis. |
| `type_of_kernel` | 3 | The profile of the kernel: 0 B-spline, 1 top hat, 2 bi-weight, 3 Epanechnikov, 4 cloud in cell, 5 triangular-shaped cloud. |
| `kernel_bias_correction` | 1 | The bias correction above. |
| `vol_corr` | 1 | The volume correction above. |
| `node_splitting_criterion` | 1 | 1: the axis of lowest entropy, 0: the axes in turn. |
| `median_splitting_on` | 1 | 1: cuts at the median, 0: cuts around the mean of the particles, which is faster to build. |
| `part_boundary` | 7 | The number of particles from which the faces of a box are corrected (1: the leaves only, 0: none). |
| `cubic_cells` | 0 | 1: each cut is made along the axis where the particles are the most spread, within the positions or within the velocities (the one of lowest entropy), and the kernel has the same size along the three position axes, and along the three velocity axes. |
| `spatial_scale` | 1 | With velocities, the factor by which the positions are divided before the tree: it has no effect with the default smoothing, and it does with a smoothing that has no adaptive metric (2 and 4). |
| `anisotropy_kernel` | 0 | 1: the kernel is an ellipsoid, rotated along the covariance of the `ngb_a` nearest particles (`anisotropy` sets the smallest ratio of its axes). Only with the smoothing 2 and 3. |

## Citing

If you use py-EnBiD-ananke in your work, please cite, in this order:

1. The py-ananke article ([Thob et al. 2024](https://doi.org/10.21105/joss.06234)): this is the main citation. GitHub's "Cite this repository" button gives it in the usual formats, from [`CITATION.cff`](https://github.com/athob/py-EnBiD-ananke/blob/main/CITATION.cff).
2. The Zenodo record of py-EnBiD-ananke itself ([10.5281/zenodo.13937082](https://doi.org/10.5281/zenodo.13937082)). The article alone could suggest that the whole py-ananke pipeline was used; this one makes clear that py-EnBiD-ananke was the software. That DOI stands for all versions; each release also has a DOI of its own on Zenodo, which is the one to cite to name the version you used.
3. EnBiD ([Sharma & Steinmetz 2011](http://ascl.net/1109.012)), the code this package wraps.

## Contributing

Bug reports and feature requests go to the [issue tracker](https://github.com/athob/py-EnBiD-ananke/issues), which has a form for each. Contributions are welcome: see [CONTRIBUTING.md](https://github.com/athob/py-EnBiD-ananke/blob/main/CONTRIBUTING.md), and the [code of conduct](https://github.com/athob/py-EnBiD-ananke/blob/main/CODE_OF_CONDUCT.md). Please report security problems privately, as described in [SECURITY.md](https://github.com/athob/py-EnBiD-ananke/blob/main/SECURITY.md).

## License

py-EnBiD-ananke is licensed under the GNU General Public License v2.0 or later: see [LICENSE](https://github.com/athob/py-EnBiD-ananke/blob/main/LICENSE) and [COPYRIGHT](https://github.com/athob/py-EnBiD-ananke/blob/main/COPYRIGHT). EnBiD itself, which the package builds and ships, is distributed under the same terms.
