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
Module utilities using built-in implementation
"""
import os
import sys
from importlib.abc import Loader
from importlib.machinery import ModuleSpec
from types import FunctionType, ModuleType
from typing import Any, Dict, Generator, IO, Iterable, Optional, Sequence, Set, Union, cast
import subprocess
import importlib.util
import re
import urllib.parse

__all__ = ['Singleton', 'execute', 'get_version_of_command', 'import_source_file', 'RAW_HOST', 'BRANCH', 'ref_of_versions', 'pin_raw_targets',
           'pin_docstrings', 'pin_package_docstrings']

_StrPath = Union[str, "os.PathLike[str]"]   # quoted: os.PathLike cannot be subscripted before Python 3.9


class Singleton(type):
    """
    Singleton metaclass.
    Credit https://stackoverflow.com/q/6760685
    """
    _instances: Dict[type, Any] = {}
    def __call__(cls, *args: Any, **kwargs: Any) -> Any:
        """
        Return the one instance of the class, creating it on the first call.

        Parameters
        ----------
        *args, **kwargs
            Passed to the class on the first call, when the instance is created; ignored afterwards.

        Returns
        -------
        instance
            The instance of the class.
        """
        if cls not in cls._instances:
            cls._instances[cls] = super(Singleton, cls).__call__(*args, **kwargs)
        return cls._instances[cls]


def _execute_generator(args: Sequence[_StrPath], **kwargs: Any) -> Generator[str, None, None]:
    """
    Run a command, and give its output line by line as it prints it, errors included.

    Parameters
    ----------
    args : sequence of str or path
        The command and its arguments, which are not run through a shell.
    **kwargs
        Passed to subprocess.Popen (for instance ``cwd``).

    Yields
    ------
    line : str
        The lines the command writes to its output and its error stream, in the order it writes them.

    Raises
    ------
    subprocess.CalledProcessError
        After the last line, if the command exited with an error.
    """
    popen = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, **kwargs)
    stdout = cast(IO[str], popen.stdout)   # a pipe was asked for above: it is there
    for stdout_line in iter(stdout.readline, ""):
        yield stdout_line 
    stdout.close()
    return_code = popen.wait()
    if return_code:
        raise subprocess.CalledProcessError(return_code, args)


def execute(args: Sequence[_StrPath], verbose: bool = True, **kwargs: Any) -> None:
    """
    Run the command described by args, and use
    verbose kwarg to redirect output/error stream
    to python output stream.
    Credit https://stackoverflow.com/a/4417735

    Parameters
    ----------
    args : sequence of str or path
        The command and its arguments, which are not run through a shell.
    verbose : bool, optional
        Whether to print the output of the command, errors included, as it
        comes. Default to True.
    **kwargs
        Passed to subprocess.Popen (for instance ``cwd``).

    Raises
    ------
    subprocess.CalledProcessError
        If the command exited with an error, once its output was read.
    FileNotFoundError
        If the command does not exist.
    """
    for path in _execute_generator(args, **kwargs):
        print(path, end="") if verbose else None


def get_version_of_command(cmd: str) -> str:
    """
    Give the version a command reports with ``--version``.

    Parameters
    ----------
    cmd : str
        The command, which has to be on the PATH.

    Returns
    -------
    version : str
        The first of the dotted numbers in what the command prints, such as
        ``"4.3"`` for ``GNU Make 4.3``.

    Raises
    ------
    FileNotFoundError
        If the command does not exist.
    subprocess.CalledProcessError
        If the command exited with an error.
    IndexError
        If what the command prints has no dotted number.
    """
    return re.findall(r"((?:[0-9]+\.)+[0-9]+)",
                      str(subprocess.check_output([cmd, '--version'])))[0]


def import_source_file(module_name: str, file_path: _StrPath) -> ModuleType:
    """
    Import a Python source file as a module of the given name.

    The module is registered in ``sys.modules``, and the file is read on every
    call, whatever was imported under that name before.

    Parameters
    ----------
    module_name : str
        The name the module is given.
    file_path : str or path
        The source file.

    Returns
    -------
    module : types.ModuleType
        The module.

    Raises
    ------
    FileNotFoundError
        If the file does not exist.
    """
    # based on https://docs.python.org/3/library/importlib.html#importing-a-source-file-directly
    # (the spec and its loader are None for a file that is not Python source: that fails here as it always did)
    spec = cast(ModuleSpec, importlib.util.spec_from_file_location(module_name, file_path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    cast(Loader, spec.loader).exec_module(module)
    return module


# -- the commit that the sources are at, and the addresses of the figures that the docstrings show ------------------------------------------
# (this block is the same in the three repositories of the suite, and uses the standard library only: src/_readme_links.py loads this file
# by its path when setup.py runs, before the dependencies of the package are there)

RAW_HOST = "https://raw.githubusercontent.com"
BRANCH = "main"

_REVISION = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


def ref_of_versions(versions: Dict[str, Any]) -> str:
    """
    Where the absolute addresses of the files of the repository are: the commit that the sources are at, or the default branch if it is not known.

    A link to a commit never changes, so that what a release shows (the page of PyPI, the documentation, a docstring) keeps the figures and
    the files that the release has. The commit is not used where it would not lead to what the sources show: a tree with changes that are
    not committed (``dirty``), and sources without the history of git where versioneer has no commit (an archive that git did not fill, a
    copy of the files). An sdist carries its commit in the ``_version.py`` that versioneer writes there, so that the wheel that is built
    from it has the same one.

    Parameters
    ----------
    versions : dict
        The versions that versioneer gives (``full-revisionid`` and ``dirty`` are read).

    Returns
    -------
    str
        The full hash of the commit, or ``main``.
    """
    revision = versions.get('full-revisionid')
    return BRANCH if versions.get('dirty') or not isinstance(revision, str) or not _REVISION.fullmatch(revision) else revision


def pin_raw_targets(text: Optional[str], url: str, ref: str) -> Optional[str]:
    """
    Put the address of a figure of a docstring on a commit: ``main`` becomes ``ref`` in its raw address.

    Only the line ``:target:`` of a figure that has the raw address of a file of the repository ``url`` on the branch ``main`` is changed,
    and only its ``main``: an address that is not one of the files of this repository, or that is somewhere else than in the target of a
    figure, is left as it is, and so is a text that has already been given a commit.

    Parameters
    ----------
    text : str or None
        The docstring (``None`` where Python was run without the docstrings, with ``-OO``).
    url : str
        The address of the repository on GitHub.
    ref : str
        The commit (or the branch, or the tag) that the addresses are put on.

    Returns
    -------
    str or None
        The text with its addresses changed.
    """
    if text is None or ref == BRANCH:
        return text
    owner_and_name = urllib.parse.urlsplit(url).path.strip('/')
    pattern = re.compile(rf"^([ \t]*:target:[ \t]+{re.escape(RAW_HOST)}/{re.escape(owner_and_name)}/){re.escape(BRANCH)}/", flags=re.MULTILINE)
    return pattern.sub(lambda match: f"{match.group(1)}{ref}/", text)


def _pin_object(obj: Any, module_name: str, url: str, ref: str, seen: Set[int]) -> None:
    """
    Put on a commit the addresses of the docstring of an object of a module, and of what it holds (:func:`pin_docstrings`).

    The object is a function or a class that the module defines, with the members of the class, or a static method, a class method or a
    property of such a class (the accessors of the property too). Any other object is left as it is.

    Parameters
    ----------
    obj : object
        The object.
    module_name : str
        The name of the module: an object that is not defined there is left as it is.
    url : str
        The address of the repository on GitHub.
    ref : str
        The commit that the addresses are put on.
    seen : set of int
        The identity of the objects that are done, which are not done again.
    """
    if isinstance(obj, (staticmethod, classmethod)):
        obj = obj.__func__
    if id(obj) in seen:
        return
    if isinstance(obj, property):
        seen.add(id(obj))
        for accessor in (obj.fget, obj.fset, obj.fdel):
            if accessor is not None:
                _pin_object(accessor, module_name, url, ref, seen)
        pinned = pin_raw_targets(obj.__doc__, url, ref)
        if pinned != obj.__doc__:
            obj.__doc__ = pinned
        return
    if not isinstance(obj, (type, FunctionType)) or getattr(obj, '__module__', None) != module_name:
        return
    seen.add(id(obj))
    pinned = pin_raw_targets(obj.__doc__, url, ref)
    if pinned != obj.__doc__:
        obj.__doc__ = pinned
    if isinstance(obj, type):
        for member in list(vars(obj).values()):
            _pin_object(member, module_name, url, ref, seen)


def pin_docstrings(modules: Iterable[ModuleType], url: str, ref: str) -> None:
    """
    Put on a commit the addresses of the figures that the docstrings of some modules show (:func:`pin_raw_targets`).

    The docstring of each module, and those of the functions and of the classes that it defines, with those of the methods, the static and
    class methods and the properties of the classes, are changed in place. What a module imports from another is not its to change, and
    neither are the objects that are not of these kinds (a class that is a function of ``functools``, a descriptor of the package): the
    docstring of such an object is as its source has it.

    Parameters
    ----------
    modules : iterable of module
        The modules.
    url : str
        The address of the repository on GitHub.
    ref : str
        The commit that the addresses are put on.
    """
    seen: Set[int] = set()
    for module in modules:
        pinned = pin_raw_targets(module.__doc__, url, ref)
        if pinned != module.__doc__:
            module.__doc__ = pinned
        for member in list(vars(module).values()):
            _pin_object(member, module.__name__, url, ref, seen)


def pin_package_docstrings(package: str, url: str, versions: Dict[str, Any]) -> None:
    """
    Put the addresses of the figures that the docstrings of a package show on the commit of its sources, as the package is imported.

    The modules of the package that are imported at that moment are those that are changed (:func:`pin_docstrings`), on the commit that
    ``versions`` gives (:func:`ref_of_versions`): nothing is changed where it is the default branch, which the sources already have.

    Parameters
    ----------
    package : str
        The name of the package.
    url : str
        The address of the repository on GitHub.
    versions : dict
        The versions that versioneer gives.
    """
    ref = ref_of_versions(versions)
    if ref != BRANCH:
        pin_docstrings([module for name, module in list(sys.modules.items()) if module is not None and (name == package or name.startswith(f"{package}."))], url, ref)


if __name__ == '__main__':
    raise NotImplementedError()
