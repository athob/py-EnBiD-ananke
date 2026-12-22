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
Tests of the section "What's under the hood" of the README, which says how the density that ``enbid`` returns is determined: its
values are those of the package, its numbers are worked out again here, what it says of the estimates is measured with the real EnBiD
(these tests are run when the executables are built, and skipped otherwise), and what it says of the algorithm is looked for in the
source of EnBiD, which the build leaves next to the executables.
"""
import math
import pathlib
import re

import numpy as np
import pytest

from ..enbid_ananke import enbid, run_enbid, CONSTANTS, DEFAULT_FOR_PARAMFILE, DEFAULT_NGB, TTAGS
from .utils import in_tmp_wd

ROOT = pathlib.Path(__file__).resolve().parents[2]
README = (ROOT / "README.md").read_text(encoding="utf-8")
built = CONSTANTS.enbid3d.is_file() and CONSTANTS.enbid6d.is_file()
needs_enbid = pytest.mark.skipif(not built, reason="EnBiD is not built (installing the package builds it)")


def section():
    """The text of the section, up to the next one."""
    start = README.index("\n## What's under the hood\n") + 1
    return README[start:README.index("\n## Citing\n", start) + 1]


def subsection(title):
    text = section()
    start = text.index(f"\n### {title}\n")
    end = text.find("\n### ", start + 5)
    return text[start:end if end > 0 else len(text)]


def source_of_enbid(name):
    """The text of a file of the C++ source of EnBiD, which is next to the executables once they are built."""
    return (CONSTANTS.enbid3d.parent / "src" / name).read_text(encoding="latin-1")


def squeezed(text):
    """The text of C++ without its comments and its white space, to look for a statement whatever the way it is laid out and what is
    written around it."""
    return re.sub(r"\s+", "", re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.DOTALL))


def function_of(file, name, next_name):
    """The code of the function ``name`` of a file of the source (squeezed), up to the one that follows it: a statement that other
    functions of the file have too is then looked for in the right one."""
    text = source_of_enbid(file)
    start = text.index(f"{name}(")
    return squeezed(text[start:text.index(f"{next_name}(", start)])


def options():
    """The table of the options: {name: (default, what it does)}."""
    rows = re.findall(r"^\| `(\w+)` \| (\S+) \| (.+) \|$", subsection("The options"), flags=re.MULTILINE)
    return {name: (default, what) for name, default, what in rows}


def cloud(n, seed, dimensions=3):
    return np.random.default_rng(seed).uniform(size=(n, dimensions))


def interior(points):
    return np.all((points > 0.2) & (points < 0.8), axis=1)


# -- the place of the section ------------------------------------------------------------------------------------------------------

def test_the_section_is_between_the_usage_and_the_citation_and_has_its_four_subsections_in_order():
    assert README.index("\n## Usage\n") < README.index("\n## What's under the hood\n") < README.index("\n## Citing\n")
    assert re.findall(r"^### (.+)$", section(), flags=re.MULTILINE) == ["The density", "The tree", "The smoothing", "The options"]
    assert not re.search(r"^#+ What (a|an|the) ", section(), flags=re.MULTILINE)


def test_the_section_names_the_code_and_the_two_papers_that_its_algorithm_comes_from():
    text = section()
    assert "[Sharma & Steinmetz 2011](http://ascl.net/1109.012)" in text           # (the code, as the rest of the README cites it)
    assert "[Sharma & Steinmetz (2006)](https://doi.org/10.1111/j.1365-2966.2006.11043.x)" in text
    assert "[Ascasibar & Binney (2005)](https://doi.org/10.1111/j.1365-2966.2004.08480.x)" in text


def test_the_section_says_nothing_of_the_files_of_a_run_or_of_what_the_package_needs_the_estimates_for():
    text = section().lower()
    for word in ("py-ananke", "gadget", "parameter file", "executable", "subprocess", "hash", "ascii"):
        assert word not in text, word


# -- the values of the package ---------------------------------------------------------------------------------------------------

def test_the_options_of_the_table_are_options_of_run_enbid_with_the_defaults_of_the_package():
    table = options()
    defaults = {"ngb": DEFAULT_NGB, **{name: DEFAULT_FOR_PARAMFILE[getattr(TTAGS, name)] for name in table if name != "ngb"}}
    assert list(table) == ["ngb", "type_of_smoothing", "type_of_kernel", "kernel_bias_correction", "vol_corr", "node_splitting_criterion",
                           "median_splitting_on", "part_boundary", "cubic_cells", "spatial_scale", "anisotropy_kernel"]
    for name, (default, _) in table.items():
        assert float(default) == float(defaults[name]), name
    if run_enbid.__doc__ is not None:
        for name in table:
            assert f"{name} : " in run_enbid.__doc__, name


def test_the_text_gives_the_defaults_of_the_package_where_it_says_them():
    text = section()
    assert DEFAULT_NGB == 64 and "(64 by default;" in text and "with 64 neighbours" in text
    assert DEFAULT_FOR_PARAMFILE[TTAGS.part_boundary] == 7 and "holds at least 7 particles (`part_boundary`)" in text
    assert DEFAULT_FOR_PARAMFILE[TTAGS.type_of_smoothing] == 3 and "(`type_of_smoothing` 3)" in text
    assert DEFAULT_FOR_PARAMFILE[TTAGS.type_of_kernel] == 3 and "(`type_of_kernel` 3)" in text
    assert DEFAULT_FOR_PARAMFILE[TTAGS.kernel_bias_correction] == 1 and "(`kernel_bias_correction`, on)" in text
    assert DEFAULT_FOR_PARAMFILE[TTAGS.vol_corr] == 1 and "(`vol_corr`, on)" in text
    assert DEFAULT_FOR_PARAMFILE[TTAGS.median_splitting_on] == 1 and DEFAULT_FOR_PARAMFILE[TTAGS.node_splitting_criterion] == 1
    assert DEFAULT_FOR_PARAMFILE[TTAGS.cubic_cells] == 0 and DEFAULT_FOR_PARAMFILE[TTAGS.anisotropy_kernel] == 0


def test_the_numbers_of_the_text_are_the_ones_that_the_kernel_gives():
    scipy_integrate = pytest.importorskip("scipy.integrate")
    text = section()
    for d, normalization, bias, scatter in ((3, "0.597", "2.3%", "0.15"), (6, "0.774", "4.7%", "0.16")):
        surface = 2 * math.pi ** (d / 2) / math.gamma(d / 2)
        volume = surface / d
        profile = scipy_integrate.quad(lambda u: (1 - u * u) * surface * u ** (d - 1), 0, 1)[0]
        f_d = 1 / profile
        squared = scipy_integrate.quad(lambda u: (f_d * (1 - u * u)) ** 2 * surface * u ** (d - 1), 0, 1)[0]
        assert f"{f_d:.3f}" == normalization and f"f_{d} = " in text.replace("$", "") and normalization in text
        assert f_d * volume == pytest.approx((d + 2) / 2)
        assert 1 + (f_d * volume - 1) / 64 == pytest.approx(1 + d / (2 * 64)) and f"{100 * d / (2 * 64):.1f}%" == bias and bias in text
        assert math.sqrt(volume * squared / 64) == pytest.approx(math.sqrt(2 * (d + 2) / ((d + 4) * 64)))
        assert f"{math.sqrt(2 * (d + 2) / ((d + 4) * 64)):.2f}" == scatter
    assert "0.15 in 3D and 0.16 in 6D" in text and "$f_3 = 15 / 8\\pi = 0.597$ and $f_6 = 24 / \\pi^3 = 0.774$" in text
    assert 15 / (8 * math.pi) == pytest.approx(0.597, abs=5e-4) and 24 / math.pi ** 3 == pytest.approx(0.774, abs=5e-4)


# -- what the text says of the estimates, measured -----------------------------------------------------------------------------------

@needs_enbid
@in_tmp_wd
def test_changing_the_unit_of_an_axis_changes_the_density_by_the_factor_of_the_volume_and_by_nothing_else():
    positions, velocities = np.random.default_rng(8).normal(size=(1200, 3)), np.random.default_rng(9).normal(size=(1200, 3))
    base = enbid(positions, velocities=velocities, name="base", verbose=False, ngb=32)
    longer = enbid(5 * positions, velocities=velocities, name="longer", verbose=False, ngb=32)
    swapped = enbid(5 * positions, velocities=0.2 * velocities, name="swapped", verbose=False, ngb=32)
    np.testing.assert_allclose(longer * 125, base, rtol=1e-4)
    np.testing.assert_allclose(swapped, base, rtol=1e-4)
    assert "With the default options, neither needs a scale that relates a position to a velocity, or one axis to another" in section()
    assert "changing the unit of an axis changes the density by the factor of the volume, and by nothing else" in section()


@needs_enbid
@in_tmp_wd
@pytest.mark.parametrize("particles", [2000, 20000])
def test_the_estimate_of_the_tree_scatters_by_half_a_dex_whatever_the_number_of_particles(particles):
    points = cloud(particles, particles)
    scatter = np.log10(enbid(points, name="raw", verbose=False, ngb=16, type_of_smoothing=0)[interior(points)]).std()
    assert 0.4 < scatter < 0.6
    assert "by a factor of about 3 (0.5 dex), however many particles there are" in section()


@needs_enbid
@in_tmp_wd
def test_the_smoothed_estimate_scatters_as_the_text_says_and_as_one_over_the_square_root_of_the_neighbours():
    points = cloud(20000, 5)
    inside = interior(points)
    scatter = {n: (lambda rho: rho.std() / rho.mean())(enbid(points, name=f"n{n}", verbose=False, ngb=n)[inside]) for n in (16, 64)}
    assert 0.12 < scatter[64] < 0.22 and 1.7 < scatter[16] / scatter[64] < 2.3
    assert "A run with 20,000 particles in 3D scattered by 0.16" in section() and 0.14 < scatter[64] < 0.19


@needs_enbid
@in_tmp_wd
def test_the_bias_correction_removes_an_excess_of_d_over_two_neighbours_of_the_density():
    points = cloud(20000, 5)
    inside = interior(points)
    corrected = enbid(points, name="on", verbose=False, ngb=64)[inside]
    not_corrected = enbid(points, name="off", verbose=False, ngb=64, kernel_bias_correction=0)[inside]
    assert not_corrected.mean() / corrected.mean() == pytest.approx(1 + 3 / (2 * 64), abs=0.008)
    assert "$1 + d / (2\\,\\mathtt{ngb})$: 2.3% in 3D" in section()


@needs_enbid
@in_tmp_wd
def test_a_set_has_to_hold_at_least_ngb_particles_itself_included():
    points = cloud(10, 1)
    assert enbid(points, name="enough", verbose=False, ngb=10).shape == (10,)
    with pytest.raises(Exception):
        enbid(points, name="not_enough", verbose=False, ngb=11)
    assert "a set has to hold at least that many particles" in section()


@needs_enbid
@in_tmp_wd
@pytest.mark.parametrize("smoothing, matters", [(3, False), (5, False), (2, True), (4, True)])
def test_the_spatial_scale_matters_only_with_a_smoothing_that_has_no_adaptive_metric(smoothing, matters):
    positions, velocities, s = np.random.default_rng(3).normal(size=(700, 3)), np.random.default_rng(4).normal(size=(700, 3)), 4.0
    options_ = dict(verbose=False, ngb=16, type_of_smoothing=smoothing)
    base = enbid(positions, velocities=velocities, name="base", **options_)
    divided = enbid(s * positions, velocities=velocities, name="divided", spatial_scale=s, **options_)
    not_divided = enbid(s * positions, velocities=velocities, name="not_divided", spatial_scale=1, **options_)
    np.testing.assert_allclose(divided * s ** 3, base, rtol=1e-4)
    assert bool(np.abs(np.log(not_divided * s ** 3 / base)).max() > 0.3) is matters
    assert "it has no effect with the default smoothing, and it does with a smoothing that has no adaptive metric (2 and 4)" in options()["spatial_scale"][1]


# -- what the text says of the algorithm, in the source ------------------------------------------------------------------------------

@needs_enbid
def test_the_first_box_is_larger_by_half_a_spacing_or_a_whole_one_without_the_correction_of_the_faces():
    tree = squeezed(source_of_enbid("tree.cpp"))
    assert "temp=0.5/(NumPart1*1.0-1.0);if(All.PartBoundary==0)temp=1.0/(NumPart1*1.0-1.0);" in tree
    assert "kbuf[j]=(x[j][1]-x[j][0])*temp;xbmax[j]=x[j][1]+kbuf[j];xbmin[j]=x[j][0]-kbuf[j];" in tree


@needs_enbid
def test_a_cut_halves_the_particles_with_the_extra_one_above_and_the_axis_is_the_one_of_lowest_entropy_of_masses_in_as_many_bins_as_particles():
    tree = squeezed(source_of_enbid("tree.cpp"))
    assert "jl=nfreep->count/2;jr=jl+1;kleft=*(lr+jl);kright=*(lr+jr);jl--;jr--;" in tree          # (floor of half the particles below the cut)
    assert "nfreepl->count=jl+1;nfreepr->count=nfreep->count-jl-1;" in tree
    assert "kcut=(kleft+kright)/2.0;" in tree
    assert "eno=nfreep->count;" in tree and "dx[j]=(xnfreep->x[j][1]-xnfreep->x[j][0])/eno;" in tree
    assert "rho[j][k]+=Part[i].Mass;" in tree and "rho[j][k]/=m_tot;e[j]-=rho[j][k]*log10(rho[j][k]);" in tree
    assert "smin=-log10(1.0/nfreep->count);" in tree and "if(e[j]<smin){smin=e[j];ks=j;}" in tree
    assert "ks=(snfreep->k0+1)%ND;" in tree                                                       # (the axes in turn, when the criterion is 0)


@needs_enbid
def test_the_faces_of_a_box_are_pulled_in_as_the_text_says():
    tree = squeezed(source_of_enbid("tree.cpp"))
    assert "if((All.PartBoundary>1)&&(nfreep->count>=All.PartBoundary))" in tree
    assert "temp=10*pow(NumPart1,1.0/ND);temp2=1.0*temp/5;temp3=2.0;" in tree
    assert "if((kmax[j]-kmin[j])/(xnfreep->x[j][1]-xnfreep->x[j][0])>1.0/NumPart1)" in tree
    assert "temp1=(kmax[j]-kmin[j])/(nfreep->count-1);" in tree
    assert "if(((xnfreep->x[j][1]-kmax[j])>(temp2*temp1))&&((kmin[j]-xnfreep->x[j][0])>(temp2*temp1))){xnfreep->x[j][1]=kmax[j]+temp3*temp1;xnfreep->x[j][0]=kmin[j]-temp3*temp1;}" in tree
    assert "if((xnfreep->x[j][1]-kmax[j])>(temp*temp1))xnfreep->x[j][1]=kmax[j]+temp3*temp1;" in tree
    assert "if(All.PartBoundary==1)" in tree                                                      # (the leaves only)
    assert "returnPart[list_kd[nodes1[th].lid]].Mass/temp;" in squeezed(source_of_enbid("tree_search.cpp"))     # (the estimate of a leaf: m / V)


@needs_enbid
def test_the_metric_is_the_mean_side_of_the_boxes_that_overlap_a_small_box_which_holds_the_volume_of_one_box():
    search = squeezed(source_of_enbid("tree_search.cpp"))
    assert "mp1=1;" in search and "while(msmooth<mp1)" in search
    assert "kvol*=(temp2-temp1)/(temp4-temp3);" in search                                         # (the part of a box that the small box holds)
    assert "searchcenter[k]+=((temp4-temp3));}msmooth+=kvol;vsmooth=vsmooth+1.0;" in search          # (its sides, added, and counted)
    assert "searchcenter[j]/=vsmooth;" in search
    sphere = function_of("ngb_search.cpp", "ngb_treedensity_sphere_metric", "ngb_treedensity_bruteforce")
    assert "ngb_calculate_metric(xyz,nodes1);for(j=0;j<ND;j++){metric[j]=1.0/searchcenter[j];}" in sphere


@needs_enbid
def test_the_density_is_the_sum_of_the_kernels_of_the_neighbours_over_the_volume_that_the_metric_gives_and_the_particle_is_counted_nearer():
    sphere = function_of("ngb_search.cpp", "ngb_treedensity_sphere_metric", "ngb_treedensity_bruteforce")
    assert "u=sqrt(pqStartA[i].r/pqHead->r);if(u<1){if((u==0)&&(All.KernelBiasCorrection==1))u=ND/(1.0+ND);" in sphere
    assert "rhoxyz+=wk*Part[pqStartA[i].p].Mass;" in sphere
    assert "temp=sqrt(pqHead->r);for(k=0,r=1.0,wk=1.0;k<ND;k++){r*=metric[k];wk*=temp;}temp=r/wk;rhoxyz*=temp;" in sphere
    assert "Density=ngb_treedensity_sphere_metric(xyz,nodes1,desngbB,pqxB,pqStartB,idoneB,imarkB)/All.hsv;" in squeezed(source_of_enbid("ngb_search.cpp"))
    begrun = squeezed(source_of_enbid("begrun.cpp"))
    assert "case3:f1=fep[nd1-1];break;" in begrun and "if(TypeOfKernel==3){Kernel[i]=f1*(1-KernelRad[i]*KernelRad[i]);}" in begrun
    assert "fep[]={0.75000113,0.63661975,0.59683102,0.60792705,0.66492015,0.77403670," in begrun       # (3D: 15/8 pi, 6D: 24/pi^3)
    assert "if(npart[j]<All.DesNumNgb)" in squeezed(source_of_enbid("density_nd.cpp"))


@needs_enbid
def test_the_volume_correction_searches_once_more_with_the_metric_of_the_extent_of_the_neighbours():
    sphere = function_of("ngb_search.cpp", "ngb_treedensity_sphere_metric", "ngb_treedensity_bruteforce")
    assert "b3=1;" in sphere and "if(b3<2)if(All.VolCorr==1)" in sphere and "b3++;" in sphere
    assert "temp1=(xmax[k]-xmin[k])*25.0/(All.DesNumNgb);" in sphere
    assert "if(((searchx[k][1]-xmax[k])>temp1)&&((xmin[k]-searchx[k][0])>temp1)){b2=1;}" in sphere
    assert "temp=(xmax[k]-xmin[k])*0.5;if(xmax[k]!=xmin[k]){metric[k]=1/temp;}" in sphere


@needs_enbid
def test_the_smoothings_and_the_options_of_the_table_are_those_of_enbid():
    density = squeezed(source_of_enbid("ngb_search.cpp"))
    for number, function in ((0, "ngb_treedensity_raw"), (1, "ngb_treedensity_fiestas"), (2, "ngb_treedensity_sphere_nometric"),
                             (3, "ngb_treedensity_sphere_metric"), (4, "ngb_treedensity_box_metric"), (5, "ngb_treedensity_box_metric")):
        assert f"case{number}:Density={function}(xyz,nodes1" in density
    assert "mp1=All.DesNumNgb*0.99;" in squeezed(source_of_enbid("tree_search.cpp"))            # (the box that holds ngb particle masses)
    assert "if(All.TypeOfSmoothing==5)" in density                                                 # (the adaptive metric of the product kernel)
    init = squeezed(source_of_enbid("init.cpp"))
    assert "if((All.TypeOfSmoothing!=2)and(All.TypeOfSmoothing!=3)){cout<<\"ForAnisotropicKernel=1,TypeOfSmoothingshouldbe2or3\"" in init
    tree = squeezed(source_of_enbid("tree.cpp"))
    assert "if(ev<ex){jmin=3;jmax=ND;}" in tree and "if(ksig[j]>=smax){smax=ksig[j];ks=j;}" in tree   # (cubic cells: the subspace, then the axis)
    kernels = source_of_enbid("begrun.cpp")
    for number, name in ((0, "Spline"), (1, "Top Hat"), (2, "Bi-weight"), (3, "Epanechikov"), (4, "CIC"), (5, "TSC")):
        assert re.search(rf"case {number}:f1=.*?//\s*{re.escape(name)}", kernels), name


def test_the_text_says_what_the_tests_of_the_source_check():
    """The statements of the text that the tests of the source above look for in the code: they are in the text, as the code has them."""
    tree, smoothing, table = subsection("The tree"), subsection("The smoothing"), options()
    for statement in ("by half of the mean spacing of the particles along that axis", "or by the whole spacing if `part_boundary` is 0",
                      "at the median of the particles of the box along that axis", "halfway between the two middle ones",
                      "the half above has one more when their number is odd", "in as many equal bins as the box holds particles",
                      "weighted by their masses", "which is the one of lowest Shannon entropy",
                      "$2 N^{1/d} s$", "$10 N^{1/d} s$", "brought to $2 s$ from them", "a fraction $1/N$ of its extent",
                      "the product of its sides, and a first estimate of its density, $m / V$"):
        assert statement in tree, statement
    for statement in ("the mean side $s_k$ of the boxes that are near it", "has the shape of the box of the particle, starts at 1.2 times it and is doubled until it holds one box of the tree in all, counting for each box the fraction of it that falls inside", "itself included",
                      "(64 by default; a set has to hold at least that many particles)", "The farthest neighbour has no weight, since $W(1) = 0$",
                      "at a distance $h\\,d / (d + 1)$", "more than $25\\,$ times their extent divided by `ngb`", "half the extent of the neighbours",
                      "the search is made once more", "$W(u) = f_d \\, (1 - u^2) \\quad (u < 1)$".replace("$", "")):
        assert statement in smoothing.replace("$$", "").replace("\n", " ").replace("  ", " ") or statement in smoothing, statement
    assert table["type_of_smoothing"][1].startswith("0: none (the estimate of the tree), 1: FiEstAS smoothing (the density of a box around the particle")
    assert "2: a spherical kernel in the coordinates as given, 3: the adaptive-metric spherical kernel described above, 4 and 5:" in table["type_of_smoothing"][1]
    assert table["type_of_kernel"][1] == "The profile of the kernel: 0 B-spline, 1 top hat, 2 bi-weight, 3 Epanechnikov, 4 cloud in cell, 5 triangular-shaped cloud."
    assert table["node_splitting_criterion"][1] == "1: the axis of lowest entropy, 0: the axes in turn."
    assert table["part_boundary"][1].endswith("(1: the leaves only, 0: none).")
    assert "Only with the smoothing 2 and 3." in table["anisotropy_kernel"][1]
