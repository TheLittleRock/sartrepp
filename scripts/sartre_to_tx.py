#!/usr/bin/env python3
"""
sartre_to_tx.py
===============
Convert Sartre 2 ROOT output (`sartre_tree`) into the STAR `TX` ASCII format
used by STARlight, STARsim (GEANT3), and the STAR Run 17 embedding pipeline.

Why this script exists
----------------------
Our C++ Sartre driver (`simulation/sartre_pp_jpsi.cxx`) saves simulated
exclusive J/psi -> e+e- events into a ROOT TTree called `sartre_tree` with
59 branches. STAR's detector simulator (`STARsim` / `StarSim.kumac`) reads
generated particles via `USER/INPUT TX <file.tx>`, which expects the plain-text
STAR `TX` format (documented in `materials/TX_MC_format.pdf`), identical in
structure to STARlight's `slight.out` / `slight.tx` output.

Memory & performance design
---------------------------
- Uses `uproot.iterate()` to stream the ROOT file in fixed-size chunks
  (default: 50,000 events per chunk) so even multi-gigabyte ROOT files with
  millions of events use only a few tens of megabytes of RAM.
- Reads ONLY the 6–8 electron/positron branches needed for conversion (ignoring
  the remaining ~51 branches in `sartre_tree`).
- Formats and writes each chunk using buffered I/O (4 MiB buffer), achieving
  high throughput (~100k+ events/s) in pure, readable Python.

Supported TX line layout (per event)
------------------------------------
    EVENT:  <event_id> <n_tracks> <n_vertices>
    VERTEX: <x> <y> <z> <t> <vertex_id> <process> <parent_track> <n_daughters>
    TRACK:  <ge_pid> <px> <py> <pz> <col5> <col6> <stop_vertex> <eg_pid>
    TRACK:  <ge_pid> <px> <py> <pz> <col5> <col6> <stop_vertex> <eg_pid>

Format modes (`--format-mode`)
------------------------------
- "tx" (default, strict `TX_MC_format.pdf` specification):
    * col5 (`track_id`)     = 1, 2  (unique track index within each event)
    * col6 (`start_vertex`) = 1, 1  (matches `vertex_id = 1` on VERTEX line)
- "starlight" (byte-for-byte convention of STARlight's `eventfilewriter.cpp`):
    * col5 = <event_id>  (STARlight historically writes event_id here)
    * col6 = 0, 1        (STARlight historically writes 0-based track index)

Both modes are accepted by `STARsim` (`USER/INPUT TX`), `starlight_selector.py`,
`StarlightViewer.cc`, and `AsciiToTree_2body.C`.

Example usage
-------------
Convert with Michal's central acceptance pre-filter (|eta_e| < 1.0) and verify:
    python scripts/sartre_to_tx.py data/sartre_bSat_HMPZ_100k.root \\
        -o data/sartre_bSat_HMPZ_eta1.tx --eta-max 1.0 --verify

Convert all events (no eta cut) in STARlight-legacy column convention:
    python scripts/sartre_to_tx.py data/sartre_bSat_HMPZ_100k.root \\
        -o data/sartre_bSat_HMPZ_all.tx --no-eta-cut --format-mode starlight
"""

from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np
import uproot

# ==============================================================================
# Physics & Format Constants
# ==============================================================================
# GEANT3 particle IDs used by STARsim (`ge_pid` column in TRACK lines)
GEANT_ID_POSITRON = 2   # e+
GEANT_ID_ELECTRON = 3   # e-

# Standard PDG Monte Carlo particle IDs (`eg_pid` column in TRACK lines)
PDG_ID_POSITRON = -11   # e+
PDG_ID_ELECTRON = 11    # e-

# Physical masses in GeV/c^2 (PDG 2024) used for invariant-mass verification
MASS_ELECTRON_GEV = 0.00051099895
MASS_JPSI_GEV = 3.0969

# Default TTree name produced by `simulation/sartre_pp_jpsi.cxx`
DEFAULT_TREE_NAME = "sartre_tree"


# ==============================================================================
# Helper Functions
# ==============================================================================
def compute_eta(px: float, py: float, pz: float) -> float:
    """Compute pseudorapidity eta = asinh(pz / pT) from 3-momentum (GeV/c)."""
    pt = math.hypot(px, py)
    if pt <= 1e-12:
        return math.copysign(999.0, pz)
    return math.asinh(pz / pt)


