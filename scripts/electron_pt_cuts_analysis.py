import sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
from matplotlib.colors import LogNorm
import uproot

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
FIG_DIR = PROJECT_ROOT / "book" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

# 1. Load ROOT files
f_bsat = uproot.open(DATA_DIR / "sartre_bSat_HMPZ_100k.root")
f_bnonsat = uproot.open(DATA_DIR / "sartre_bNonSat_HMPZ_100k.root")

tree_b = f_bsat["sartre_tree"]
tree_nb = f_bnonsat["sartre_tree"]

# Extract cross sections
h_b = f_bsat["histoForCSandNumberOfEvents"]
h_nb = f_bnonsat["histoForCSandNumberOfEvents"]
n_workers_b = round(h_b.member("fEntries") / 2.0)
n_workers_nb = round(h_nb.member("fEntries") / 2.0)

sigma_tot_b_nb = h_b.to_numpy()[0][0] / n_workers_b
sigma_tot_nb_nb = h_nb.to_numpy()[0][0] / n_workers_nb
br_ee = 0.05971  # PDG branching ratio J/psi -> e+e-

sigma_ee_b_pb = sigma_tot_b_nb * 1000.0 * br_ee
sigma_ee_nb_pb = sigma_tot_nb_nb * 1000.0 * br_ee

# Extract branches
em_pt_b = tree_b["em_pt"].array(library="np")
ep_pt_b = tree_b["ep_pt"].array(library="np")
em_eta_b = tree_b["em_eta"].array(library="np")
ep_eta_b = tree_b["ep_eta"].array(library="np")
px_pom_b = tree_b["p_pom_px"].array(library="np")
py_pom_b = tree_b["p_pom_py"].array(library="np")

em_pt_nb = tree_nb["em_pt"].array(library="np")
ep_pt_nb = tree_nb["ep_pt"].array(library="np")
em_eta_nb = tree_nb["em_eta"].array(library="np")
ep_eta_nb = tree_nb["ep_eta"].array(library="np")
px_pom_nb = tree_nb["p_pom_px"].array(library="np")
py_pom_nb = tree_nb["p_pom_py"].array(library="np")

def in_rp_fiducial(px, py):
    cond_py = (np.abs(py) > 0.4) & (np.abs(py) < 0.8)
    cond_px = (px > -0.27)
    cond_ellipse = ((px + 0.6)**2 + py**2) < 1.25
    return cond_py & cond_px & cond_ellipse

rp_b = in_rp_fiducial(px_pom_b, py_pom_b)
rp_nb = in_rp_fiducial(px_pom_nb, py_pom_nb)

# 2. Granular cross-section scan for various pT cuts
pt_cuts = np.linspace(0.0, 1.5, 31)
results = []

pair_eta_b = (np.abs(em_eta_b) < 0.9) & (np.abs(ep_eta_b) < 0.9)
pair_eta_nb = (np.abs(em_eta_nb) < 0.9) & (np.abs(ep_eta_nb) < 0.9)

for ptc in pt_cuts:
    # Symmetric cut: both e- and e+ must exceed ptc
    pass_sym_b = pair_eta_b & (em_pt_b > ptc) & (ep_pt_b > ptc)
    pass_sym_nb = pair_eta_nb & (em_pt_nb > ptc) & (ep_pt_nb > ptc)
    
    pass_rp_b = pass_sym_b & rp_b
    pass_rp_nb = pass_sym_nb & rp_nb
    
    # Asymmetric trigger cut: leading electron > ptc, subleading > 0.2
    pass_asym_b = pair_eta_b & (np.maximum(em_pt_b, ep_pt_b) > ptc) & (np.minimum(em_pt_b, ep_pt_b) > 0.2)
    pass_asym_nb = pair_eta_nb & (np.maximum(em_pt_nb, ep_pt_nb) > ptc) & (np.minimum(em_pt_nb, ep_pt_nb) > 0.2)
    
    sig_cent_b = sigma_ee_b_pb * np.mean(pass_sym_b)
    sig_rp_b = sigma_ee_b_pb * np.mean(pass_rp_b)
    sig_cent_nb = sigma_ee_nb_pb * np.mean(pass_sym_nb)
    sig_rp_nb = sigma_ee_nb_pb * np.mean(pass_rp_nb)
    sig_asym_b = sigma_ee_b_pb * np.mean(pass_asym_b)
    
    results.append({
        "pT_cut": ptc,
        "N_b": np.sum(pass_sym_b),
        "sigma_cent_b": sig_cent_b,
        "dsigma_dy_b": sig_cent_b / 1.8,
        "sigma_rp_b": sig_rp_b,
        "sigma_cent_nb": sig_cent_nb,
        "dsigma_dy_nb": sig_cent_nb / 1.8,
        "sigma_rp_nb": sig_rp_nb,
        "sigma_asym_b": sig_asym_b,
        "ratio_to_nocut_b": np.mean(pass_sym_b) / np.mean(pair_eta_b)
    })

