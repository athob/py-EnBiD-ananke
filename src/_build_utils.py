#!/usr/bin/env python
#
# Author: Adrien CR Thob
# Copyright (C) 2022  Adrien CR Thob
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
Contains the EnBiD module building utility tools. Credit to
https://github.com/GalacticDynamics-Oxford/Agama/blob/master/setup.py.
"""
import hashlib
import platform
import pathlib
import shutil
import sys
import re
import fileinput
import subprocess
import urllib.request
from typing import Any, ClassVar, Dict, List, Optional, Tuple, Union
from distutils.errors import CompileError
from setuptools.command.build_ext import build_ext
from setuptools.command.build_py import build_py
from setuptools import Command
from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

from ._builtin_utils import get_version_of_command
from ._constants import *
from . import versioneer

__all__ = ['read_requirements', 'make_package_data', 'make_cmdclass']

if platform.system() == "Windows":
    raise OSError(f"Windows compatibility is not currently supported by {NAME}. We apologize for the inconvenience.")

ROOT_DIR = pathlib.Path(__file__).parent.parent
MIN_GPP_VERSION = Version("8.5")  # TODO can probably test with a lesser version
MIN_MAKE_VERSION = Version("3.82")


# force printing to the terminal even if stdout was redirected
def say(text: str) -> None:
    """
    Write a text, followed by a space, to the standard output and, if that is
    redirected, to the terminal too.

    Parameters
    ----------
    text : str
        What to write.
    """
    text += ' '
    sys.stdout.write(text)
    sys.stdout.flush()
    if not sys.stdout.isatty():
        # output was redirected, but we still try to send the message to the terminal
        try:
            if pathlib.Path('/dev/tty').exists():
                with open('/dev/tty', 'w') as out:
                    out.write(text)
                    out.flush()
        except (OSError, PermissionError):
            # /dev/tty may not exist or may not be writable!
            pass


def verify_system_dependencies() -> None:
    """
    Check that the system has what building EnBiD needs: tar, GNU make (at
    least MIN_MAKE_VERSION) and the C++ compiler g++ (at least MIN_GPP_VERSION).

    Raises
    ------
    OSError
        Saying which of them is missing, or too old.
    """
    try:
        Version(get_version_of_command("tar"))
    except FileNotFoundError:
        raise OSError("Your system does not have tar installed. Please install tar before proceeding")
    try:
        make_version = Version(get_version_of_command("make"))
    except FileNotFoundError:
        raise OSError("Your system does not have the utility gnumake installed. Please install one before proceeding")
    if make_version < MIN_MAKE_VERSION:
        raise OSError(f"Your system has gnumake v{make_version} installed, but {NAME} requires v{MIN_MAKE_VERSION}")
    try:
        gpp_version = Version(get_version_of_command("g++"))
    except FileNotFoundError:
        raise OSError("Your system does not have a C++ compiler installed. Please install one before proceeding")
    if gpp_version < MIN_GPP_VERSION:
        raise OSError(f"Your system has g++ v{gpp_version} installed, but {NAME} requires v{MIN_GPP_VERSION}")


def sha256_of(path: pathlib.Path) -> str:
    """
    Give the SHA-256 of a file.

    Parameters
    ----------
    path : pathlib.Path
        The file.

    Returns
    -------
    digest : str
        The digest, in hexadecimal.
    """
    hasher = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            hasher.update(chunk)
    return hasher.hexdigest()


def download_enbid(enbid_dir: pathlib.Path) -> None:
    """
    Download EnBiD and unpack it, replacing what was in its folder.

    The tarball is downloaded from ENBID_URL next to the folder, checked
    against ENBID_SHA256, unpacked with tar, and deleted.

    Parameters
    ----------
    enbid_dir : pathlib.Path
        Where EnBiD is to be: the tarball has to unpack to a folder of that name.

    Raises
    ------
    CompileError
        If nothing was downloaded, or the tarball is not the file that
        ENBID_SHA256 is the SHA-256 of (it is deleted, and not unpacked), or it
        did not unpack to ``enbid_dir``.
    urllib.error.URLError
        If the download itself failed: it is not turned into a CompileError.
    """
    say("\nDownloading Enbid")
    if enbid_dir.is_dir():
        shutil.rmtree(enbid_dir)
    tarfile = enbid_dir.with_suffix('.tar.gz')
    try:
        urllib.request.urlretrieve(ENBID_URL, filename=tarfile)
        if tarfile.is_file():
            digest = sha256_of(tarfile)
            if digest != ENBID_SHA256:
                tarfile.unlink()
                raise RuntimeError(f"The file downloaded from {ENBID_URL} has the SHA-256 {digest}, and this version "
                                   f"of the package is made for the one that has {ENBID_SHA256}")
            say("\nUnpacking Enbid")
            subprocess.call(['tar', 'xzvf', tarfile, '-C', tarfile.parent],
                            stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
            tarfile.unlink()
            if not enbid_dir.is_dir():
                raise RuntimeError("Error unpacking Enbid")
        else:
            raise RuntimeError("Cannot find downloaded file")
    except RuntimeError as e:
        raise CompileError(str(e) + "\nError downloading Enbid, aborting...\n")


def configure_enbid(enbid_dir: pathlib.Path, enbid_exec: pathlib.Path = CONSTANTS.enbid3d) -> None:
    """
    Edit the Makefile of EnBiD, in place, to build the executable of one dimension.

    The line of warning flags is commented out, the line of options of the
    dimension of ``enbid_exec`` is the only one of the options lines left
    uncommented (``-DDIM3`` for a 3D executable, ``-DDIM6`` for a 6D one), and
    the name of the executable becomes that of ``enbid_exec``. Doing it again
    for the other dimension, on the same Makefile, switches it over.

    Parameters
    ----------
    enbid_dir : pathlib.Path
        The folder of EnBiD, which has its Makefile in ``src``.
    enbid_exec : pathlib.Path, optional
        The executable to build: its suffix gives the dimension, and its name the
        name the built executable gets. Default to the 3D one.
    """
    makefile = enbid_dir / 'src' / 'Makefile'
    for line in fileinput.input(makefile, inplace=True):
        if bool(re.match(r".*OPT1.*=", line)):  # catch line with warning flag to comment it
            line = re.sub(r'.*OPT1', '#OPT1', line)
        if bool(re.match(r".*OPT2.*=", line)):  # catch lines with dimension flags and keep the right uncommented while commenting the others
            line = re.sub(r'.*OPT2', '{}OPT2'.format('' if re.match(rf".*-DDIM{re.findall(r'.(.*)d', enbid_exec.suffix)}", line) else '#'), line)
        if bool(re.match(r"EXEC\s*=", line)):  # catch line that defines the executable name to modify it accordingly
            line = re.sub(re.split(r"EXEC\s*=", line)[1].strip(), enbid_exec.name, line)
        print(line, end='')


def make_enbid(enbid_dir: pathlib.Path, enbid_exec: pathlib.Path = CONSTANTS.enbid3d) -> None:
    """
    Run make in the folder of EnBiD, then make clean, with their output in a log.

    The log is ``log/Enbid3d-make.log`` or ``log/Enbid6d-make.log``, in the root
    of the repository, which must have a ``log`` folder.

    Parameters
    ----------
    enbid_dir : pathlib.Path
        The folder of EnBiD, configured for ``enbid_exec`` (see configure_enbid).
    enbid_exec : pathlib.Path, optional
        The executable that is built. Default to the 3D one.

    Raises
    ------
    CompileError
        If the executable is not there afterwards, or if make clean, which runs
        last, exits with an error.
    """
    with (ROOT_DIR / LOG_DIR / f'Enbid{enbid_exec.suffix.replace(".","")}-make.log').open('w') as f:
        result = subprocess.call("make", cwd=enbid_dir / 'src', stdout=f, stderr=f)
        result = subprocess.call(["make", "clean"], cwd=enbid_dir / 'src', stdout=f, stderr=f)
    if result != 0 or not (enbid_dir / enbid_exec.name).is_file():
        raise CompileError(f"Enbid compilation failed (check {pathlib.Path('.', LOG_DIR, 'Enbid-make.log')})")


def compile_enbid(enbid_dir: Union[str, pathlib.Path], enbid_exec: pathlib.Path = CONSTANTS.enbid3d) -> None:
    """
    Build the executable of one dimension: make the folder of the logs if there
    is none, configure the Makefile (see configure_enbid), and run make (see
    make_enbid).

    Parameters
    ----------
    enbid_dir : pathlib.Path or str
        The folder of EnBiD.
    enbid_exec : pathlib.Path, optional
        The executable to build. Default to the 3D one.

    Raises
    ------
    CompileError
        If the build failed.
    """
    enbid_dir = pathlib.Path(enbid_dir).resolve()
    say(f"\nCompiling Enbid{enbid_exec.suffix.replace('.','')}")
    (ROOT_DIR / LOG_DIR).mkdir(parents=True, exist_ok=True)
    say("\n\tConfiguring")
    configure_enbid(enbid_dir, enbid_exec=enbid_exec)
    say("\n\tRunning make")
    make_enbid(enbid_dir, enbid_exec=enbid_exec)
    say("\n")


def download_and_compile_enbid() -> None:
    """
    Download EnBiD into the package, and build its 3D and then its 6D executable.

    Raises
    ------
    CompileError
        If the download or a build failed.
    """
    enbid_dir = ROOT_DIR / SRC_DIR / NAME / CONSTANTS.enbid2
    download_enbid(enbid_dir)
    compile_enbid(enbid_dir, enbid_exec = CONSTANTS.enbid3d)
    compile_enbid(enbid_dir, enbid_exec = CONSTANTS.enbid6d)


def read_requirements(path: Union[str, pathlib.Path]) -> List[str]:
    """
    Read the requirements of the package from a file that has one on each line.

    A line is the name of a package with its bounds (``numpy>=1.22,<3``); what follows a ``#`` is a comment, and a blank line is nothing. It
    is not the whole of what pip reads in a requirements file: an option (``-r``, ``-e``), a URL, an extra or a marker is refused, as is a
    package that is there twice and a file without any requirement, so that a line that this function would not keep as it is does not go
    unnoticed.

    Parameters
    ----------
    path : str or path
        The file.

    Returns
    -------
    list of str
        The requirements, as they are written, in the order of the file.

    Raises
    ------
    ValueError
        If a line is not a requirement of the kind that is described above, if a package is there twice or if there is no requirement.
    """
    requirements: List[str] = []
    names = set()
    for number, line in enumerate(pathlib.Path(path).read_text(encoding='utf-8').splitlines(), start=1):
        text = line.split('#', 1)[0].strip()
        if not text:
            continue
        try:
            requirement = Requirement(text)
        except InvalidRequirement as error:
            raise ValueError(f"{path}, line {number}: {text!r} is not the name of a package with its bounds ({error})") from error
        if requirement.url or requirement.marker or requirement.extras:
            raise ValueError(f"{path}, line {number}: {text!r} has a URL, an extra or a marker, which this file does not take")
        name = canonicalize_name(requirement.name)
        if name in names:
            raise ValueError(f"{path}, line {number}: {requirement.name} is there twice")
        names.add(name)
        requirements.append(text)
    if not requirements:
        raise ValueError(f"{path} has no requirement")
    return requirements


def make_package_data() -> Dict[str, List[str]]:
    """
    Give what the package ships, as patterns: the marker of its type hints
    (py.typed), the folder of EnBiD, with its executables, and the licenses.

    Setuptools reads the patterns when it collects the files of the package
    (the build_py command, see make_cmdclass), which is after EnBiD is built,
    and not when setup.py is read: they are not a list of the files that are
    there now. The ``**`` that matches folders at any depth needs setuptools
    62.3 or later.

    Returns
    -------
    package_data : dict
        The name of the package, with the patterns of the files to ship with it,
        relative to it.
    """
    return {NAME: ["py.typed", f"{CONSTANTS.enbid2}/**/*", "__license__/**/*"]}


def make_cmdclass() -> Dict[str, Any]:
    """
    Give the commands of setup.py: those of versioneer, with a build_py that
    builds EnBiD before it collects the files of the package, and a build_ext
    and a test command that do nothing more than the standard ones, or nothing.

    Returns
    -------
    cmdclass : dict
        The commands, by name.
    """
    class _build_py(build_py):
        """The build_py command, which collects the files of the package, with EnBiD built just before: its executables are among those files."""
        def run(self) -> None:
            """Check the system, build EnBiD, and collect the files of the package."""
            verify_system_dependencies()
            download_and_compile_enbid()
            build_py.run(self)

    # Custom build step that manually creates the makefile and then calls 'make' to create the shared library
    class _build_ext(build_ext):
        """The build_ext command, which only runs for the extension modules a package declares, and this one declares none: EnBiD is built by _build_py."""
        def run(self) -> None:
            """Run build_ext."""
            build_ext.run(self)
            # try:
            #     say("\nTesting if Enbid is available...")
            #     enbid_exists = bool(subprocess.call('Enbid'))
            #     say("Done\n")
            # except (PermissionError, OSError):
            #     say("Absent\n")
            #     enbid_exists = False
            enbid_exists = False  # TODO
            if not enbid_exists:
                # EnBiD is built by _build_py, above, and not here
                pass

    # TODO
    class _test(Command):
        """A test command, which is not implemented yet and does nothing."""
        description = 'run tests'
        user_options: ClassVar[List[Tuple[str, Optional[str], str]]] = []

        def initialize_options(self) -> None:
            """There is nothing to initialize."""

        def finalize_options(self) -> None:
            """There is nothing to finalize."""

        def run(self) -> None:
            """Do nothing."""
    
    return versioneer.get_cmdclass({'build_py': _build_py, 'build_ext': _build_ext, 'test': _test})