def format_event_tx(
    event_id: int,
    ep_px: float,
    ep_py: float,
    ep_pz: float,
    em_px: float,
    em_py: float,
    em_pz: float,
    format_mode: str = "tx",
    precision: int = 6,
) -> str:
    """
    Format a single J/psi -> e+e- event into 4 lines of STAR TX ASCII text.

    Parameters
    ----------
    event_id : int
        Positive sequential event number (1, 2, 3, ...), unique within the file.
    ep_px, ep_py, ep_pz : float
        Positron (e+) 3-momentum components in GeV/c.
    em_px, em_py, em_pz : float
        Electron (e-) 3-momentum components in GeV/c.
    format_mode : {"tx", "starlight"}
        "tx" follows `TX_MC_format.pdf` strictly (`track_id` = 1, 2;
        `start_vertex` = 1, 1). "starlight" mimics STARlight's exact ASCII
        columns (`event_id` in col 5; 0, 1 in col 6).
    precision : int
        Number of significant digits (general `g` format) for momentum values.

    Returns
    -------
    str
        Four newline-terminated lines: EVENT, VERTEX, TRACK (e+), TRACK (e-).
    """
    # Vertex is set to (0, 0, 0, 0) because STARsim applies the beam-spot
    # smearing itself via `AGUSER/GSPREAD` in `StarSim.kumac`.
    # Fields: x y z t vertex_id process parent_track n_daughters
    header = f"EVENT: {event_id} 2 1\nVERTEX: 0 0 0 0 1 0 0 2\n"

    if format_mode == "tx":
        # Strict GSTAR TX specification:
        #   TRACK: ge_pid px py pz track_id start_vertex stop_vertex eg_pid
        c5_pos, c6_pos = 1, 1
        c5_ele, c6_ele = 2, 1
    elif format_mode == "starlight":
        # Historical STARlight (`eventfilewriter.cpp`) layout:
        #   col5 = event_id, col6 = 0-based track index (0, 1)
        c5_pos, c6_pos = event_id, 0
        c5_ele, c6_ele = event_id, 1
    else:
        raise ValueError(f"Unknown format_mode '{format_mode}'. Use 'tx' or 'starlight'.")

    p = precision
    t_pos = (
        f"TRACK:  {GEANT_ID_POSITRON} "
        f"{ep_px:.{p}g} {ep_py:.{p}g} {ep_pz:.{p}g} "
        f"{c5_pos} {c6_pos} 0 {PDG_ID_POSITRON}\n"
    )
    t_ele = (
        f"TRACK:  {GEANT_ID_ELECTRON} "
        f"{em_px:.{p}g} {em_py:.{p}g} {em_pz:.{p}g} "
        f"{c5_ele} {c6_ele} 0 {PDG_ID_ELECTRON}\n"
    )
    return header + t_pos + t_ele