df_scan = pd.DataFrame(results)

# -----------------------------------------------------------------------------
# PLOT 1: fig_13_electron_pt_with_eta_cut.pdf (1x2 Panel)
# -----------------------------------------------------------------------------
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.8), constrained_layout=True)

# --- Panel 1: 1D Distribution of e- and e+ under |eta| < 0.9 ---
bins_p = np.linspace(0.0, 2.2, 56)
h_em, _ = np.histogram(em_pt_b[pair_eta_b], bins=bins_p)
h_ep, _ = np.histogram(ep_pt_b[pair_eta_b], bins=bins_p)
max_h = max(np.max(h_em), np.max(h_ep))

ax1.hist(em_pt_b[pair_eta_b], bins=bins_p, histtype='step', lw=2.2, color='#004488',
         label=r'Daughter $e^-$ ($|\eta_{e^\pm}| < 0.9$)')
ax1.hist(ep_pt_b[pair_eta_b], bins=bins_p, histtype='step', lw=2.2, color='#EE7733', ls='--',
         label=r'Daughter $e^+$ ($|\eta_{e^\pm}| < 0.9$)')

# Markers
ax1.axvline(0.20, color='#CC3311', lw=1.8, ls=':', label=r'STAR Cut C5 ($p_T > 0.20\text{ GeV}/c$)')
ax1.axvline(0.30, color='#EE3377', lw=1.6, ls='-.', label=r'BEMC Threshold ($p_T > 0.30\text{ GeV}/c$)')
ax1.axvline(0.73, color='#009988', lw=1.8, ls='-', label=r'Kinematic Edge ($p_T^{\min} = 0.73\text{ GeV}/c$)')

ax1.set_xlim(0.0, 2.2)
ax1.set_ylim(0, max_h * 1.38)
ax1.set_xlabel(r'Daughter Lepton Transverse Momentum $p_T^e$ [$\text{GeV}/c$]')
ax1.set_ylabel(r'Events / $40\text{ MeV}/c$')
ax1.grid(True, alpha=0.3)

# 2-line borderless text at top-left
ax1.text(0.04, 0.94, r'$\mathbf{Sartre\ 2}$ (bSat HMPZ), $\sqrt{s} = 510\text{ GeV}$' + '\n' +
         r'Pair Acceptance: $|\eta_{e^-}| < 0.9$ and $|\eta_{e^+}| < 0.9$',
         transform=ax1.transAxes, fontsize=11, va='top')

ax1.legend(loc='upper right', frameon=False, fontsize=9.5)
ax1.tick_params(axis='both', which='major', length=7, width=1)
ax1.tick_params(axis='both', which='minor', length=4, width=1)

# --- Panel 2: 2D Correlation (pT(e-) vs pT(e+)) under |eta| < 0.9 ---
h2 = ax2.hist2d(em_pt_b[pair_eta_b], ep_pt_b[pair_eta_b], bins=[45, 45], range=[[0.0, 2.2], [0.0, 2.2]],
                cmap='viridis', norm=LogNorm(vmin=1, vmax=350))
cb = fig.colorbar(h2[3], ax=ax2, pad=0.02)
cb.set_label(r'Counts / bin', fontsize=10)

# Cut lines
ax2.axvline(0.20, color='#CC3311', lw=2.0, ls='--')
ax2.axhline(0.20, color='#CC3311', lw=2.0, ls='--', label=r'STAR Cut C5 ($p_T > 0.20\text{ GeV}/c$)')
ax2.axvline(0.73, color='#009988', lw=1.5, ls=':')
ax2.axhline(0.73, color='#009988', lw=1.5, ls=':', label=r'Kinematic Edge ($0.73\text{ GeV}/c$)')

ax2.set_xlim(0.0, 2.2)
ax2.set_ylim(0.0, 2.2)
ax2.set_xlabel(r'Electron Transverse Momentum $p_T^{e^-}$ [$\text{GeV}/c$]')
ax2.set_ylabel(r'Positron Transverse Momentum $p_T^{e^+}$ [$\text{GeV}/c$]')
ax2.grid(True, alpha=0.3)

