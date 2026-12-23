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
Tests of the license files that .github/scripts/check_dist.py asks of the sdist and of the wheel: the headers of the
files say that LICENSE and COPYRIGHT are at the root of the source tree, so the sdist holds both, and so does the
.dist-info folder of the wheel, at its root or in its licenses/ folder (where setuptools 77 and later put them).
They build nothing: the archives are made in a temporary directory.
"""
import importlib.util
import pathlib
import tarfile
import zipfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("check_dist", ROOT / ".github" / "scripts" / "check_dist.py")
check_dist = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_dist)


def make_sdist(directory, leave_out=()):
    path = directory / "enbid_ananke-1.0.0.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        for name in check_dist.SDIST_REQUIRED:
            if name not in leave_out:
                member = tarfile.TarInfo(f"enbid_ananke-1.0.0/{name}")
                archive.addfile(member)
    return path


def make_wheel(directory, license_folder="", leave_out=()):
    path = directory / "enbid_ananke-1.0.0-py3-none-any.whl"
    with zipfile.ZipFile(path, "w") as archive:
        for name in check_dist.WHEEL_REQUIRED:
            info = zipfile.ZipInfo(name)
            info.external_attr = 0o755 << 16
            archive.writestr(info, "x")
        for name in ("LICENSE", "COPYRIGHT"):
            if name not in leave_out:
                archive.writestr(f"enbid_ananke-1.0.0.dist-info/{license_folder}{name}", "x")
    return path


@pytest.mark.parametrize("name", ["LICENSE", "COPYRIGHT", "requirements.txt"])
def test_the_script_asks_the_sdist_for_the_license_the_copyright_and_the_requirements(tmp_path, name):
    assert check_dist.check_sdist(make_sdist(tmp_path)) == []
    problems = check_dist.check_sdist(make_sdist(tmp_path, leave_out=(name,)))
    assert len(problems) == 1 and f"missing {name}" in problems[0]


@pytest.mark.parametrize("license_folder", ["", "licenses/"])
def test_the_script_accepts_the_license_files_of_the_wheel_where_setuptools_puts_them(tmp_path, license_folder):
    assert check_dist.check_wheel(make_wheel(tmp_path, license_folder)) == []


@pytest.mark.parametrize("name", ["LICENSE", "COPYRIGHT"])
def test_the_script_asks_the_wheel_for_the_license_and_the_copyright_in_its_dist_info_folder(tmp_path, name):
    problems = check_dist.check_wheel(make_wheel(tmp_path, leave_out=(name,)))
    assert len(problems) == 1 and f"missing {name} in its .dist-info folder" in problems[0]


def test_a_file_of_that_name_outside_of_the_dist_info_folder_does_not_count(tmp_path):
    path = make_wheel(tmp_path, leave_out=("COPYRIGHT",))
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr("enbid_ananke/COPYRIGHT", "x")
    assert any("missing COPYRIGHT" in problem for problem in check_dist.check_wheel(path))


if __name__ == '__main__':
    pass