def _format_chunk_lines(
    ep_px: np.ndarray,
    ep_py: np.ndarray,
    ep_pz: np.ndarray,
    em_px: np.ndarray,
    em_py: np.ndarray,
    em_pz: np.ndarray,
    start_event_id: int,
    format_mode: str,
    precision: int,
) -> list[str]:
    """
    Fast batch formatter for a filtered chunk of NumPy arrays.

    Produces identical text to calling `format_event_tx()` in a loop, while
    avoiding repeated per-event branching and function-call overhead.
    """
    # Convert NumPy scalars to native Python floats once per chunk (faster formatting)
    ep_px_l = ep_px.tolist()
    ep_py_l = ep_py.tolist()
    ep_pz_l = ep_pz.tolist()
    em_px_l = em_px.tolist()
    em_py_l = em_py.tolist()
    em_pz_l = em_pz.tolist()

    p = precision
    if format_mode == "tx":
        # Format template for strict TX_MC_format.pdf compliance
        tmpl = (
            "EVENT: {ev} 2 1\n"
            "VERTEX: 0 0 0 0 1 0 0 2\n"
            f"TRACK:  {GEANT_ID_POSITRON} {{epx:.{p}g}} {{epy:.{p}g}} {{epz:.{p}g}} 1 1 0 {PDG_ID_POSITRON}\n"
            f"TRACK:  {GEANT_ID_ELECTRON} {{emx:.{p}g}} {{emy:.{p}g}} {{emz:.{p}g}} 2 1 0 {PDG_ID_ELECTRON}\n"
        )
    elif format_mode == "starlight":
        # Format template matching STARlight's `slight.out` / `slight.tx`
        tmpl = (
            "EVENT: {ev} 2 1\n"
            "VERTEX: 0 0 0 0 1 0 0 2\n"
            f"TRACK:  {GEANT_ID_POSITRON} {{epx:.{p}g}} {{epy:.{p}g}} {{epz:.{p}g}} {{ev}} 0 0 {PDG_ID_POSITRON}\n"
            f"TRACK:  {GEANT_ID_ELECTRON} {{emx:.{p}g}} {{emy:.{p}g}} {{emz:.{p}g}} {{ev}} 1 0 {PDG_ID_ELECTRON}\n"
        )
    else:
        raise ValueError(f"Unknown format_mode '{format_mode}'. Use 'tx' or 'starlight'.")

    return [
        tmpl.format(ev=ev, epx=epx, epy=epy, epz=epz, emx=emx, emy=emy, emz=emz)
        for ev, epx, epy, epz, emx, emy, emz in zip(
            range(start_event_id, start_event_id + len(ep_px_l)),
            ep_px_l,
            ep_py_l,
            ep_pz_l,
            em_px_l,
            em_py_l,
            em_pz_l,
        )
    ]


