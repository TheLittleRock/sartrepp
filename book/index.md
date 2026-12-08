# Analysis of J/ψ Photoproduction in p+p Collisions at √s = 510 GeV

**Author**: **Štěpán Skalka**  
*Faculty of Nuclear Sciences and Physical Engineering, Czech Technical University in Prague*  

<div class="figure-adaptive-pair" style="text-align: center; margin: 1.5rem auto; max-width: 720px;">
  <img src="_static/figures/fig_1_5_jpsi_qcd_light.svg" class="only-light" style="width: 100%; margin: 0 auto; display: block;" alt="J/psi photoproduction in QCD" />
  <img src="_static/figures/fig_1_5_jpsi_qcd_dark.svg" class="only-dark" style="width: 100%; margin: 0 auto; display: block;" alt="J/psi photoproduction in QCD" />
</div>

## Welcome to the Project Companion & Documentation

This book documents the Monte Carlo simulation, analysis, and embedding preparation for **Central Exclusive Photoproduction of $J/\psi \rightarrow e^+e^-$ in proton-proton ($p+p$) Ultra-Peripheral Collisions (UPCs)** at the Relativistic Heavy Ion Collider (RHIC), $\sqrt{s} = 510\text{ GeV}$.

This research builds upon the RHIC Run 17 STAR experimental analysis and STARlight simulations performed in the Diploma Thesis of **Michal Vranovský**, *"Study of photoproduction of $J/\psi$ in $p+p$ collisions at $510\text{ GeV}$"*, and compares STAR data against two independent modern Monte Carlo frameworks: **Sartre 2** (QCD Color Dipole Model) and **GRANIITTI v1.5** (General Pomeron & Perturbative Two-Gluon / Eikonal Screening).

### Book Organization

The book is organized into three parts:

#### Part 1: Sartre 2 Simulation
- **[Sartre Setup & Installation](README.md)**: How to install Sartre 2, CERN ROOT, and Pythia 8 and run the simulation.
- **[Sartre Setup Fix](sartre_upc_kinematic_fix.md)**: Code modifications and kinematic fixes required to run Sartre 2 in $p+p$ UPC mode.
- **[Sartre J/ψ Simulation](sartre_simulation_analysis_and_plots.ipynb)**: Main Jupyter Notebook documenting the Sartre 2 simulation (`bSat` & `bNonSat`), kinematics plots, Roman Pot acceptance, and cross-section comparison.
- **[Sartre to STARlight (TX) Conversion](sartre_to_starlight_embedding_conversion.ipynb)**: Explains Michal Vranovský's embedding pipeline, the STAR `TX` ASCII format, and our streaming Python converter (`scripts/sartre_to_tx.py`) with live verification plots.

#### Part 2: Graniitti v1.5 Simulation
- **[Graniitti Setup & Installation](graniitti_README.md)**: How to install GRANIITTI v1.5, HepMC3 3.3.1, LHAPDF 6.5.5, and `pyhepmc` inside the shared `.venv` environment on Ubuntu 26.04 / GCC 15.2.0.
- **[Graniitti Stage 1: Elastic J/ψ Baseline](graniitti_elastic_baseline.ipynb)**: Plain-English guide to how GRANIITTI works, provenance of every parameter in our STAR Run 17 steering card, full kinematics plots for `GP[RES]` and `ygg[jpsi]` (with and without eikonal gap-survival screening), polarization & screening diagnostics, and cross-section comparison against STAR data, STARlight, and Sartre 2.

#### Part 3: Official Sartre 2 Documentation
- **[Sartre Interactive Documentation Portal](sartre_docs/01_sartre_html_portal.md)**: Gateway to the original Sartre 2 HTML documentation.
- **[Sartre 2 Generator Overview](sartre_docs/02_sartre_overview.md)**: Embedded original `overview.html`.
- **[Sartre 2 User's Guide](sartre_docs/03_sartre_users_guide.md)**: Embedded original `usersGuide.html`.
- **[Ultra-Peripheral Collisions (UPC) Guide](sartre_docs/04_sartre_upc_guide.md)**: Embedded original `UPCconsiderations.html` documenting UPC mode of Sartre 2.
- **[Sartre Runcard Reference](sartre_docs/05_sartre_runcard_ref.md)**: Embedded original `runcardRef.html` documenting all runcard parameters and their default values.
- **[Sartre Event Record Structure](sartre_docs/06_sartre_event_record.md)**: Embedded original `eventRecord.html` documenting data classes and event record structure of Sartre 2.
- **[Technical Code Modifications & Audit Log](sartre_docs/07_code_modifications_summary.md)**: Detailed report of fixes and optimizations applied to Sartre 2.

---

### Important Parameters Lookup Table

| Parameter | Symbol / Variable | Value | Physical Significance |
| :--- | :--- | :--- | :--- |
| **Collision System** | $p + p$ UPC | $\sqrt{s} = 510\text{ GeV}$ | Protons at $E_{\text{beam}} = 255\text{ GeV}$, Lorentz $\gamma_L = 271.635$ |
| **Decay Channel** | $J/\psi \rightarrow e^+e^-$ | $BR = (5.971 \pm 0.032)\%$ | Clean dilepton signal in STAR TPC/BEMC |
| **Central Acceptance** | Cut C5 | $\vert\eta_e\vert < 0.9$ | STAR central barrel tracking and electron PID |
| **Roman Pot Acceptance** | Cut F2 (Fiducial) | Eq. (4.2), Vranovský Thesis | Detects forward recoiling protons at small angles |
| **STAR Measured Cross Section** | No RP ($\vert\eta_e\vert < 0.9$) | $650 \pm 40\text{ (stat)}^{+70}_{-50}\text{ (sys) pb}$ | STAR measured fiducial cross section in $e^+e^-$ |
| **STAR Measured Cross Section** | With RP (Cut F2) | $77 \pm 5\text{ (stat)}^{+9}_{-7}\text{ (sys) pb}$ | Clean exclusive sample tagged with Roman Pot |
| **STARlight Cross Section** | No RP ($\vert\eta_e\vert < 0.9$) | $40.0\text{ pb}$ | Factor $\sim 16\times$ lower than STAR central data |
| **GRANIITTI v1.5 (`GP[RES]`, Screened)** | No RP / With RP | $44.49 \pm 0.42\text{ pb}$ / $6.03 \pm 0.16\text{ pb}$ | HERA-tuned General Pomeron + eikonal screening ($S^2_{\text{fid}} = 81.5\%$) |
| **GRANIITTI v1.5 (`ygg[jpsi]`, Screened)** | No RP / With RP | $42.24 \pm 0.39\text{ pb}$ / $5.85 \pm 0.15\text{ pb}$ | Perturbative 2-gluon (JMRT) + eikonal screening ($S^2_{\text{fid}} = 81.6\%$) |
| **Sartre 2 Total Cross Section** | `bSat_HMPZ` | $35.13\text{ nb}$ ($2097.7\text{ pb}$ in $e^+e^-$) | Color Dipole Model prediction (raw unpatched UPC FFT) |
| **Sartre 2 Total Cross Section** | `bNonSat_HMPZ` | $39.28\text{ nb}$ ($2345.5\text{ pb}$ in $e^+e^-$) | Non-saturation Color Dipole Model (raw unpatched UPC FFT) |

---
