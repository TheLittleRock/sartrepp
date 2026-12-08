#!/usr/bin/env python3
"""
hepmc3_to_npz.py
================
Fast converter from GRANIITTI v1.5 HepMC3 event records to compact NumPy `.npz`
archives for interactive analysis in Jupyter notebooks.

Extracts:
- Event weights (in barn, plus HepMC3 GenCrossSection metadata in pb)
- Outgoing forward protons (sorted by +z / -z beam AND by higher-|t| / lower-|t|)
- Daughter electron (e-) and positron (e+) 4-momenta & kinematics
- Reconstructed J/psi (e+e- pair) kinematics
- Mandelstam |t| for both proton vertices and forward proton azimuthal angle dphi_pp
- J/psi decay angles (cos_theta, phi) in both Helicity (HX) and Collins-Soper (CS) frames
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path
import numpy as np
import pyhepmc


def boost_vector(px, py, pz, e, bx, by, bz):
    """Lorentz boost of 4-vector arrays (px, py, pz, e) by velocity beta = (bx, by, bz)."""
    b2 = bx * bx + by * by + bz * bz
    gamma = 1.0 / np.sqrt(np.maximum(1.0 - b2, 1e-15))
    bp = bx * px + by * py + bz * pz
    gamma2 = np.where(b2 > 1e-15, (gamma - 1.0) / np.where(b2 > 1e-15, b2, 1.0), 0.0)
    px_p = px + (gamma2 * bp + gamma * e) * bx
    py_p = py + (gamma2 * bp + gamma * e) * by
    pz_p = pz + (gamma2 * bp + gamma * e) * bz
    e_p = gamma * (e + bp)
    return px_p, py_p, pz_p, e_p


def unit_vec(x, y, z):
    norm = np.sqrt(x * x + y * y + z * z)
    norm = np.where(norm > 1e-15, norm, 1.0)
    return x / norm, y / norm, z / norm


def cross(ax, ay, az, bx, by, bz):
    return ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx


def dot(ax, ay, az, bx, by, bz):
    return ax * bx + ay * by + az * bz


def compute_polarization_angles(
    ep_px, ep_py, ep_pz, ep_e,
    jpsi_px, jpsi_py, jpsi_pz, jpsi_e,
    e_beam: float = 255.0,
    m_p: float = 0.938272088,
):
    """
    Compute positron (e+) decay angles (cos_theta, phi) in the J/psi rest frame
    using standard Helicity (HX) and Collins-Soper (CS) axes.
    """
    pz_beam = np.sqrt(e_beam * e_beam - m_p * m_p)
    n = len(ep_px)

    # Boost from lab/CM frame into J/psi rest frame: beta = -p_Jpsi / E_Jpsi
    bx = -jpsi_px / jpsi_e
    by = -jpsi_py / jpsi_e
    bz = -jpsi_pz / jpsi_e

    # Positron 3-momentum in J/psi rest frame
    lx, ly, lz, _ = boost_vector(ep_px, ep_py, ep_pz, ep_e, bx, by, bz)
    lx, ly, lz = unit_vec(lx, ly, lz)

    # Beam 1 (+z) and Beam 2 (-z) boosted into J/psi rest frame
    zeros = np.zeros(n, dtype=np.float64)
    p1x, p1y, p1z, _ = boost_vector(zeros, zeros, np.full(n, pz_beam), np.full(n, e_beam), bx, by, bz)
    p2x, p2y, p2z, _ = boost_vector(zeros, zeros, np.full(n, -pz_beam), np.full(n, e_beam), bx, by, bz)
    b1x, b1y, b1z = unit_vec(p1x, p1y, p1z)
    b2x, b2y, b2z = unit_vec(p2x, p2y, p2z)

    # --- Collins-Soper (CS) frame ---
    # z_CS bisects b1 and -b2
    zx_cs, zy_cs, zz_cs = unit_vec(b1x - b2x, b1y - b2y, b1z - b2z)
    # y_CS along b1 x b2 (production plane normal)
    yx_cs, yy_cs, yz_cs = unit_vec(*cross(b1x, b1y, b1z, b2x, b2y, b2z))
    xx_cs, xy_cs, xz_cs = cross(yx_cs, yy_cs, yz_cs, zx_cs, zy_cs, zz_cs)

    cos_cs = np.clip(dot(lx, ly, lz, zx_cs, zy_cs, zz_cs), -1.0, 1.0)
    phi_cs = np.arctan2(dot(lx, ly, lz, yx_cs, yy_cs, yz_cs), dot(lx, ly, lz, xx_cs, xy_cs, xz_cs))

    # --- Helicity (HX) frame ---
    # z_HX along J/psi momentum in CM frame (= -(b1 + b2) direction in rest frame)
    zx_hx, zy_hx, zz_hx = unit_vec(jpsi_px, jpsi_py, jpsi_pz)
    yx_hx, yy_hx, yz_hx = yx_cs, yy_cs, yz_cs  # same production-plane normal
    xx_hx, xy_hx, xz_hx = cross(yx_hx, yy_hx, yz_hx, zx_hx, zy_hx, zz_hx)

    cos_hx = np.clip(dot(lx, ly, lz, zx_hx, zy_hx, zz_hx), -1.0, 1.0)
    phi_hx = np.arctan2(dot(lx, ly, lz, yx_hx, yy_hx, yz_hx), dot(lx, ly, lz, xx_hx, xy_hx, xz_hx))

    return cos_hx, phi_hx, cos_cs, phi_cs


def convert_hepmc3(in_path: Path, out_path: Path) -> None:
    t0 = time.time()
    w_barn = []
    p1_px, p1_py, p1_pz, p1_e = [], [], [], []
    p2_px, p2_py, p2_pz, p2_e = [], [], [], []
    em_px, em_py, em_pz, em_e = [], [], [], []
    ep_px, ep_py, ep_pz, ep_e = [], [], [], []
    n_gamma = []
    gamma_esum = []

    gen_xsec_pb = np.nan
    gen_xsec_err_pb = np.nan
    beam1_pz_in = 0.0
    beam1_e_in = 255.0

    with pyhepmc.open(str(in_path)) as reader:
        for ev in reader:
            w_barn.append(ev.weights[0])
            if ev.cross_section is not None:
                gen_xsec_pb = float(ev.cross_section.xsec())
                gen_xsec_err_pb = float(ev.cross_section.xsec_err())

            protons = []
            ep = em = None
            ng = 0
            ge = 0.0
            for p in ev.particles:
                if p.status == 4 and p.pid == 2212 and p.momentum.pz > 0 and beam1_pz_in == 0.0:
                    beam1_pz_in = p.momentum.pz
                    beam1_e_in = p.momentum.e
                if p.status != 1:
                    continue
                if p.pid == 2212:
                    protons.append(p.momentum)
                elif p.pid == -11:
                    ep = p.momentum
                elif p.pid == 11:
                    em = p.momentum
                elif p.pid == 22:
                    ng += 1
                    ge += p.momentum.e

            if len(protons) != 2 or ep is None or em is None:
                continue

            pr1, pr2 = (protons[0], protons[1]) if protons[0].pz > 0 else (protons[1], protons[0])
            p1_px.append(pr1.px); p1_py.append(pr1.py); p1_pz.append(pr1.pz); p1_e.append(pr1.e)
            p2_px.append(pr2.px); p2_py.append(pr2.py); p2_pz.append(pr2.pz); p2_e.append(pr2.e)
            em_px.append(em.px);  em_py.append(em.py);  em_pz.append(em.pz);  em_e.append(em.e)
            ep_px.append(ep.px);  ep_py.append(ep.py);  ep_pz.append(ep.pz);  ep_e.append(ep.e)
            n_gamma.append(ng)
            gamma_esum.append(ge)

    w_barn = np.asarray(w_barn, dtype=np.float64)
    n_ev = len(w_barn)
    # Per-event cross-section weight in pb such that sum(w_pb[mask]) == sigma(mask) [pb]
    w_pb = (w_barn * 1e12) / n_ev

    p1_px = np.asarray(p1_px, dtype=np.float64); p1_py = np.asarray(p1_py, dtype=np.float64)
    p1_pz = np.asarray(p1_pz, dtype=np.float64); p1_e  = np.asarray(p1_e,  dtype=np.float64)
    p2_px = np.asarray(p2_px, dtype=np.float64); p2_py = np.asarray(p2_py, dtype=np.float64)
    p2_pz = np.asarray(p2_pz, dtype=np.float64); p2_e  = np.asarray(p2_e,  dtype=np.float64)
    em_px = np.asarray(em_px, dtype=np.float64); em_py = np.asarray(em_py, dtype=np.float64)
    em_pz = np.asarray(em_pz, dtype=np.float64); em_e  = np.asarray(em_e,  dtype=np.float64)
    ep_px = np.asarray(ep_px, dtype=np.float64); ep_py = np.asarray(ep_py, dtype=np.float64)
    ep_pz = np.asarray(ep_pz, dtype=np.float64); ep_e  = np.asarray(ep_e,  dtype=np.float64)
    n_gamma = np.asarray(n_gamma, dtype=np.int32)
    gamma_esum = np.asarray(gamma_esum, dtype=np.float64)

    # Derived lepton kinematics
    em_pt = np.hypot(em_px, em_py)
    ep_pt = np.hypot(ep_px, ep_py)
    em_eta = np.arcsinh(em_pz / np.maximum(em_pt, 1e-12))
    ep_eta = np.arcsinh(ep_pz / np.maximum(ep_pt, 1e-12))
    em_phi = np.arctan2(em_py, em_px)
    ep_phi = np.arctan2(ep_py, ep_px)

    # Dielectron (J/psi) kinematics
    jpsi_px = em_px + ep_px
    jpsi_py = em_py + ep_py
    jpsi_pz = em_pz + ep_pz
    jpsi_e  = em_e  + ep_e
    jpsi_pt = np.hypot(jpsi_px, jpsi_py)
    jpsi_m  = np.sqrt(np.maximum(0.0, jpsi_e**2 - jpsi_px**2 - jpsi_py**2 - jpsi_pz**2))
    jpsi_y  = 0.5 * np.log((jpsi_e + jpsi_pz) / np.maximum(jpsi_e - jpsi_pz, 1e-12))
    jpsi_phi = np.arctan2(jpsi_py, jpsi_px)

    # Proton kinematics & Mandelstam |t| at each vertex
    p1_pt = np.hypot(p1_px, p1_py)
    p2_pt = np.hypot(p2_px, p2_py)
    t1 = -((p1_e - beam1_e_in)**2 - p1_px**2 - p1_py**2 - (p1_pz - beam1_pz_in)**2)
    t2 = -((p2_e - beam1_e_in)**2 - p2_px**2 - p2_py**2 - (p2_pz + beam1_pz_in)**2)

    # Kinematic proxy: larger-|t| vertex = Pomeron side, smaller-|t| vertex = photon side
    p1_is_pom = t1 >= t2
    p_pom_px = np.where(p1_is_pom, p1_px, p2_px)
    p_pom_py = np.where(p1_is_pom, p1_py, p2_py)
    p_pom_pz = np.where(p1_is_pom, p1_pz, p2_pz)
    p_pom_pt = np.where(p1_is_pom, p1_pt, p2_pt)
    t_pom    = np.where(p1_is_pom, t1, t2)

    p_gam_px = np.where(p1_is_pom, p2_px, p1_px)
    p_gam_py = np.where(p1_is_pom, p2_py, p1_py)
    p_gam_pz = np.where(p1_is_pom, p2_pz, p1_pz)
    p_gam_pt = np.where(p1_is_pom, p2_pt, p1_pt)
    t_gam    = np.where(p1_is_pom, t2, t1)

    # Forward proton azimuthal separation dphi_pp in [0, pi]
    p1_phi = np.arctan2(p1_py, p1_px)
    p2_phi = np.arctan2(p2_py, p2_px)
    dphi_pp = np.abs(p1_phi - p2_phi)
    dphi_pp = np.where(dphi_pp > np.pi, 2.0 * np.pi - dphi_pp, dphi_pp)

    # J/psi polarization angles
    cos_hx, phi_hx, cos_cs, phi_cs = compute_polarization_angles(
        ep_px, ep_py, ep_pz, ep_e,
        jpsi_px, jpsi_py, jpsi_pz, jpsi_e,
        e_beam=beam1_e_in,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        out_path,
        w_barn=w_barn,
        w_pb=w_pb,
        gen_xsec_pb=np.array(gen_xsec_pb, dtype=np.float64),
        gen_xsec_err_pb=np.array(gen_xsec_err_pb, dtype=np.float64),
        p1_px=p1_px, p1_py=p1_py, p1_pz=p1_pz, p1_pt=p1_pt, t1=t1,
        p2_px=p2_px, p2_py=p2_py, p2_pz=p2_pz, p2_pt=p2_pt, t2=t2,
        p_pom_px=p_pom_px, p_pom_py=p_pom_py, p_pom_pz=p_pom_pz, p_pom_pt=p_pom_pt, t_pom=t_pom,
        p_gam_px=p_gam_px, p_gam_py=p_gam_py, p_gam_pz=p_gam_pz, p_gam_pt=p_gam_pt, t_gam=t_gam,
        dphi_pp=dphi_pp,
        em_px=em_px, em_py=em_py, em_pz=em_pz, em_e=em_e, em_pt=em_pt, em_eta=em_eta, em_phi=em_phi,
        ep_px=ep_px, ep_py=ep_py, ep_pz=ep_pz, ep_e=ep_e, ep_pt=ep_pt, ep_eta=ep_eta, ep_phi=ep_phi,
        jpsi_px=jpsi_px, jpsi_py=jpsi_py, jpsi_pz=jpsi_pz, jpsi_e=jpsi_e,
        jpsi_pt=jpsi_pt, jpsi_y=jpsi_y, jpsi_m=jpsi_m, jpsi_phi=jpsi_phi,
        cos_hx=cos_hx, phi_hx=phi_hx, cos_cs=cos_cs, phi_cs=phi_cs,
        n_gamma=n_gamma, gamma_esum=gamma_esum,
    )
    print(
        f"[OK] {in_path.name} -> {out_path.name} "
        f"({n_ev:,} events, sigma={w_pb.sum():.2f} pb, GenXS={gen_xsec_pb:.2f} pb, "
        f"size={out_path.stat().st_size/1e6:.1f} MB, {time.time()-t0:.1f}s)"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert GRANIITTI HepMC3 files to compact .npz caches.")
    parser.add_argument("inputs", nargs="+", type=Path, help="Input .hepmc3 files")
    args = parser.parse_args()
    for p in args.inputs:
        convert_hepmc3(p, p.with_suffix(".npz"))


if __name__ == "__main__":
    main()