# ==============================================================================
# Core Streaming Converter
# ==============================================================================
def convert_sartre_to_tx(
    input_files: str | Path | Sequence[str | Path],
    output_path: str | Path,
    *,
    tree_name: str = DEFAULT_TREE_NAME,
    eta_max: float | None = 1.0,
    pt_min: float | None = None,
    max_events: int | None = None,
    format_mode: str = "tx",
    precision: int = 6,
    chunk_size: int = 50_000,
    write_eof_marker: bool = False,
    write_metadata: bool = True,
    verbose: bool = True,
) -> dict:
    """
    Stream Sartre ROOT file(s) in chunks and write a STAR TX ASCII file.

    Parameters
    ----------
    input_files : str, Path, or sequence of paths
        One or more ROOT files containing `tree_name` (default: `sartre_tree`).
    output_path : str or Path
        Destination `.tx` (or `.out`) ASCII file.
    tree_name : str, optional
        Name of the TTree inside the ROOT file(s). Default: `"sartre_tree"`.
    eta_max : float or None, optional
        Symmetric daughter pseudorapidity pre-filter `|eta(e+)| < eta_max` and
        `|eta(e-)| < eta_max`. Set to `1.0` to match Michal's STARlight
        embedding (`CUT_ETA = 1, ETA_MIN = -1, ETA_MAX = 1`), or `None` to
        keep all events without an eta cut.
    pt_min : float or None, optional
        Optional minimum daughter transverse momentum `pT(e+-) > pt_min` [GeV/c].
        Default `None` (matches Michal's `CUT_PT = 0`).
    max_events : int or None, optional
        Stop after writing at most `max_events` events (useful for test runs or
        capping an embedding sample at exactly 100,000 events).
    format_mode : {"tx", "starlight"}, optional
        `"tx"` (strict `TX_MC_format.pdf`) or `"starlight"` (STARlight legacy).
    precision : int, optional
        Significant digits for momentum formatting (`6` matches STARlight's
        default `std::ostream` precision; `7` or `8` preserves extra digits).
    chunk_size : int, optional
        Number of ROOT entries read per chunk. Keeps memory usage bounded
        regardless of total input file size. Default: `50_000`.
    write_eof_marker : bool, optional
        If True, append `EVENT: -999 0 0` at end of file (optional per
        `TX_MC_format.pdf`, NOT used in STARlight's files because
        `starlight_selector.py` counts lines containing `"EVENT"`). Default: False.
    write_metadata : bool, optional
        If True, save a small JSON bookkeeping file `<output_path>.meta.json`
        recording total generated events read vs. events written so that the
        pre-filter acceptance factor is never lost.
    verbose : bool, optional
        Print progress and summary statistics to stdout.

    Returns
    -------
    dict
        Bookkeeping summary containing input/output counts, acceptance fraction,
        filter settings, and runtime.
    """
    # Normalize input file list into `path:tree_name` specs for uproot.iterate
    if isinstance(input_files, (str, Path)):
        file_list = [Path(input_files)]
    else:
        file_list = [Path(p) for p in input_files]

    for p in file_list:
        if not p.exists():
            raise FileNotFoundError(f"Input ROOT file not found: {p}")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Read ONLY the branches needed (6 momentum branches + optional eta/pt branches)
    branches = ["ep_px", "ep_py", "ep_pz", "em_px", "em_py", "em_pz"]
    if eta_max is not None:
        branches.extend(["ep_eta", "em_eta"])
    if pt_min is not None:
        branches.extend(["ep_pt", "em_pt"])

    # Map each file to the target TTree
    file_specs = {str(p): tree_name for p in file_list}

    total_read = 0
    total_written = 0
    n_nonfinite_skipped = 0
    t_start = time.perf_counter()

    # Open output with a 4 MiB write buffer to minimize OS disk syscalls
    with open(output_path, "w", encoding="ascii", buffering=4 * 1024 * 1024) as fout:
        for chunk in uproot.iterate(
            file_specs,
            expressions=branches,
            step_size=chunk_size,
            library="np",
        ):
            n_chunk = len(chunk["ep_px"])
            if n_chunk == 0:
                continue

            ep_px = chunk["ep_px"]
            ep_py = chunk["ep_py"]
            ep_pz = chunk["ep_pz"]
            em_px = chunk["em_px"]
            em_py = chunk["em_py"]
            em_pz = chunk["em_pz"]

            # 1. Always guard against NaN / Inf momentum components
            finite_mask = (
                np.isfinite(ep_px) & np.isfinite(ep_py) & np.isfinite(ep_pz)
                & np.isfinite(em_px) & np.isfinite(em_py) & np.isfinite(em_pz)
            )
            n_nonfinite_skipped += int(np.sum(~finite_mask))
            mask = finite_mask

            # 2. Apply optional central pseudorapidity pre-filter (|eta_e| < eta_max)
            if eta_max is not None:
                mask &= (np.abs(chunk["ep_eta"]) < eta_max) & (np.abs(chunk["em_eta"]) < eta_max)

            # 3. Apply optional daughter transverse momentum cut (pT_e > pt_min)
            if pt_min is not None:
                mask &= (chunk["ep_pt"] > pt_min) & (chunk["em_pt"] > pt_min)

            # Apply boolean selection to this chunk
            sel_ep_px = ep_px[mask]
            sel_ep_py = ep_py[mask]
            sel_ep_pz = ep_pz[mask]
            sel_em_px = em_px[mask]
            sel_em_py = em_py[mask]
            sel_em_pz = em_pz[mask]

            n_pass = len(sel_ep_px)
            hit_limit = False

            # Respect `--max-events` cleanly while tracking exact input events scanned
            if max_events is not None and (total_written + n_pass) > max_events:
                remaining = max_events - total_written
                # Find index of the `remaining`-th passing event inside this chunk
                # so `total_read` reflects the exact denominator up to that event!
                passing_indices = np.flatnonzero(mask)
                last_idx = int(passing_indices[remaining - 1]) + 1
                total_read += last_idx

                sel_ep_px = sel_ep_px[:remaining]
                sel_ep_py = sel_ep_py[:remaining]
                sel_ep_pz = sel_ep_pz[:remaining]
                sel_em_px = sel_em_px[:remaining]
                sel_em_py = sel_em_py[:remaining]
                sel_em_pz = sel_em_pz[:remaining]
                n_pass = remaining
                hit_limit = True
            else:
                total_read += n_chunk

            # Format and write this chunk in one batched `writelines()` call
            if n_pass > 0:
                lines = _format_chunk_lines(
                    sel_ep_px, sel_ep_py, sel_ep_pz,
                    sel_em_px, sel_em_py, sel_em_pz,
                    start_event_id=total_written + 1,
                    format_mode=format_mode,
                    precision=precision,
                )
                fout.writelines(lines)
                total_written += n_pass

            if hit_limit:
                break

        if write_eof_marker:
            fout.write("EVENT: -999 0 0\n")

    elapsed = time.perf_counter() - t_start
    acceptance = (total_written / total_read) if total_read > 0 else 0.0
    file_size_mb = output_path.stat().st_size / (1024 * 1024)

    summary = {
        "input_files": [str(p) for p in file_list],
        "tree_name": tree_name,
        "output_file": str(output_path),
        "format_mode": format_mode,
        "precision": precision,
        "eta_max": eta_max,
        "pt_min": pt_min,
        "max_events": max_events,
        "chunk_size": chunk_size,
        "events_read": total_read,
        "events_written": total_written,
        "nonfinite_skipped": n_nonfinite_skipped,
        "prefilter_acceptance": acceptance,
        "output_size_mb": round(file_size_mb, 3),
        "elapsed_seconds": round(elapsed, 4),
        "read_rate_ev_per_s": round(total_read / elapsed, 1) if elapsed > 0 else 0.0,
    }

    if write_metadata:
        meta_path = Path(str(output_path) + ".meta.json")
        with open(meta_path, "w", encoding="utf-8") as fmeta:
            json.dump(summary, fmeta, indent=2)

    if verbose:
        print("=" * 68)
        print("Sartre ROOT -> STAR TX Conversion Summary")
        print("=" * 68)
        print(f"  Input file(s):         {len(file_list)} file(s) ({file_list[0].name}"
              f"{' ...' if len(file_list) > 1 else ''})")
        print(f"  Output TX file:        {output_path} ({file_size_mb:.2f} MB)")
        print(f"  Format mode:           {format_mode} (precision={precision}g)")
        print(f"  Pre-filter cuts:       |eta_e| < {eta_max}, pT_e > {pt_min}")
        print(f"  Events scanned (in):   {total_read:,}")
        print(f"  Events written (out):  {total_written:,}")
        print(f"  Pre-filter acceptance: {100.0 * acceptance:.3f}%")
        print(f"  Elapsed time:          {elapsed:.3f} s ({summary['read_rate_ev_per_s']:,.0f} in-events/s)")
        if write_metadata:
            print(f"  Metadata saved to:     {output_path}.meta.json")
        print("=" * 68)

    return summary


