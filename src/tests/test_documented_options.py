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
Tests that what the documentation of ``run_enbid`` says of its options is what EnBiD does: the options that it says do not work
stop the run, the ones that it says work do, and the scaling and the splitting positions are those that it says, which the tests
check with the real EnBiD (they are run when the executables are built, and skipped otherwise) and in its source, which the build
leaves next to the executables.
"""
import re
import subprocess
import textwrap

import numpy as np
import pytest

from ..enbid_ananke import enbid, run_enbid, CONSTANTS
from .utils import in_tmp_wd

built = CONSTANTS.enbid3d.is_file() and CONSTANTS.enbid6d.is_file()
needs_enbid = pytest.mark.skipif(not built, reason="EnBiD is not built (installing the package builds it)")
needs_docstrings = pytest.mark.skipif(run_enbid.__doc__ is None, reason="Python runs with -OO: there are no docstrings")


def source_of_enbid(name):
    """The text of a file of the C++ source of EnBiD, which is next to the executables once they are built."""
    return (CONSTANTS.enbid3d.parent / "src" / name).read_text(encoding="latin-1")


def documentation_of(option):
    """The paragraph of the documentation of ``run_enbid`` that describes an option, on one line."""
    text = textwrap.dedent(run_enbid.__doc__)
    match = re.search(rf"^{option} : .*?(?=^\S[^\n]* : |^Returns)", text, flags=re.MULTILINE | re.DOTALL)
    assert match, option
    return " ".join(match.group(0).split())


def cloud(n, seed, dimensions=3):
    return np.random.default_rng(seed).normal(size=(n, dimensions))


# -- what the documentation says ---------------------------------------------------------------------------------------------------

@needs_docstrings
def test_the_documentation_no_longer_says_that_something_is_a_todo_of_the_package():
    assert "TODO" not in run_enbid.__doc__ and "TODO" not in enbid.__doc__


@needs_docstrings
def test_the_documentation_of_the_name_says_that_it_is_needed_and_what_happens_without_it():
    for function in (run_enbid, enbid):
        text = " ".join(function.__doc__.split())
        assert "It is needed" in text and "NotImplementedError" in text and "(None, which is the default of the signature)" in text
    with pytest.raises(NotImplementedError):
        enbid(cloud(10, 0), verbose=False)


@needs_docstrings
def test_the_documentation_says_that_the_splitting_is_at_the_median_by_default_and_at_the_mean_if_the_option_is_0():
    text = documentation_of("median_splitting_on")
    assert "happen at the median" in text and "If set to 0, the splitting happens instead at the mean" in text
    assert "Default to 1" in text and "-DMEDIAN" not in text and "happen at the mean" not in text


@needs_docstrings
def test_the_documentation_of_the_options_that_do_not_work_says_that_they_have_to_stay_0_and_a_run_stops_if_they_do_not():
    for option in ("type_list_on", "periodic_boundary_on"):
        text = documentation_of(option)
        assert "has to stay 0, and a run stops if it is set to 1" in text and "Default to 0" in text


@needs_docstrings
def test_the_documentation_of_the_spatial_scale_and_of_the_cubic_cells_says_that_they_work():
    scale, cubic = documentation_of("spatial_scale"), documentation_of("cubic_cells")
    assert "the three position coordinates are divided by spatial_scale" in scale and "no effect" in scale and "Default to 1" in scale
    assert "cubic cells" in cubic and "the same along the three position axes" in cubic and "Default to 0" in cubic


# -- what EnBiD does ---------------------------------------------------------------------------------------------------------------

@needs_enbid
def test_the_median_splitting_sorts_the_particles_of_the_node_and_cuts_between_the_middle_ones_and_the_mean_one_cuts_around_the_mean():
    source = source_of_enbid("tree.cpp")
    start = source.index("if(All.MedianSplittingOn==1)")
    middle = source.index("else", start)
    by_median, by_mean = source[start:middle], source[middle:source.index("//------", middle)]
    assert "sort2(nfreep->count,lr,li)" in by_median and "jl=nfreep->count/2" in by_median and "kmean" not in by_median
    assert "<= kmean[k]" in by_mean and "sort2" not in by_mean
    assert "kcut=(kleft+kright)/2.0" in source
    assert 'strcpy(tag[nt],"MedianSplittingOn");' in source_of_enbid("begrun.cpp")


@needs_enbid
@in_tmp_wd
def test_the_two_ways_to_split_give_different_densities_of_the_same_data():
    points = cloud(1500, 1)
    median = enbid(points, name="median", verbose=False, ngb=16, median_splitting_on=1)
    mean = enbid(points, name="mean", verbose=False, ngb=16, median_splitting_on=0)
    assert np.isfinite(median).all() and np.isfinite(mean).all()
    assert not np.allclose(median, mean, rtol=1e-3)


@needs_enbid
def test_the_source_divides_the_three_position_coordinates_by_the_spatial_scale_when_it_is_positive_and_the_6d_only():
    init = source_of_enbid("init.cpp")
    assert "if(All.SpatialScale>0)" in init and "if(ND==6)" in init
    assert re.search(r"if\(ND==6\)\s*\{\s*for\(j=0;j<3;j\+\+\)\s*All\.hs\[j\]=All\.SpatialScale;", init)
    assert "P[i].Pos[j]=P[i].Pos[j]/All.hs[j];" in init
    assert "All.hs[j]=All.hs[j]/h2;" in init          # (0: the spread of each coordinate, relative to the largest)
    assert "Density= ngb_treedensity_sphere_nometric(xyz, nodes1,desngbB,pqxB,pqStartB,idoneB,imarkB)/All.hsv;" in source_of_enbid("ngb_search.cpp")


@needs_enbid
@in_tmp_wd
def test_with_velocities_the_positions_divided_by_the_spatial_scale_give_the_densities_of_the_positions_as_given():
    """Scaling the positions by s and telling EnBiD to divide them by s gives the same data as it sees, so the density per unit of
    the scaled positions is the one of the others divided by s cubed: the scale matters for a smoothing that has no adaptive metric."""
    positions, velocities, s = cloud(600, 3), cloud(600, 4), 4.0
    options = dict(verbose=False, ngb=16, type_of_smoothing=2)
    base = enbid(positions, velocities=velocities, name="base", **options)
    divided = enbid(s * positions, velocities=velocities, name="divided", spatial_scale=s, **options)
    not_divided = enbid(s * positions, velocities=velocities, name="not_divided", spatial_scale=1, **options)
    np.testing.assert_allclose(divided * s ** 3, base, rtol=1e-4)
    assert np.abs(np.log(not_divided * s ** 3 / base)).max() > 0.3


@needs_enbid
@in_tmp_wd
def test_without_velocities_the_spatial_scale_changes_nothing():
    points = cloud(600, 5)
    options = dict(verbose=False, ngb=16, type_of_smoothing=2)
    np.testing.assert_allclose(enbid(points, name="one", **options), enbid(points, name="four", spatial_scale=4, **options), rtol=1e-6)


@needs_enbid
@in_tmp_wd
@pytest.mark.parametrize("velocities", [False, True])
def test_the_cubic_cells_work_in_3d_and_in_6d_and_give_other_densities_than_the_other_cells(velocities):
    points, speeds = cloud(800, 6), (cloud(800, 7) if velocities else None)
    general = enbid(points, velocities=speeds, name="general", verbose=False, ngb=16)
    cubic = enbid(points, velocities=speeds, name="cubic", verbose=False, ngb=16, cubic_cells=1)
    assert np.isfinite(cubic).all() and (cubic > 0).mean() > 0.99
    assert not np.allclose(cubic, general, rtol=1e-3)


@needs_enbid
@in_tmp_wd
@pytest.mark.parametrize("option, message", [("periodic_boundary_on", "Set parameter PeriodicBoundaryOn to 0"), ("type_list_on", "typelist")])
def test_a_run_with_periodic_boundaries_or_a_type_list_stops_with_an_error(option, message, capfd):
    with pytest.raises(subprocess.CalledProcessError):
        run_enbid(cloud(200, 8), name="stops", verbose=True, ngb=16, **{option: 1})
    assert message in capfd.readouterr().out
