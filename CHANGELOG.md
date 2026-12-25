# Changelog

All notable changes to py-EnBiD-ananke are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and
the project follows [Semantic Versioning](https://semver.org/): since 1.0.0, a change that
breaks the interface is a new major version. Before it the major number was `0`, and a minor
version could change the interface (the sections say so when one did). A section is written
for every release when it is made; those of the versions before 1.0.0 were written afterwards,
from the release notes and the history. The package did not start with 0.2.0: it had been in development since March
2022, in pre-releases that are summarized at the bottom, under
[Before 0.2.0](#before-020).

## [Unreleased]

### Added

- A section of the README, "What's under the hood", on how the density that `enbid` returns is determined: the tree that cuts the
  space in a box for each particle, the smoothing over the neighbours with its two corrections, how much an estimate scatters, and the
  options with the defaults of the package. Tests check its values and its numbers against the package, and what it says of the
  estimates against the real EnBiD; what it says of the algorithm is pinned as the text says it, and not tested against the source.
- A figure of the tree of EnBiD in that section, on a toy set of particles in two dimensions: the first cut with its entropies, the
  boxes that the cuts of the lowest entropy and the cuts in turn make, and the first estimate of the density of each particle that the
  first of them gives, in shades. A script, `docs/make_tree_figures.py`, draws it from a port of the
  tree of EnBiD, and tests check that the densities of the port are those of the real EnBiD, in 3 and in 6 dimensions, and that the figure
  shows what the tree is.
- A figure of the smoothing in that section, which follows one particle of the same kind of toy set through it (how the box around it
  grows to give the metric, the kernel that follows, and the weights of its neighbours) and ends on the smoothed density of every
  particle, in the shades of the first estimates of the figure of the tree. A script, `docs/make_kernel_figures.py`, draws it from a
  port of the default smoothing of EnBiD, and tests check that the densities of the port are those of the real EnBiD, in 3 and in 6
  dimensions, with and without masses and with and without the two corrections, and that the figure shows what the smoothing makes of
  the particle and of the others.
- The package puts the addresses of the figures that its docstrings show on the commit of its sources, as it is imported: in the
  `:target:` of a figure, `https://raw.githubusercontent.com/athob/py-EnBiD-ananke/main/...` becomes the same address on the commit that
  versioneer gives (the one of the release for an installed package), so that `help` and the documentation show the figure that the
  version has, and not the one that `main` has later. It is on `main` where the commit is not known or would not show the sources (a tree
  with changes that are not committed). No docstring has such a figure yet, so nothing changes today; the text is changed in the
  memory of the process and not in the files, and only the docstrings of the functions, the classes, their methods and their properties,
  and of the modules, that are in the package. The rule of the commit and the pinning are in `_builtin_utils.py` of the package, which
  the translator of the README (`src/_readme_links.py`) loads by its path for the same rule, so that the two agree. Tests check them
  on fake modules and on the import of the package.
- The translator of the README (`src/_readme_links.py`) puts a link of the README to the page of a submodule (the address that `.gitmodules`
  gives, with its anchor if it has one) on the commit that the submodule is at, as it does for the links to the files of the repository:
  the page of PyPI and the documentation then show the sections that the submodule has at that commit. This repository has no link of the kind
  (the translator is the same in the three repositories, and the links are those of py-ananke to its two siblings), so nothing changes here.
  Tests check it on made-up submodules.

### Changed

- The README points to its images and to its own files (`LICENSE`, `CONTRIBUTING.md`, the `jupyter` folder and the like) by relative
  paths, and not by `raw.githubusercontent.com` and `blob/main` addresses: GitHub follows them inside of the repository, so that a
  branch, a tag or a pull request shows its own figures and files, where the addresses showed those of `main`. PyPI and Read the
  Docs show the README without the repository, so `setup.py` (the long description) and `docs/source/conf.py` (the home page,
  where the include of the README is replaced by the README) make the links absolute: `src/_readme_links.py` does it, and is the same
  in the three repositories of the suite. They are the addresses of the commit that the page is built from (the one that versioneer
  gives, which the sdist carries to the wheel), so that the page of a release keeps the figures and the files that the release has,
  whatever is done to `main` later; where the commit is not known or would not show the README (a tree with changes that are not
  committed, a copy of the files without the history of git) they are those of `main`, as the addresses of the README were. The
  long description has the text that it had, with these addresses. Tests check the translation, the commit, the links of the README, the
  long description and the hook of the documentation, which was not run with Sphinx.
- The images of the README have the class `dark-light` on the home page of the documentation, as the figures of the docstrings do: the
  theme gives a white background to an image without it in its dark mode, which shows around the rounded corners of the figures. The
  hook that puts the README in the home page adds it, with the attributes of MyST (`![...](...){.dark-light}`, an extension that the
  documentation enables already), to each image that does not have it. The long description of PyPI and the README on GitHub do not
  have it: it would show as text. Tests check it on every image of the home page and on none of the long description; Sphinx and MyST
  were not run here.
- What the package requires to run is in a file, `requirements.txt`, one package on each line with its bounds, and no more in a list of
  `setup.py`, which reads it (`read_requirements` in `src/_build_utils.py`, that refuses an option, a URL, an extra, a marker, a package that
  is there twice and a file without any requirement). The sdist holds the file (`MANIFEST.in`, and the check of the distributions asks for it),
  because the wheel is built from the sdist. The requirements are the same as they were, and so is the metadata of the package. Tests check the
  reader, the file, `setup.py`, the sdist and the README, which says the same bounds.
- The tests of the "What's under the hood" section of the README (`test_readme_under_the_hood.py`) no longer read the C++ source of
  EnBiD: what a backend does is not for the tests of this package. The seven tests that looked for the statements of the text on the
  tree and the estimate in the source (the first box, the cuts, the faces of the boxes, the metric, the sum of the kernels, the volume
  correction, the smoothings and the kernels) are removed. The sentences of the README are as they were, and the one test that pins them
  stays. The tests that run the real EnBiD and measure its estimates are kept.
- The same for the tests of the options that the documentation of `run_enbid` describes (`test_documented_options.py`): the two tests that
  looked for the median splitting and the spatial scale in the C++ source are removed, and the ones that run the real EnBiD are kept.

### Fixed

- The port of the tree of EnBiD, which draws the figure of the tree and is tested against the real EnBiD, takes the logarithm of the entropy
  from the C library, as EnBiD does, and not from numpy. On a processor with AVX512 numpy takes the logarithm of a single precision number
  from another library, which rounds some of them the other way, and the entropies then differ enough to change the axis of a cut: the
  test of the 6 dimensions with the cuts of the lowest entropy failed in 7 of the 8 jobs of the CI run of 22 December (a third of the
  logarithms one ulp higher reproduces it). A test changes the logarithm of numpy that way and checks that the tree does not change.
  The figures are as they were.
- The figure of the smoothing in the README is drawn the same on any version of numpy and any processor. The neighbours of a particle
  came in the order that `np.argpartition` gives, which depends on both, so that the elements of the figure were in another order and
  the test that compares the figure with its script failed in some of the runs of CI (the 3.8, 3.9, 3.12, 3.13 and 3.14 of the run
  of 22 December). They are now sorted by distance, and a test shuffles what numpy returns. The figure is as it was.
- The documentation of `run_enbid` and `enbid` now says what the options do. `median_splitting_on` splits at the median when it is 1,
  which is its default, and at the mean when it is 0, where it said the opposite and that it needed EnBiD compiled with
  `-DMEDIAN`. `spatial_scale` and `cubic_cells` work, and are described, where they were said to be not implemented yet: the first
  divides the three position coordinates by its value when there are velocities. `part_boundary` says what 0 and 1 do. `type_list_on`
  and `periodic_boundary_on` say that they have to stay 0, since a run stops if either is 1. `name` says that it is needed, where
  it said that it was optional: without it, `NotImplementedError` is raised. Tests check each statement against the real EnBiD
  (they run it, and no longer read its source).

## [1.0.1] - 2026-12-17

### Changed

- Read the Docs builds the documentation with the same Python (3.12) and the same locked
  tools as the docs job of CI, where it used Python 3.9 and tools that were not pinned, and a
  warning fails both builds. A test keeps the two builds the same.
- The test jobs of CI for Python 3.8 and 3.9 run on `ubuntu-24.04` instead of `ubuntu-22.04`,
  whose runner image GitHub retires in April 2027.
- The sdist and the wheel hold `COPYRIGHT` as well as `LICENSE`, and the check of the distributions
  in CI asks for both.

### Fixed

- `RELEASING.md` says that the TestPyPI and PyPI jobs do not wait for each other, where it
  said that PyPI comes after TestPyPI, and its examples use `1.0.0` instead of `0.3.4`.
- The CD workflow file ends with a newline, as the other files of the repository do.
- The Zenodo badge of the README is the stable one of the DOI of all versions, `10.5281/zenodo.13937082`, and a test
  keeps it so.

## [1.0.0] - 2026-11-02

The first stable release. The interface is stable from here on: Semantic Versioning applies, and a
change that breaks it will be a new major version.

What a user gets: Python 3.8 to 3.15, type hints that type checkers read (`py.typed`), EnBiD
downloaded, checked against its SHA-256 and built once when the package is built, and a `caching`
that no longer mistakes one input for another. The details follow, and so does the work on the
repository (tests, CI and CD, locked tools, documentation) that the release was prepared with.

### Added

- The package ships a `py.typed` marker ([PEP 561](https://peps.python.org/pep-0561/)), and the
  `Typing :: Typed` classifier says so: the type checkers of the people who use it read its type
  hints. A test checks that the wheel and the sdist hold the marker.
- The download of EnBiD is checked against its SHA-256, which the package knows (`ENBID_SHA256`):
  another file stops the installation with a message that gives both checksums, and is not built.
- Tests of how the package is built, with a toy EnBiD: how many times EnBiD is built by each of the
  ways of building the package, and what the sdist and the wheel hold.
- Development versions: a tag such as `v0.3.4.dev0` publishes to TestPyPI only, and the
  CD workflow now refuses a tag that is not a plain PEP 440 version.
- Project files: a contributing guide, a code of conduct, a security policy, issue
  forms and a pull request template, an editorconfig, a pre-commit configuration, a
  markdownlint configuration, and Dependabot for the GitHub Actions.
- `CITATION.cff`, with the py-ananke article as the preferred citation, the Zenodo
  record of this package, and EnBiD. The Zenodo record now points back to the article.
- Checks in CI: ruff, actionlint, a test coverage report in the job summary, a build
  and check of the sdist and the wheel, and a build of the documentation. CI also runs
  on pull requests, every week and on demand.
- A README that gives the installation requirements and says how to cite the package.
- The OpenSSF Best Practices badge, shown in the README. The entry is in progress: the passing
  level is not reached yet.
- The trove classifiers of PyPI name each supported Python version, 3.8 to 3.15.
- Python 3.15 is supported, and tested by CI.
- CodeQL code scanning of the Python source, and the OpenSSF Scorecard of the repository.
- Tests of the repository files (the DOIs and the license wording agree, the actions are pinned,
  the changelog has its format) and of the release script.
- Tests of every public function of the package, run against a stand-in for EnBiD: the GADGET
  files it writes and reads, the hash of the input, the parameter file and its keywords, the
  choice of the 3D or 6D executable, the caching, and `enbid` from end to end.
- Tests of the tools that build EnBiD when the package is installed (the check of the system,
  the download, the configuring of the Makefile, the build, the package data), without a
  network or a compiler, and of the version of a command.
- The test coverage is measured by branch too, without the footer of the modules of the package
  that no test can run, and it has a floor of 95%: the Python 3.12 run of CI fails under it.
- Tests of `enbid` with the real EnBiD, run when it is built (installing the package builds it):
  one finite density per particle, the same answer for the same input, no change when the data
  is moved as a whole, and a density that falls with the distance from the center of a cloud.
- The CD workflow can be run by hand: it builds the distributions and publishes nothing.
- A CI job that checks the type hints of the package and of the tools that build it with mypy, which `stable` waits for. A test checks that the annotations are valid on the oldest Python supported.
- Every function of the package and of the tools that build it has type hints, and a test checks it.
- Docstrings for the internals of the package and for the tools that build EnBiD, and tests that
  every function, class and method has one, with its parameters and its result documented.
- A releasing guide. The CD workflow checks that `CHANGELOG.md` has the dated section of a
  release before building anything, and creates the GitHub release from that section.

### Changed

- `write_for_enbid` writes its files inside a subfolder of `name`, named after the first
  16 hexadecimal characters of the SHA-256 digest of the input data.
- The source file headers say GPL v2.0 or later (GPL-2.0-or-later), as EnBiD's own
  copyright notice does.
- The tools the CI and CD workflows install are locked with hashes, in
  `.github/requirements/`: a tool cannot change under a run, and a release is built with
  tools whose hashes were checked.
- The `CI/CD` workflow is now two: `CI` and `CD`. `stable` is moved forward to a commit
  that passed CI by a fast-forward, the actions are pinned to commit SHAs, and the
  workflows only get the permissions they need.
- The CD workflow builds with Python 3.12 inside its container, Python 3.10 having reached
  its end of life.
- The home page of the documentation is the README, included, and no longer pages that copied
  parts of it (an installation page, and an introduction). The sentence of the introduction and the
  bounds of the dependencies are in the README now.
- The header of the documentation, and the title of its pages, say the name and the version of the
  project, without the word "documentation", which made the header long enough to cover its tabs.
- EnBiD is downloaded and built once, when the wheel is built, by a `build_py` command: it used to
  be each time `setup.py` was read, which is three times for a `pip install` and four for
  `python -m build`. Asking for the requirements or the metadata of the package no longer needs a
  compiler or a network, and the wheel holds the same files. Building needs setuptools 62.3 or later.
- The sdist no longer carries EnBiD, its sources or the Linux executables that were built with it,
  even when it is made in a tree that has built EnBiD: building downloads it.

### Fixed

- The documentation build warned about the documentation of `run_enbid`: the options of
  `type_of_smoothing` and `type_of_kernel` were an indented block that ended without a blank
  line. They are lists now.
- The documentation build gave an error for the example notebook, whose title was followed by a
  horizontal rule.
- The Read the Docs build, which the renamed example notebook had broken.
- The documentation gave numpy "before v2" and pandas "before v3", where the package accepts numpy
  before v3 and pandas before v4 (CI runs on numpy 2 and pandas 3), advised the repository over PyPI,
  and did not say what building the package needs. It now says what the README says, and a test
  checks the bounds and the versions of the tools against the code.
- Importing the package no longer prints a `SyntaxWarning` about invalid escape sequences on
  recent Pythons: two regular expressions are now raw strings. Nothing else about them changes.
- With `caching=True`, an input could be mistaken for another that has the same bytes, such as 10
  particles and 5 particles with 5 velocities: the hash of the input now includes the role, the
  type and the shape of each array. The folders of a cache made before this are not reused, and
  the runs are made again once.
- The package could not be imported when Python runs with `-OO`, which strips the docstrings: the
  documentation of `run_enbid` is completed with the default number of neighbours when the package
  is imported, and there was none to complete.
- The type hints of the keyword arguments of `run_enbid` and `enbid` said that each one is a
  dictionary: they are now `Any`, as they are. A few local names of `write_for_enbid` were renamed
  for the type checker (`points_arr`, like `mass_arr` and `vel_arr`): nothing changes for the user.
- Building the package from files that have no git information, such as an archive of a commit that no
  tag names or a copy of the files made without `.git` (what a Docker image is built from), failed for
  want of a date, and so did importing a package built from them. The date is that of now when
  versioneer has none, and the version `0+unknown`: releases, which have both, are not affected.

## [0.3.3] - 2026-08-10

### Added

- Support for the 6D implementation of EnBiD next to the 3D one: both executables
  (`Enbid.3d` and `Enbid.6d`) are built when the package is installed.
- The input masses can be used as weights.

### Changed

- The pipeline computes a mass density rather than a number density, and reads and
  writes GADGET formatted data instead of ASCII.
- `make clean` is run as part of building EnBiD at installation.

## [0.3.2] - 2026-04-14

### Added

- A `COPYRIGHT` file, and copyright notices in all the source files.
- `pyproject.toml`, which declares the build requirements.
- A GitHub Actions workflow that publishes to TestPyPI and PyPI, building the wheel in a
  manylinux container and repairing it with auditwheel. For release candidates it waits
  for the CI run of the tagged commit.

### Changed

- A wider range of dependency versions is accepted.

### Fixed

- The module name in the docstrings.

## [0.3.1] - 2025-06-28

### Added

- The installation stops with an error on Windows, which is not supported.
- Instructions to install from PyPI, in the README.

### Changed

- The setup no longer calls `ext_modules`, and the wheels are generated for a wider
  `manylinux` standard.

## [0.3.0] - 2025-06-05

### Changed

- **Breaking:** the module has a new name, `enbid_ananke`, in lower case to comply with
  [PEP 8](https://peps.python.org/pep-0008/): imports have to be updated.
- The build was reworked to work with versioneer, in particular for building tarballs.

## [0.2.1] - 2025-05-28

### Added

- Caching: EnBiD can "checkpoint" its run, reusing the output of a previous run of the
  same input, which is recognized by a hash of the data.
- Python 3.12 and 3.13 are supported.

## [0.2.0.post2] - 2024-10-16

### Changed

- The Zenodo metadata (`.zenodo.json`).

## [0.2.0.post1] - 2024-10-16

### Changed

- The Zenodo metadata (`.zenodo.json`).

## [0.2.0.post0] - 2024-10-16

### Changed

- The README.

## [0.2.0] - 2024-10-15

### Added

- The documentation, built with Sphinx and hosted on Read the Docs.
- A check that the system has what building EnBiD needs, before it is attempted.

### Changed

- The version is now derived from the git tags by versioneer.

## Before 0.2.0

py-EnBiD-ananke was in development long before 0.2.0: the repository dates from March
2022, and the versions below are pre-releases, tagged while the package was taking shape
and not documented as they were made. What follows is a rough history, put together
afterwards from the commit history: the dates are those of the tagged commits, and the
descriptions are far from exhaustive. By December 2022 the work was already organized
around the `develop`, `main` and `stable` branches, as it still is.

### Alpha versions, 2022-2023

- `v0.0.0-alpha`, 2022-06-02: the first implementation of the wrapper, with an example
  notebook.
- `v0.0.1-alpha`, 2022-12-14: `pathlib` in place of `os`, the constants in a module of
  their own, an `ngb` argument added to the `enbid` function and tidier dependencies in
  `setup.py` (all from June 2022), then updates to the README and the metadata.
- `v0.0.2-alpha`, 2023-02-15: docstrings, a fix of the package installation, and a
  warning against a potential cause of a C++ segmentation fault.
- `v0.0.3-alpha`, 2023-03-21: attempts at fixing an issue with `/dev/tty`.
- `v0.1.0-alpha`, 2023-04-07, and `v0.1.1-alpha`, 2023-04-12: a change of name, and the
  repository URL that goes with it.
- `v0.1.2-alpha`, 2023-07-02: a choice of the type of kernel, and more control over the
  parameters in EnBiD's parameter file.

### Beta versions, 2023-2024

- `v0.1.2-beta`, 2023-08-25: a more accurate requirement on the Python version, and the
  move to beta versioning.
- `v0.1.2-beta2`, 2023-08-29: the first GitHub Actions workflow, with the unsupported
  Python versions removed from it.
- `v0.1.3-beta`, 2023-11-23: a `utils.py` module, an improved parameter file template and
  documentation, a fix for data that is not centered, flake8 linting in the workflow, a
  `CONSTANTS` singleton so that some constants can be changed on the fly, a verbose
  option that controls the output of the subprocess, and the first tests.
- `v0.2.0-beta`, 2024-08-16, and `v0.2.0-beta2`, 2024-08-21: the first Sphinx
  documentation, on Read the Docs.
- `v0.2.0b3`, 2024-09-01: versioneer added.

Nothing was tagged between `v0.1.3-beta` (November 2023) and `v0.2.0-beta` (August 2024),
but the work went on: the commits of those months pin the versions of the dependencies,
use `setuptools` in place of `distutils`, reorganize the metadata, the constants and the
utilities, revise the way the particles are centered on the most clustered structure in
the data, and start the caching work, which was released in 0.2.1.

[Unreleased]: https://github.com/athob/py-EnBiD-ananke/compare/v1.0.1...develop
[1.0.1]: https://github.com/athob/py-EnBiD-ananke/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/athob/py-EnBiD-ananke/compare/v0.3.3...v1.0.0
[0.3.3]: https://github.com/athob/py-EnBiD-ananke/compare/v0.3.2...v0.3.3
[0.3.2]: https://github.com/athob/py-EnBiD-ananke/compare/v0.3.1...v0.3.2
[0.3.1]: https://github.com/athob/py-EnBiD-ananke/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/athob/py-EnBiD-ananke/compare/v0.2.1...v0.3.0
[0.2.1]: https://github.com/athob/py-EnBiD-ananke/compare/v0.2.0.post2...v0.2.1
[0.2.0.post2]: https://github.com/athob/py-EnBiD-ananke/compare/v0.2.0.post1...v0.2.0.post2
[0.2.0.post1]: https://github.com/athob/py-EnBiD-ananke/compare/v0.2.0.post0...v0.2.0.post1
[0.2.0.post0]: https://github.com/athob/py-EnBiD-ananke/compare/v0.2.0...v0.2.0.post0
[0.2.0]: https://github.com/athob/py-EnBiD-ananke/compare/v0.1.3-beta...v0.2.0