# ==============================================================================
# Streaming Verifier (Line-by-Line Format & Physics Integrity Check)
# ==============================================================================
def verify_tx_file(
    tx_path: str | Path,
    *,
    expected_events: int | None = None,
    eta_max: float | None = None,
    mass_mean_tolerance_gev: float = 0.01,
    verbose: bool = True,
) -> dict:
    """
    Stream-validate a STAR TX ASCII file without loading it into RAM.

    Checks performed on every single event in the file
    --------------------------------------------------
    1. Exact `EVENT:` / `VERTEX:` / `TRACK:` keyword grammar and column count.
    2. Monotonic positive `event_id` (1, 2, 3, ...), `n_tracks == 2`, `n_vertices == 1`.
    3. Valid GEANT3 <-> PDG pairing (`2 <-> -11` for e+, `3 <-> 11` for e-).
    4. All momentum values finite; daughter `|eta|` satisfies `eta_max` (if given).
    5. Reconstructed dielectron invariant mass `m(e+e-)` is physical (> 0) and
       the sample mean matches `MASS_JPSI_GEV` within `mass_mean_tolerance_gev`.
       (Note: Sartre samples J/psi mass from a relativistic Breit-Wigner
       distribution, so rare events naturally sit in the far Breit-Wigner tails.)

    Returns
    -------
    dict
        Validation statistics (events checked, mass mean/min/max, max |eta|, pass flag).
    """
    tx_path = Path(tx_path)
    if not tx_path.exists():
        raise FileNotFoundError(f"TX file not found: {tx_path}")

    n_events = 0
    mass_sum = 0.0
    mass_min = float("inf")
    mass_max = 0.0
    max_abs_eta = 0.0
    bw_tail_events = 0
    unphysical_mass = 0
    eta_violations = 0

    with open(tx_path, "r", encoding="ascii") as fin:
        line_no = 0
        while True:
            ev_line = fin.readline()
            if not ev_line:
                break
            line_no += 1
            ev_parts = ev_line.split()
            if not ev_parts or ev_parts[0] != "EVENT:":
                raise ValueError(f"Line {line_no}: expected 'EVENT:', got: {ev_line!r}")
            if len(ev_parts) != 4:
                raise ValueError(f"Line {line_no}: EVENT line must have 4 tokens, got {len(ev_parts)}")

            event_id = int(ev_parts[1])
            n_tracks = int(ev_parts[2])
            n_vertices = int(ev_parts[3])

            # Handle optional EOF sentinel defined in TX_MC_format.pdf
            if event_id <= -999:
                break

            n_events += 1
            if event_id != n_events:
                raise ValueError(
                    f"Line {line_no}: expected sequential event_id {n_events}, got {event_id}"
                )
            if n_tracks != 2 or n_vertices != 1:
                raise ValueError(
                    f"Line {line_no}: expected n_tracks=2, n_vertices=1, got {n_tracks}, {n_vertices}"
                )

            # Read VERTEX line
            vtx_line = fin.readline()
            line_no += 1
            vtx_parts = vtx_line.split()
            if len(vtx_parts) != 9 or vtx_parts[0] != "VERTEX:":
                raise ValueError(f"Line {line_no}: malformed VERTEX line: {vtx_line!r}")

            # Read the two TRACK lines (e+ and e-)
            tracks = []
            for _ in range(n_tracks):
                trk_line = fin.readline()
                line_no += 1
                trk_parts = trk_line.split()
                if len(trk_parts) != 9 or trk_parts[0] != "TRACK:":
                    raise ValueError(f"Line {line_no}: malformed TRACK line: {trk_line!r}")

                ge_pid = int(trk_parts[1])
                px, py, pz = float(trk_parts[2]), float(trk_parts[3]), float(trk_parts[4])
                eg_pid = int(trk_parts[8])

                # Check GEANT3 <-> PDG particle ID consistency
                if (ge_pid == GEANT_ID_POSITRON and eg_pid != PDG_ID_POSITRON) or (
                    ge_pid == GEANT_ID_ELECTRON and eg_pid != PDG_ID_ELECTRON
                ):
                    raise ValueError(
                        f"Line {line_no}: GEANT ID {ge_pid} does not match PDG ID {eg_pid}"
                    )
                if ge_pid not in (GEANT_ID_POSITRON, GEANT_ID_ELECTRON):
                    raise ValueError(f"Line {line_no}: unexpected GEANT ID {ge_pid}")

                if not (math.isfinite(px) and math.isfinite(py) and math.isfinite(pz)):
                    raise ValueError(f"Line {line_no}: non-finite momentum in event {event_id}")

                eta = compute_eta(px, py, pz)
                abs_eta = abs(eta)
                if abs_eta > max_abs_eta:
                    max_abs_eta = abs_eta
                if eta_max is not None and abs_eta >= eta_max + 1e-4:
                    eta_violations += 1

                energy = math.sqrt(px * px + py * py + pz * pz + MASS_ELECTRON_GEV ** 2)
                tracks.append((ge_pid, px, py, pz, energy))

            # Ensure the event contains one positron and one electron (Q_tot = 0)
            if {tracks[0][0], tracks[1][0]} != {GEANT_ID_POSITRON, GEANT_ID_ELECTRON}:
                raise ValueError(f"Event {event_id}: expected one e+ and one e- track.")

            # Reconstruct invariant mass m(e+e-) = sqrt((E1+E2)^2 - |p1+p2|^2)
            tot_e = tracks[0][4] + tracks[1][4]
            tot_px = tracks[0][1] + tracks[1][1]
            tot_py = tracks[0][2] + tracks[1][2]
            tot_pz = tracks[0][3] + tracks[1][3]
            m2 = tot_e * tot_e - (tot_px * tot_px + tot_py * tot_py + tot_pz * tot_pz)
            mass = math.sqrt(max(0.0, m2))

            mass_sum += mass
            if mass < mass_min:
                mass_min = mass
            if mass > mass_max:
                mass_max = mass
            if not (0.5 < mass < 6.0):
                unphysical_mass += 1
            if abs(mass - MASS_JPSI_GEV) > 0.02:
                bw_tail_events += 1

    if expected_events is not None and n_events != expected_events:
        raise ValueError(f"Expected {expected_events} events, but parsed {n_events}.")
    if eta_violations > 0:
        raise ValueError(f"Found {eta_violations} tracks violating |eta| < {eta_max}.")

    mean_mass = (mass_sum / n_events) if n_events > 0 else 0.0
    mean_ok = abs(mean_mass - MASS_JPSI_GEV) <= mass_mean_tolerance_gev
    result = {
        "file": str(tx_path),
        "events_verified": n_events,
        "mass_mean_gev": mean_mass,
        "mass_min_gev": mass_min if n_events > 0 else 0.0,
        "mass_max_gev": mass_max if n_events > 0 else 0.0,
        "bw_tail_events": bw_tail_events,
        "unphysical_mass": unphysical_mass,
        "max_abs_eta": max_abs_eta,
        "eta_violations": eta_violations,
        "passed": (n_events > 0 and eta_violations == 0 and unphysical_mass == 0 and mean_ok),
    }

    if verbose:
        status = "PASSED" if result["passed"] else "FAILED"
        print(f"[VERIFY: {status}] {tx_path.name}")
        print(f"  Events checked: {n_events:,}")
        print(
            f"  m(e+e-) [GeV]:  mean={mean_mass:.5f} (PDG={MASS_JPSI_GEV:.4f}), "
            f"range=[{result['mass_min_gev']:.5f}, {result['mass_max_gev']:.5f}] "
            f"(Breit-Wigner tail >20 MeV: {bw_tail_events})"
        )
        print(f"  Max |eta_e|:    {max_abs_eta:.5f} (violations: {eta_violations})")

    return result