# 2-line borderless text at top-left
ax2.text(0.04, 0.94, r'$\mathbf{Sartre\ 2}$ (bSat HMPZ), $\sqrt{s} = 510\text{ GeV}$' + '\n' +
         r'Pair Acceptance: $|\eta_{e^-}| < 0.9$ and $|\eta_{e^+}| < 0.9$',
         transform=ax2.transAxes, fontsize=11, va='top', color='white')

ax2.legend(loc='lower right', frameon=True, facecolor='black', edgecolor='none', labelcolor='white', fontsize=9.5)
ax2.tick_params(axis='both', which='major', length=7, width=1)
ax2.tick_params(axis='both', which='minor', length=4, width=1)

fig.savefig(FIG_DIR / "fig_13_electron_pt_with_eta_cut.pdf", bbox_inches='tight')
fig.savefig(FIG_DIR / "fig_13_electron_pt_with_eta_cut.png", dpi=200, bbox_inches='tight')
plt.close(fig)
print("Saved fig_13_electron_pt_with_eta_cut.pdf and .png")

# -----------------------------------------------------------------------------
# PLOT 2: fig_14_cross_section_vs_pt_cut.pdf
# -----------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(8.5, 6))

ax.plot(df_scan["pT_cut"], df_scan["sigma_cent_b"], color="#004488", lw=2.5,
        label=r'Central $\sigma_{\mathrm{fid}}$: Sartre 2 $\mathbf{bSat}$')
ax.plot(df_scan["pT_cut"], df_scan["sigma_cent_nb"], color="#CC3311", lw=2.2, ls="--",
        label=r'Central $\sigma_{\mathrm{fid}}$: Sartre 2 $\mathbf{bNonSat}$')
ax.plot(df_scan["pT_cut"], df_scan["sigma_rp_b"], color="#009988", lw=2.0, ls="-.",
        label=r'Tagged RP: Sartre 2 $\mathbf{bSat}$')
ax.plot(df_scan["pT_cut"], df_scan["sigma_rp_nb"], color="#EE7733", lw=2.0, ls=":",
        label=r'Tagged RP: Sartre 2 $\mathbf{bNonSat}$')

# Mark the plateau region
ax.axvspan(0.0, 0.73, color="#009988", alpha=0.10, label=r'Plateau: 100% Retained ($p_T^{\min} \leq 0.73\text{ GeV}/c$)')
ax.axvline(0.20, color="#CC3311", lw=1.5, ls="--", label=r'STAR Cut C5 ($p_T > 0.20\text{ GeV}/c$)')

max_cs = df_scan["sigma_cent_nb"].max()
ax.set_ylim(0, max_cs * 1.38)
ax.set_xlim(0.0, 1.45)
ax.set_xlabel(r'Minimum Lepton Cut $p_T^{\min}$ [$\text{GeV}/c$]')
ax.set_ylabel(r'Fiducial Cross Section $\sigma$ [pb]')
ax.grid(True, alpha=0.3)

# 2-line borderless text at top-left
ax.text(0.04, 0.94, r'$\mathbf{Sartre\ 2}$ (HMPZ), $\sqrt{s} = 510\text{ GeV}$' + '\n' +
        r'Central Acceptance: $|\eta_{e^\pm}| < 0.9$ and $p_T^e > p_T^{\min}$',
        transform=ax.transAxes, fontsize=12, va='top')

ax.legend(loc='upper right', frameon=False, fontsize=9.5)
ax.tick_params(axis='both', which='major', length=7, width=1)
ax.tick_params(axis='both', which='minor', length=4, width=1)

fig.savefig(FIG_DIR / "fig_14_cross_section_vs_pt_cut.pdf", bbox_inches='tight')
fig.savefig(FIG_DIR / "fig_14_cross_section_vs_pt_cut.png", dpi=200, bbox_inches='tight')
plt.close(fig)
print("Saved fig_14_cross_section_vs_pt_cut.pdf and .png")

# Print summary table
key_pts = [0.0, 0.15, 0.20, 0.30, 0.50, 0.70, 0.75, 0.80, 0.90, 1.00, 1.10, 1.20, 1.30]
sub_df = df_scan[np.isclose(df_scan["pT_cut"].values[:, None], key_pts, atol=0.015).any(axis=1)].copy()
sub_df["Drop vs 0.0 [%]"] = (1.0 - sub_df["ratio_to_nocut_b"]) * 100.0

print("\n=== Granular Cross-Section Table vs pT Cut ===")
print(sub_df[["pT_cut", "N_b", "sigma_cent_b", "dsigma_dy_b", "sigma_rp_b", "sigma_cent_nb", "Drop vs 0.0 [%]"]].to_string(index=False))
