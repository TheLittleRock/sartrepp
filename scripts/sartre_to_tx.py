#!/usr/bin/env python3
"""Convert Sartre 2 ROOT output (sartre_tree) to STAR TX ASCII format."""

import argparse
import time
from pathlib import Path
import numpy as np
import uproot

# Particle IDs: GEANT3 (used by STARsim) and PDG (passed to output tables)
GEANT_EP, PDG_EP = 2, -11   # positron (e+)
GEANT_EM, PDG_EM = 3,  11   # electron (e-)


def convert_sartre_to_tx(
    input_files,
    output_file,
    eta_max=1.0,
    max_events=None,
    starlight_mode=False,
    chunk_size=50_000,
):
    """Stream Sartre ROOT file(s) in chunks and write STAR TX events."""
    t0 = time.perf_counter()

    # Allow passing a single path or a list of paths
    if isinstance(input_files, (str, Path)):
        input_files = [input_files]
    output_file = Path(output_file)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    # Read only the e+/e- branches we actually need (ignores the other ~51 branches)
    branches = ["ep_px", "ep_py", "ep_pz", "em_px", "em_py", "em_pz"]
    if eta_max is not None:
        branches += ["ep_eta", "em_eta"]

    # 4-line template per event:
    #   VERTEX is (0,0,0,0) because STARsim smears the vertex via AGUSER/GSPREAD.
    #   Strict TX:      col5 = track_id (1, 2),  col6 = start_vertex (1, 1)
    #   STARlight mode: col5 = event_id,         col6 = 0-based track index (0, 1)
    if starlight_mode:
        event_tmpl = (
            "EVENT: {ev} 2 1\n"
            "VERTEX: 0 0 0 0 1 0 0 2\n"
            f"TRACK:  {GEANT_EP} {{epx:.6g}} {{epy:.6g}} {{epz:.6g}} {{ev}} 0 0 {PDG_EP}\n"
            f"TRACK:  {GEANT_EM} {{emx:.6g}} {{emy:.6g}} {{emz:.6g}} {{ev}} 1 0 {PDG_EM}\n"
        )
    else:
        event_tmpl = (
            "EVENT: {ev} 2 1\n"
            "VERTEX: 0 0 0 0 1 0 0 2\n"
            f"TRACK:  {GEANT_EP} {{epx:.6g}} {{epy:.6g}} {{epz:.6g}} 1 1 0 {PDG_EP}\n"
            f"TRACK:  {GEANT_EM} {{emx:.6g}} {{emy:.6g}} {{emz:.6g}} 2 1 0 {PDG_EM}\n"
        )

    files = {str(f): "sartre_tree" for f in input_files}
    n_read, n_written = 0, 0

    # Stream ROOT entries in chunks and write with a 4 MiB buffer (low RAM, high speed)
    with open(output_file, "w", encoding="ascii", buffering=4 * 1024 * 1024) as fout:
        for chunk in uproot.iterate(files, branches, step_size=chunk_size, library="np"):
            # Guard against NaN/Inf momenta and apply optional |eta_e| < eta_max cut
            mask = (
                np.isfinite(chunk["ep_px"]) & np.isfinite(chunk["ep_py"]) & np.isfinite(chunk["ep_pz"])
                & np.isfinite(chunk["em_px"]) & np.isfinite(chunk["em_py"]) & np.isfinite(chunk["em_pz"])
            )
            if eta_max is not None:
                mask &= (np.abs(chunk["ep_eta"]) < eta_max) & (np.abs(chunk["em_eta"]) < eta_max)

            idx = np.flatnonzero(mask)

            # If we hit max_events mid-chunk, count only up to that event for exact acceptance
            hit_limit = max_events is not None and (n_written + len(idx)) >= max_events
            if hit_limit:
                idx = idx[: max_events - n_written]
                n_read += int(idx[-1]) + 1 if len(idx) > 0 else len(chunk["ep_px"])
            else:
                n_read += len(chunk["ep_px"])

            if len(idx) == 0:
                continue

            # Format surviving events in this chunk and write in one batch
            lines = [
                event_tmpl.format(ev=ev, epx=epx, epy=epy, epz=epz, emx=emx, emy=emy, emz=emz)
                for ev, epx, epy, epz, emx, emy, emz in zip(
                    range(n_written + 1, n_written + len(idx) + 1),
                    chunk["ep_px"][idx].tolist(), chunk["ep_py"][idx].tolist(), chunk["ep_pz"][idx].tolist(),
                    chunk["em_px"][idx].tolist(), chunk["em_py"][idx].tolist(), chunk["em_pz"][idx].tolist(),
                )
            ]
            fout.writelines(lines)
            n_written += len(idx)

            if hit_limit:
                break

    dt = time.perf_counter() - t0
    acc = 100.0 * n_written / n_read if n_read else 0.0
    print(f"Done in {dt:.2f} s | Read: {n_read:,} -> Written: {n_written:,} ({acc:.3f}%) | Output: {output_file}")
    return n_read, n_written


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Convert Sartre ROOT (sartre_tree) to STAR TX format.")
    p.add_argument("inputs", nargs="+", help="Input Sartre ROOT file(s)")
    p.add_argument("-o", "--output", required=True, help="Output .tx file")
    p.add_argument("--eta-max", type=float, default=1.0, help="Max |eta| for e+/e- (default: 1.0)")
    p.add_argument("--no-eta-cut", action="store_true", help="Disable the |eta| pre-filter")
    p.add_argument("--max-events", type=int, default=None, help="Stop after N passing events")
    p.add_argument("--starlight-mode", action="store_true", help="Match STARlight's legacy col 5/6")
    p.add_argument("--chunk-size", type=int, default=50_000, help="Events per chunk (default: 50000)")
    args = p.parse_args()

    convert_sartre_to_tx(
        args.inputs,
        args.output,
        eta_max=None if args.no_eta_cut else args.eta_max,
        max_events=args.max_events,
        starlight_mode=args.starlight_mode,
        chunk_size=args.chunk_size,
    )