# ==============================================================================
# Command-Line Interface
# ==============================================================================
def build_arg_parser() -> argparse.ArgumentParser:
    """Create the command-line argument parser for terminal execution."""
    parser = argparse.ArgumentParser(
        description=(
            "Stream-convert Sartre 2 ROOT files (sartre_tree) into STAR TX "
            "ASCII format compatible with STARlight and STARsim embedding."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "inputs",
        nargs="+",
        help="Input Sartre ROOT file(s) containing `sartre_tree`.",
    )
    parser.add_argument(
        "-o", "--output",
        required=True,
        help="Output STAR TX ASCII filename (e.g., data/sartre_eta1.tx).",
    )
    parser.add_argument(
        "--tree",
        default=DEFAULT_TREE_NAME,
        help="Name of the ROOT TTree inside the input file(s).",
    )
    parser.add_argument(
        "--eta-max",
        type=float,
        default=1.0,
        help="Require |eta(e+)| < eta_max and |eta(e-)| < eta_max (Michal used 1.0).",
    )
    parser.add_argument(
        "--no-eta-cut",
        action="store_true",
        help="Disable the daughter pseudorapidity pre-filter (write all events).",
    )
    parser.add_argument(
        "--pt-min",
        type=float,
        default=None,
        help="Optional minimum daughter pT [GeV/c] for both e+ and e-.",
    )
    parser.add_argument(
        "--max-events",
        type=int,
        default=None,
        help="Stop after writing at most this many passing events.",
    )
    parser.add_argument(
        "--format-mode",
        choices=("tx", "starlight"),
        default="tx",
        help="'tx' = strict TX_MC_format.pdf; 'starlight' = STARlight legacy columns.",
    )
    parser.add_argument(
        "--precision",
        type=int,
        default=6,
        help="Significant digits for momentum components (6 matches STARlight).",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=50_000,
        help="Number of ROOT entries streamed per chunk (controls RAM usage).",
    )
    parser.add_argument(
        "--no-metadata",
        action="store_true",
        help="Do not write the `<output>.meta.json` bookkeeping file.",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Run streaming format & invariant-mass verification after conversion.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    eta_cut = None if args.no_eta_cut else args.eta_max
    summary = convert_sartre_to_tx(
        input_files=args.inputs,
        output_path=args.output,
        tree_name=args.tree,
        eta_max=eta_cut,
        pt_min=args.pt_min,
        max_events=args.max_events,
        format_mode=args.format_mode,
        precision=args.precision,
        chunk_size=args.chunk_size,
        write_metadata=not args.no_metadata,
        verbose=True,
    )

    if args.verify:
        result = verify_tx_file(
            args.output,
            expected_events=summary["events_written"],
            eta_max=eta_cut,
            verbose=True,
        )
        if not result["passed"]:
            return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
