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
enbid_ananke
============

Provides a set of utilities to run the kernel density estimator EnBiD
(`Sharma & Steinmetz 2011 <http://ascl.net/1109.012>`).

How to use
----------

enbid_ananke comes with the function enbid, please refer to its documentation
for further help.
"""
from typing import Any, IO, Optional, Union
from numpy.typing import ArrayLike, NDArray
import pathlib
import hashlib
import struct
import numpy as np
import pandas as pd
from sklearn import neighbors as nghb

from . import _builtin_utils, _version
from .__metadata__ import *
from ._constants import *
from ._templates import *
from ._defaults import *
from .utils import execute

__all__ = ['enbid']


def __make_path_of_name(name : Optional[Union[str, pathlib.Path]] = None) -> pathlib.Path:
    """
        Generate the folders structure representing a given name as a path,
        or generate a temporary one.

        Call signature::

            path = __make_path_of_name(name=None)
        
        Parameters
        ----------
        name : string
            Path representing a folders structure. Default to None.
        
        Returns
        ----------
        path : pathlib.Path
            Path corresponding to given name, or to new temporary one.
    """
    if name is None:
        raise NotImplementedError("name is None")  # TODO https://pypi.org/project/temppathlib/
    else:
        path = pathlib.Path(name)
        path.mkdir(parents=True, exist_ok=True)
    return path


def __compute_input_hash(points: NDArray,
                         velocities: Optional[NDArray] = None,
                         mass: Optional[NDArray] = None) -> str:
    """
    Compute the SHA-256 hex digest of the input data.

    The digest identifies a unique (points, velocities, mass) triple and
    is used to name a per-input subfolder so that different inputs no
    longer overwrite each other's files.

    Parameters
    ----------
    points : ndarray
        Particle positions, shape (N, 3).
    velocities : ndarray, optional
        Particle velocities, shape (N, 3).
    mass : ndarray, optional
        Particle masses, shape (N,).

    Returns
    -------
    digest : str
        Hexadecimal SHA-256 digest of the input arrays, each with its role,
        its type and its shape: the bytes alone would be the same for
        10 particles and for 5 particles with 5 velocities.
    """
    hasher = hashlib.sha256()
    for role, array in (("points", points), ("velocities", velocities), ("mass", mass)):
        if array is not None:
            hasher.update(f"{role}|{array.dtype.str}|{array.shape}|".encode("ascii"))
            hasher.update(array.tobytes())
    return hasher.hexdigest()


def write_gadget_file(filename: pathlib.Path, pos: NDArray, mass: NDArray, vel: Optional[NDArray] = None,
                      boxsize: float = 0.0, time: float = 0.0, redshift: float = 0.0,
                      omega0: float = 0.0, omegalambda: float = 0.0, hubble: float = 0.7,
                      particle_type: int = 1) -> None:
    """
    Write a GADGET-1 format snapshot file to serve as input for EnBiD (3D or 6D).

    Parameters
    ----------
    filename : pathlib.Path
        Output file path.
    pos : ndarray, shape (N, 3)
        Particle positions (float32).
    mass : ndarray, shape (N,)
        Particle masses (float32).
    vel : ndarray, shape (N, 3), optional
        Particle velocities. If None, zero velocities are written.
    boxsize : float, optional
        Size of periodic box.
    time, redshift, omega0, omegalambda, hubble : float, optional
        Cosmological parameters (ignored by EnBiD but part of header).
    particle_type : int, optional
        Particle type index (0-5).
    """
    N = pos.shape[0]
    if mass.shape[0] != N:
        raise ValueError("pos and mass must have same number of particles")

    # Ensure correct data types
    pos = np.asarray(pos, dtype=np.float32)
    mass = np.asarray(mass, dtype=np.float32)
    # vel = np.zeros((N, 3), dtype=np.float32)      # dummy velocities
    if vel is None:
        vel = np.zeros((N, 3), dtype=np.float32)      # dummy velocities
    else:
        vel = np.asarray(vel, dtype=np.float32)
        if vel.shape[0] != N or vel.shape[1] != 3:
            raise ValueError("vel must have shape (N, 3)")
    ids = np.arange(1, N+1, dtype=np.int32)       # dummy IDs (1-based)

    # Build header (256 bytes)
    npart = np.zeros(6, dtype=np.int32)
    npart[particle_type] = N
    massarr = np.zeros(6, dtype=np.float64)
    nall = npart.copy()

    # Build header without padding first, then pad to 256 bytes
    header_data = struct.pack(
        '<6i6d2d2i6i2i4d3i',
        npart[0], npart[1], npart[2], npart[3], npart[4], npart[5],
        massarr[0], massarr[1], massarr[2], massarr[3], massarr[4], massarr[5],
        time, redshift,
        0, 0,                              # flag_sfr, flag_feedback
        nall[0], nall[1], nall[2], nall[3], nall[4], nall[5],
        0, 1,                              # flag_cooling, num_files
        boxsize, omega0, omegalambda, hubble,
        0, 0, 1                            # flag_id, flag_dim, flag_density
    )
    # Pad to exactly 256 bytes
    padding_len = 256 - len(header_data)
    if padding_len < 0:
        raise RuntimeError("Header exceeds 256 bytes")
    header_data += b'\x00' * padding_len

    def write_record(f: IO[bytes], data: bytes) -> None:
        f.write(struct.pack('<i', len(data)))
        f.write(data)
        f.write(struct.pack('<i', len(data)))

    with open(filename, 'wb') as f:
        write_record(f, header_data)
        write_record(f, pos.ravel().tobytes())
        write_record(f, vel.ravel().tobytes())
        write_record(f, ids.tobytes())
        write_record(f, mass.ravel().tobytes())


def write_for_enbid(points: ArrayLike, 
                    velocities: Optional[ArrayLike] = None,
                    mass: Optional[ArrayLike] = None,
                    name: Optional[Union[str, pathlib.Path]] = None,
                    caching: bool = False) -> pathlib.Path:
    """
        Writes the input files for EnBiD from 3D positions (and optional
        3D velocities). If velocities are given, the combined input represents
        6D phase-space data. The position frame is automatically centred on
        the most clustered structure to improve numerical stability;
        velocities are left unchanged.

        Files are written inside a subfolder of ``name`` whose name is the
        first ``HASH_PREFIX_LEN`` hex characters of the SHA-256 digest of the
        input data. A companion ``.hash`` file is written alongside the input
        file and is used by the caching logic to detect whether the input
        has changed since the last run.

        Call signature::

            path = write_for_enbid(points, velocities=None, mass=None,
                                   name=None, caching=False)

        Parameters
        ----------
        points : array_like
            Contains 3D coordinates of the input particles, must be of shape
            (N,3) for any given N integer.

        velocities : array_like, optional
            Particle velocities, shape (N, 3). If provided, EnBiD will run in 6D
            phase-space mode.

        mass : array_like, optional
            Contains the mass of each particle. Must be a 1D array of length N.
            If provided, a GADGET binary input file is written and EnBiD will
            compute mass-weighted densities. If None (default), an ASCII file
            is written and unit masses are assumed.

        name : string, optional
            Root folder inside which the per-input subfolder is created.
            Default to None.

        caching : bool, optional
            If True, the input file and its companion ``.hash`` file are only
            rewritten when the freshly computed digest does not match the
            stored one. Default to False.

        Returns
        ----------
        path : pathlib.Path
            Path of the per-input subfolder where EnBiD input files are
            located.
    """
    points_arr: NDArray = np.asarray(points)
    mass_arr: Optional[NDArray] = np.asarray(mass) if mass is not None else None
    vel_arr: Optional[NDArray] = np.asarray(velocities) if velocities is not None else None
    # Validate shapes
    if vel_arr is not None:
        assert points_arr.ndim == 2 and points_arr.shape[-1] == 3, 'Points must be (N,3)'
        assert vel_arr.ndim == 2 and vel_arr.shape[-1] == 3, 'Velocities must be (N,3)'
        assert vel_arr.shape[0] == points_arr.shape[0], 'Points and velocities must have same N'
    else:
        assert points_arr.ndim == 2 and points_arr.shape[-1] == 3, 'Points must be (N,3)'
    if mass_arr is not None:
        assert mass_arr.ndim == 1 and mass_arr.shape[0] == points_arr.shape[0], 'Mass array length mismatch'
    # Compute hash including mass and/or velocities if present and derive the subfolder
    inputhash: str = __compute_input_hash(points_arr, vel_arr, mass_arr)
    hash_short: str = inputhash[:HASH_PREFIX_LEN]
    root_path: pathlib.Path = __make_path_of_name(name)
    path: pathlib.Path = __make_path_of_name(root_path / hash_short)
    enbid_inputfile: pathlib.Path = path / DEFAULT_FOR_PARAMFILE[TTAGS.fname]
    enbid_inputhashfile: pathlib.Path = enbid_inputfile.with_suffix(f".{HASH_EXT}")
    inputhash_bytes: bytes = bytes(inputhash, HASH_ENCODING)
    # Check if we need to write the file
    if ((enbid_inputhashfile.read_bytes() != inputhash_bytes # proceed if hashes don't match,
         if (enbid_inputfile.exists() and              # only if enbid_inputfile exists,
             enbid_inputhashfile.exists())             # and enbid_inputhashfile exists,
         else True)                                    # otherwise proceed if both don't exist
        if caching else True):                         # -> proceed anyway if caching is False
        coordinates: NDArray
        if points_arr.shape[0]:
            # center frame on most clustered structure using NN distances
            NN = nghb.NearestNeighbors(n_neighbors=2)
            NN.fit(points_arr)
            NN_distances: NDArray = NN.kneighbors(points_arr)[0][:,1]
            most_clustered_structure: NDArray = points_arr[NN_distances < np.median(NN_distances)]
            most_clustered_structure_center: NDArray = np.average(most_clustered_structure, axis=0)
            coordinates = points_arr - most_clustered_structure_center
        else:
            coordinates = points_arr

        if mass_arr is None:
            # ASCII format: write positions (and velocities if present)
            if vel_arr is not None:
                # 6 columns
                combined = np.column_stack((coordinates, vel_arr))
                np.savetxt(enbid_inputfile, combined, delimiter=' ')
            else:
                np.savetxt(enbid_inputfile, coordinates, delimiter=' ')
        else:
            # GADGET binary format
            write_gadget_file(enbid_inputfile, coordinates, mass_arr,
                              vel=vel_arr if vel_arr is not None else None)

        enbid_inputhashfile.write_bytes(inputhash_bytes)
    
    return path


def run_enbid(points: ArrayLike,
              velocities: Optional[ArrayLike] = None, mass: Optional[ArrayLike] = None,
              name: Optional[Union[str, pathlib.Path]] = None, ngb: int = DEFAULT_NGB,
              verbose: bool = True, caching: bool = False, **kwargs: Any) -> pathlib.Path:
    """
        Run the EnBiD kernel density estimator on the supplied particle data.
        The appropriate pre-compiled EnBiD binary (3D or 6D) is selected
        automatically based on whether ``velocities`` are provided.

        Call signature::

            path = run_enbid(points, velocities=None, mass=None,
                             name=None, ngb=64, verbose=True,
                             caching=False, **kwargs)
        
        Parameters
        ----------
        points : array_like
            Contains 3D coordinates of the input particles, must be of shape
            (N,3) for any given N integer.

        velocities : array_like, optional
            Particle velocities, shape (N, 3). If provided, EnBiD runs in 6D mode.

        mass : array_like, optional
            Contains the mass of each particle. Must be a 1D array of length N.
            If provided, a GADGET binary input file is written and EnBiD will
            compute mass-weighted densities. If None (default), an ASCII file
            is written and unit masses are assumed.

        name : string
            Folder in which the files of the run are written: the input
            files, in a subfolder named after the data, the parameter file
            and the output of EnBiD. It is needed: without it (None, which
            is the default of the signature) ``NotImplementedError`` is
            raised, as a temporary folder is not implemented yet.

        ngb : int, optional
            Number of neighbouring particles EnBiD should consider in the
            smoothing for the density estimation. Default to {DEFAULT_NGB}.

        verbose : bool, optional
            Verbose boolean flag to allow EnBiD to print what it's doing to
            stdout. Default to True.

        caching : bool, optional
            If True, the input data is hashed and compared to a cached hash.
            If the data (points, velocities, masses) are unchanged, the
            existing parameter file and density estimates are reused.
            Default to False.
        
        spatial_scale : float, optional
            Global scaling between the coordinates, applied before the tree
            is built: with velocities, if spatial_scale is strictly positive,
            the three position coordinates are divided by spatial_scale and
            the velocities are left as they are (with positions only, it has
            no effect); if it is 0, every coordinate is divided by its
            standard deviation, relative to the largest of them. The
            densities that come back are those of the coordinates as given.
            Default to 1 (no scaling).
        
        part_boundary : int, optional
            Minimum number of particles which a node must contain to have a
            boundary correction applied to its surfaces during tree generation.
            Optimum choice should be the larger of 7 or d+1, where d is the
            dimensionality of the space considered. With 1 the correction is
            applied to the leaf nodes only, and with 0 it is not applied.
            Default to 7.
        
        node_splitting_criterion : int (0, 1), optional
            Flag to allow for the node splitting to always split in priority
            the dimension with lowest Shannon entropy. If set to 0, the
            criteria splits each dimension alternately. Default to 1.
        
        cubic_cells : int (0, 1), optional
            Flag to make the node splitting choose the position or the
            velocity subspace, rather than a single dimension, and then split
            the axis of that subspace along which the particles of the node
            are the most spread, which gives cubic cells in each of them. The
            smoothing lengths are then the same along the three position
            axes, and along the three velocity axes. Default to 0.
        
        median_splitting_on : int (0, 1), optional
            Flag to make the cell splitting happen at the median of the
            particles of the node, which halves their number, when building
            the tree. If set to 0, the splitting happens instead at the mean,
            which is faster to build, and the two sides can hold very
            different numbers of particles. In both cases the cut is made
            halfway between the two particles on either side of that
            position. Default to 1.
        
        type_of_smoothing : int (0, 1, 2, 3, 4, 5), optional
            Type of smoothing used:

            - 0: None
            - 1: FiEstAS
            - 2: Normal isotropic spherical kernel
            - 3: Adaptive metric spherical kernel
            - 4: Normal isotropic product form kernel
            - 5: Adaptive metric product form kernel

            Default to 3.
        
        vol_corr : int (0, 1), optional
            Flag to enable a correction that avoid underestimating density
            when the smoothing box extends outside the boundary. Default to 1.
        
        type_of_kernel : int (0, 1, 2, 3, 4, 5), optional
            Type of the kernel profile used:

            - 0: B-spline
            - 1: Top hat
            - 2: Bi-weight (1-x^2)^2
            - 3: Epanechikov
            - 4: Cloud in cell
            - 5: Triangular shaped cloud

            Default to 3.
        
        kernel_bias_correction : int (0, 1), optional
            Flag to enable corrections that displace central data points when
            computing densities, and reduce bias caused by irregularly
            distributed data. Default to 1.
        
        anisotropy_kernel : int (0, 1), optional
            Flag to enable the use of anisotropic kernels which can have both
            shear and rotation. Kerels become then rotated ellipsoids in the
            density computation. With it on, type_of_smoothing should be either
            2 or 3. Default to 0.
        
        anisotropy : float, optional
            Minimum allowable minor to major axis ratio of the kernel smoothing
            lengths for computational management. Default to 0.
        
        ngb_a : int, optional
            Number of neighbouring particles EnBiD should consider when
            computing the anisotropic kernel. Default to ngb.
        
        type_list_on : int (0, 1), optional
            Flag to extend the number of particle types on which EnBiD can
            run independent density estimations from the default 6 types of
            GADGET formated data, with a file that lists the number of
            particles of each type, which this package does not write: it
            has to stay 0, and a run stops if it is set to 1. Default to 0.
        
        periodic_boundary_on : int (0, 1), optional
            Flag to allow periodic boundary conditions, which the executables
            of EnBiD that this package builds do not support: it has to stay
            0, and a run stops if it is set to 1. Default to 0.
        
        Returns
        ----------
        path : pathlib.Path
            Path of folder where EnBiD output files are located.
    """
    # Determine ICFormat based on whether mass is provided
    ic_format = 1 if mass is not None else 0
    kwargs[TTAGS.ic_format] = ic_format
    # Determine dimension tag for output file suffix
    dim_tag = 'd6' if velocities is not None else 'd3'
    kwargs[TTAGS.snapshot_filebase] = f"_{dim_tag}n{ngb}"
    # Write input files
    path = write_for_enbid(points, velocities=velocities, mass=mass, name=name, caching=caching)
    kwargs[TTAGS.des_num_ngb] = ngb
    kwargs[TTAGS.des_num_ngb_a] = kwargs.pop('ngb_a', ngb)
    paramfile_text: str = ENBID_PARAMFILE_TEMPLATE.substitute(DEFAULT_FOR_PARAMFILE, **kwargs)
    paramfile: pathlib.Path = path / CONSTANTS.enbid_paramfile
    usedvalfile: pathlib.Path = path / CONSTANTS.usedvalues
    if ((paramfile.read_text() != paramfile_text # proceed if paramfile_text is not in paramfile,
         if (paramfile.exists() and              # only if paramfile exist,
             usedvalfile.exists())               # and usedvalfile exists,
         else True)                              # otherwise proceed if both don't exist
        if caching else True):                   # -> proceed anyway if caching is False
        paramfile.write_text(paramfile_text)
        # Choose the right executable
        enbid_exec = CONSTANTS.enbid6d if velocities is not None else CONSTANTS.enbid3d
        execute([enbid_exec, CONSTANTS.enbid_paramfile], verbose=verbose, cwd=path)
    return path

if run_enbid.__doc__ is not None:   # it is None when Python runs with -OO
    run_enbid.__doc__ = run_enbid.__doc__.format(DEFAULT_NGB=DEFAULT_NGB)


def read_enbid_binary(filename: pathlib.Path) -> NDArray:
    """
    Read a binary EnBiD density file (GADGET-style output).

    The file contains a 256-byte header followed by a block of
    single-precision floats (density for each particle).
    Each record is preceded and followed by a 4-byte integer
    indicating the block size (Fortran unformatted).

    Parameters
    ----------
    filename : pathlib.Path
        Path to the .est file.

    Returns
    -------
    density : ndarray
        Array of density values (float32).
    """
    with open(filename, 'rb') as f:
        # Read and skip header block
        blklen_data = f.read(4)
        if len(blklen_data) != 4:
            raise IOError("Failed to read block size for header")
        blklen = struct.unpack('<i', blklen_data)[0]
        if blklen != 256:
            raise ValueError(f"Expected header size 256, got {blklen}")
        f.read(256)  # header
        f.read(4)    # trailing block size

        # Read density block
        blklen_data = f.read(4)
        if len(blklen_data) != 4:
            raise IOError("Failed to read block size for density")
        blklen = struct.unpack('<i', blklen_data)[0]
        n_floats = blklen // 4
        density_bytes = f.read(blklen)
        density = np.frombuffer(density_bytes, dtype=np.float32, count=n_floats)
    return density


def return_enbid(name: Optional[Union[str, pathlib.Path]] = None) -> NDArray:
    """
        Read EnBiD output file and returns the associated kernel density
        estimates after running the EnBiD estimator.

        Automatically detects whether the output is ASCII or binary
        based on the ICFormat used in the run.

        Call signature::

            rho = return_enbid(name=None)
        
        Parameters
        ----------
        name : string
            Name of folder where EnBiD saved its output files. Default to None.
        
        Returns
        ----------
        rho : array_like
            Array representing the kernel density estimates output by EnBiD
    """
    path: pathlib.Path = __make_path_of_name(name)
    usedvals = pd.read_table(path / CONSTANTS.usedvalues, header=None, sep=r"\s+",
                             index_col=0).T.reset_index(drop=True).to_dict('records')[0]
    output_file = path / f"{DEFAULT_FOR_PARAMFILE[TTAGS.fname]}{usedvals[SNAPSHOT_FILEBASE]}.{ENBID_OUT_EXT}"

    # Check ICFormat used in this run
    ic_format = int(usedvals.get('ICFormat', 0))
    if ic_format == 1:
        # Binary GADGET output
        rho = read_enbid_binary(output_file)
    else:
        # ASCII output (default)
        rho = np.loadtxt(output_file)
    return rho


def enbid(points: ArrayLike,
          velocities: Optional[ArrayLike] = None,
          mass: Optional[ArrayLike] = None,
          **kwargs: Any) -> NDArray:
    """
        Returns kernel density estimates for a set of particles.

        If only 3D positions are given, the result is a 3D spatial density.
        If 3D velocities are also provided, the estimate becomes a 6D
        phase-space density.  When a `mass` array is given, the densities are
        mass-weighted (mass density); otherwise they are number densities.

        Call signature::

            rho = enbid(points, velocities=None, mass=None, name=None, **kwargs)
        
        Parameters
        ----------
        points : array_like
            Contains 3D coordinates of the input particles, must be of shape
            (N,3) for any given N integer.

        velocities : array_like, optional
            Particle velocities, shape (N, 3). If provided, EnBiD runs in 6D
            phase-space mode.

        mass : array_like, optional
            Contains the mass of each particle. Must be a 1D array of length N.
            If provided, a GADGET binary input file is written and EnBiD will
            compute mass-weighted densities (i.e., mass density). If None (default),
            an ASCII file is written and unit masses are assumed (number density).

        name : string
            Folder where to save the input/output files for the EnBiD
            estimator. It is needed: without it (None, which is the default
            of the signature) ``NotImplementedError`` is raised, as a
            temporary folder is not implemented yet.
        
        caching : bool, optional
            Only to be used with a given folder under argument name. If True,
            check if EnBiD had already been used to produce the kernel density
            estimates. If it hasn't, compute the estimates, otherwise, load
            the existing data that had previously been cached. Default to
            False.
        
        **kwargs : dict
            Refer to function run_enbid documentation for additional keyword
            arguments.
        
        Returns
        ----------
        rho : array_like
            Array of density values.  Units: mass density if `mass` is given,
            number density otherwise.
    """
    # points = args[0]
    name = kwargs.pop('name', None)
    caching = False if name is None else kwargs.pop('caching', False)
    return return_enbid(run_enbid(points, velocities=velocities, mass=mass, name=name, caching=caching, **kwargs))


# the addresses of the figures that the docstrings show are on the commit of these sources (none yet, but for a docstring that comes to have one)
_builtin_utils.pin_package_docstrings(__name__, __url__, _version.get_versions())


if __name__ == '__main__':
    raise NotImplementedError()
