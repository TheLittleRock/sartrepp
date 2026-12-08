# Setup & Installation of GRANIITTI v1.5 for J/ψ Photoproduction at √s = 510 GeV

**Author**: **Štěpán Skalka**  
*Faculty of Nuclear Sciences and Physical Engineering, Czech Technical University in Prague*  

[![Pages](https://img.shields.io/badge/GitHub%20Pages-Live%20Book-059669)](https://TheLittleRock.github.io/sartrepp/)

---

## Executive Summary & Physics Context

This document describes the complete, self-contained installation and runtime setup of the **GRANIITTI v1.5** Monte Carlo event generator (*Mikael Mieskolainen*, CERN; [github.com/mieskolainen/graniitti](https://github.com/mieskolainen/graniitti)) inside the shared thesis repository (`sartrepp/`).

Adding GRANIITTI v1.5 alongside **Sartre 2** and **STARlight** extends our study of central exclusive $J/\psi \rightarrow e^+e^-$ photoproduction in $p+p$ Ultra-Peripheral Collisions at RHIC ($\sqrt{s} = 510\text{ GeV}$) with physics capabilities unavailable in the other two generators:
1. **Two independent exclusive photoproduction amplitudes** inside one framework: the HERA-tuned Regge **General Pomeron (`GP[RES]`)** model and the perturbative two-gluon **JMRT (`ygg[jpsi]`)** model driven by `LHAPDF6` gluon PDFs.
2. **Event-by-event 2D eikonal gap-survival screening (`LOOPSCREEN`)**, which computes absorptive soft proton-proton rescattering numerically and shifts forward proton transverse momenta.
3. **Elastic, single-, and double-proton dissociation (`NSTARS = 0, 1, 2`)** with internal (`cylinder`) or Pythia 8 (`diquark`) forward fragmentation—enabling direct future studies of proton-dissociation leakage past the STAR BBC veto.
4. **Native YFS QED Final-State Radiation (`FSR_QED: "YFS"`)** verified to emit real final-state photons (`PDG 22`) on $J/\psi \rightarrow e^+e^-$ resonance decays.

All GRANIITTI sources, libraries (**HepMC3 3.3.1**, **LHAPDF 6.5.5**, and the `NNPDF31_lo_as_0118` PDF set), and binaries are installed cleanly inside the project directory (`graniitti_src/` and `graniitti_local/`) and wired directly into the existing `.venv/bin/activate` hook—**without** requiring Conda and without modifying `~/.bashrc` or any Sartre 2 files.

---

## Quick-Start (TL;DR)

Assuming you have already cloned `sartrepp` and set up the base `.venv` (see [Sartre Setup & Installation](README.md)), execute the following commands from the repository root to build GRANIITTI v1.5 and run Stage 1:

```bash
# 1. Clone GRANIITTI v1.5 into the repository (gitignored)
git clone --depth 1 https://github.com/mieskolainen/graniitti.git graniitti_src
mkdir -p graniitti_local

# 2. Build bundled HepMC3 3.3.1 (with GRANIITTI's heavy-ion patch) into graniitti_local/HEPMC3
source .venv/bin/activate
export GRANIITTI_IO_PATH="$(pwd)/graniitti_local"
export HEPMC3SYS="$GRANIITTI_IO_PATH/HEPMC3"
export LHAPDFSYS="$GRANIITTI_IO_PATH/LHAPDF"

tar -xzf graniitti_src/install/HepMC3-3.3.1.tar.gz -C /tmp
cd /tmp/HepMC3-3.3.1
patch -p1 < "$OLDPWD/graniitti_src/install/hepmc3-heavy-ion.patch"
cmake -S . -B build \
    -DCMAKE_INSTALL_PREFIX="$HEPMC3SYS" \
    -DHEPMC3_ENABLE_ROOTIO=OFF \
    -DHEPMC3_ENABLE_PYTHON=ON \
    -DHEPMC3_PYTHON_VERSIONS="$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
cmake --build build -j$(nproc) && cmake --install build
cd "$OLDPWD" && rm -rf /tmp/HepMC3-3.3.1

# 3. Build bundled LHAPDF 6.5.5 into graniitti_local/LHAPDF
tar -xzf graniitti_src/install/LHAPDF-6.5.5.tar.gz -C /tmp
cd /tmp/LHAPDF-6.5.5
./configure --prefix="$LHAPDFSYS" PYTHON="$(which python3)"
make -j$(nproc) && make install
cd "$OLDPWD" && rm -rf /tmp/LHAPDF-6.5.5

# 4. Download the NNPDF31_lo_as_0118 PDF set required by the ygg[jpsi] model
"$LHAPDFSYS/bin/lhapdf" install NNPDF31_lo_as_0118

# 5. Append GRANIITTI environment hooks to .venv/bin/activate (see Section 2.3)
#    and install pyhepmc into .venv for fast Python HepMC3 parsing
pip install pyhepmc

# 6. Compile GRANIITTI v1.5 (C++20, native CPU vectorization, no ROOT/libtorch required)
source .venv/bin/activate
cd graniitti_src
cmake -S . -B build \
    -DCMAKE_BUILD_TYPE=Release \
    -DMARCH=native \
    -DWITH_ROOT=OFF \
    -DWITH_LIBTORCH=OFF
cmake --build build -j8
./bin/gr --help
cd ..

# 7. Run a Stage 1 steering card (always invoke from inside graniitti_src/ so modeldata/ resolves)
cd graniitti_src
./bin/gr -i ../simulation/graniitti/star510_gp_el_screen.json
cd ..

# 8. Convert HepMC3 output to compact .npz arrays for fast Jupyter analysis
python3 scripts/hepmc3_to_npz.py data/graniitti/stage1/*.hepmc3
```

---

## 1. System Requirements & Verified Build Environment

GRANIITTI v1.5 is written in modern **C++20** and relies heavily on multithreaded CPU vectorization (`-march=native`). Unlike Sartre 2, the core GRANIITTI event generator (`./bin/gr`) does **not** depend on CERN ROOT or Pythia 8 at compile time; its only mandatory external C++ libraries are **HepMC3** and **LHAPDF6**.

### Verified Reference Environment (`@Homole`)

| Component | Verified Version / Details |
| :--- | :--- |
| **Operating System** | Ubuntu 26.04 LTS (`Linux 7.0.0-34-generic x86_64`) |
| **CPU** | AMD Ryzen 9 4900H (8 physical cores / 16 threads, AVX2) |
| **C++ Compiler** | `g++ (Ubuntu 15.2.0-16ubuntu1) 15.2.0` (`-std=c++20 -O3 -DNDEBUG -march=native`) |
| **Build System** | `cmake 4.2.3` (with Precompiled Headers enabled) |
| **GRANIITTI Version** | `v1.500 beta` (`28.09.2026`), commit `63ecff2b72ed16d80d5389955bdd124dd447468b` |
| **HepMC3** | `3.3.1` (bundled tarball + `hepmc3-heavy-ion.patch`) |
| **LHAPDF** | `6.5.5` (bundled tarball + `NNPDF31_lo_as_0118` PDF grid) |
| **Python Environment** | Shared `sartrepp/.venv` (Python `3.14.4`) + `pyhepmc 2.16.1` |
| **GCC 15 Patches Required** | **Zero** — compiled cleanly out of the box (`graniitti_gcc15.patch` logs clean status) |

### System Packages
If starting from a fresh Ubuntu machine, ensure the following packages are present in addition to the Sartre prerequisites:

```bash
sudo apt update && sudo apt install -y \
    build-essential cmake git wget curl zlib1g-dev \
    python3 python3-dev python3-venv python3-pip
```

---

## 2. Step-by-Step Installation Guide

### 2.1 Cloning GRANIITTI & Updating `.gitignore`

Clone the upstream repository into `graniitti_src/` at the root of `sartrepp/`:

```bash
git clone --depth 1 https://github.com/mieskolainen/graniitti.git graniitti_src
```

Make sure large compiled trees, event records, and integration caches stay out of Git version control. The following block is appended to `.gitignore`:

```ini
# GRANIITTI v1.5 directories and event files
graniitti_src/
graniitti_local/
*.hepmc3
*.hepmc2
*.lhe
*.npz
*.vgrid
```

### 2.2 Building Local I/O Dependencies (`graniitti_local/`)

Upstream GRANIITTI ships `install/autoinstall.sh`, which defaults to installing into `$HOME/local`. To keep our repository completely self-contained (mirroring `root_install/`, `pythia8_install/`, and `sartre_install/`), we override `GRANIITTI_IO_PATH` to `graniitti_local/` inside `sartrepp/`.

#### HepMC3 3.3.1
GRANIITTI bundles `graniitti_src/install/HepMC3-3.3.1.tar.gz` together with a small patch (`hepmc3-heavy-ion.patch`). Build it with ROOT I/O disabled so it stays decoupled from ROOT's C++23 ABI:

```bash
source .venv/bin/activate
export GRANIITTI_IO_PATH="$(pwd)/graniitti_local"
export HEPMC3SYS="$GRANIITTI_IO_PATH/HEPMC3"

tar -xzf graniitti_src/install/HepMC3-3.3.1.tar.gz -C /tmp
cd /tmp/HepMC3-3.3.1
patch -p1 < "$OLDPWD/graniitti_src/install/hepmc3-heavy-ion.patch"
cmake -S . -B build \
    -DCMAKE_INSTALL_PREFIX="$HEPMC3SYS" \
    -DHEPMC3_ENABLE_ROOTIO=OFF \
    -DHEPMC3_ENABLE_PYTHON=ON
cmake --build build -j$(nproc)
cmake --install build
cd "$OLDPWD" && rm -rf /tmp/HepMC3-3.3.1
```

#### LHAPDF 6.5.5 & Gluon PDF Set
The perturbative two-gluon photoproduction amplitude (`ygg[jpsi]`) evaluates proton gluon distributions through LHAPDF6. Build the bundled tarball and install `NNPDF31_lo_as_0118` (the exact PDF set specified in GRANIITTI's photoproduction reference steering cards):

```bash
export LHAPDFSYS="$GRANIITTI_IO_PATH/LHAPDF"

tar -xzf graniitti_src/install/LHAPDF-6.5.5.tar.gz -C /tmp
cd /tmp/LHAPDF-6.5.5
./configure --prefix="$LHAPDFSYS" PYTHON="$(which python3)"
make -j$(nproc) && make install
cd "$OLDPWD" && rm -rf /tmp/LHAPDF-6.5.5

# Download NNPDF31_lo_as_0118 into graniitti_local/LHAPDF/share/LHAPDF/
"$LHAPDFSYS/bin/lhapdf" install NNPDF31_lo_as_0118
```

### 2.3 Extending the Shared Python Virtual Environment (`.venv`)

Rather than maintaining a separate Conda installation, we extend the existing `sartrepp/.venv` with `pyhepmc` (fast C++-backed Python reader for HepMC3 event files) and append relative-path environment hooks to `.venv/bin/activate`:

```bash
source .venv/bin/activate
pip install pyhepmc
python3 -c "import pyhepmc; print('pyhepmc:', pyhepmc.__version__)"
```

Append the following block at the bottom of `.venv/bin/activate` (immediately after the existing `# Sartre 2 Configuration` block, reusing `$_PROJ_ROOT`):

```bash
# GRANIITTI v1.5 Configuration
export GRANIITTI_DIR="$_PROJ_ROOT/graniitti_src"
export GRANIITTI_IO_PATH="$_PROJ_ROOT/graniitti_local"
export HEPMC3SYS="$GRANIITTI_IO_PATH/HEPMC3"
export LHAPDFSYS="$GRANIITTI_IO_PATH/LHAPDF"
export PATH="$GRANIITTI_DIR/bin:$HEPMC3SYS/bin:$LHAPDFSYS/bin:$PATH"
export LD_LIBRARY_PATH="$GRANIITTI_DIR/lib:$HEPMC3SYS/lib:$HEPMC3SYS/lib64:$LHAPDFSYS/lib:$LHAPDFSYS/lib64:$LD_LIBRARY_PATH"
```

Verify that re-sourcing `.venv/bin/activate` exposes all variables cleanly:

```bash
deactivate 2>/dev/null || true
source .venv/bin/activate
echo "GRANIITTI_DIR=$GRANIITTI_DIR"
echo "HEPMC3SYS=$HEPMC3SYS"
echo "LHAPDFSYS=$LHAPDFSYS"
```

### 2.4 Compiling GRANIITTI v1.5

With `.venv` active, configure and build GRANIITTI using CMake:

```bash
cd graniitti_src
cmake -S . -B build \
    -DCMAKE_BUILD_TYPE=Release \
    -DMARCH=native \
    -DWITH_ROOT=OFF \
    -DWITH_LIBTORCH=OFF
cmake --build build -j8
```

| CMake Option | Value | Purpose |
| :--- | :--- | :--- |
| `-DCMAKE_BUILD_TYPE` | `Release` | Enables `-O3 -DNDEBUG` optimization for VEGAS & screening loop throughput. |
| `-DMARCH` | `native` | Targets the local CPU instruction set (AVX2 on Ryzen 9). Use `x86-64-v3` if building portable binaries for a heterogeneous cluster like STAR HTCondor. |
| `-DWITH_ROOT` | `OFF` | Skips optional legacy C++/ROOT analysis tools; all modern plotting and analysis are done in Python (`pyhepmc` + `numpy` + `mplhep`). |
| `-DWITH_LIBTORCH` | `OFF` | Uses GRANIITTI's standalone CPU VEGAS/NEUROJAC kernels without requiring PyTorch C++ headers. |

On `@Homole` (8 threads), the full compilation finishes in **5 min 41 s** wall-clock time (`40m 12s` user CPU) and installs the executables (`gr`, `xscan`, `minbias`, `hepmc3tolhe`) directly into `graniitti_src/bin/`.

Test the compiled binary:

```bash
./bin/gr --help
```

> **Note on GCC 15.2.0 Compatibility:** Unlike Sartre 2 (which required `sartre2_modern_gcc_patches.patch`), GRANIITTI v1.5 compiled under Ubuntu 26.04 / `g++ 15.2.0` with **zero source-code patches**. This verification is recorded in `graniitti_gcc15.patch` and `data/graniitti/install_report.txt`.

---

## 3. Verification Smoke Tests

Before launching full Stage 1 production, two quick verification checks should be run from `graniitti_src/`:

### 3.1 Reference LHCb 7 TeV Benchmark
Verify the upstream `icepack` $J/\psi \rightarrow \mu^+\mu^-$ benchmark:

```bash
cd graniitti_src
./bin/gr -i icepack/PHOTOPROD/LHCb_1277076/jpsi/gencard.json \
    -w true -l true -n 10000 \
    -o ../data/graniitti/smoke/lhcb_benchmark
```
* **Verified result:** $\sigma = 670.1 \pm 2.9\text{ pb}$ ($6.701 \times 10^{-10}\text{ barn}$, consistent with LHCb 7 TeV fiducial $J/\psi \rightarrow \mu^+\mu^-$ expectations).

### 3.2 YFS QED Final-State Radiation (FSR) Check
Mikael Mieskolainen noted that GRANIITTI v1.5's internal YFS QED FSR module (`"RADIATIVE": {"ISR_QED": "none", "FSR_QED": "YFS"}`) was designed for direct lepton pairs and needed confirmation on resonance decays. Running 5,000 events at $\sqrt{s} = 510\text{ GeV}$ confirmed:
* **`GP[RES]`:** `2,761` final-state photons (`PDG 22`, status `1`) emitted across 5,000 events.
* **`ygg[jpsi]`:** `2,709` final-state photons (`PDG 22`, status `1`) emitted across 5,000 events.
* **Verdict:** YFS QED FSR **is active on $J/\psi \rightarrow e^+e^-$ resonance decays**, producing a physical low-mass radiative tail below $3.097\text{ GeV}/c^2$ (inspected in the Stage 1 analysis notebook).

---

## 4. Running Stage 1 Elastic Baseline Simulations

> **Important Working-Directory Rule:** Always execute `./bin/gr` **from inside `graniitti_src/`**. GRANIITTI resolves its built-in physics database (`modeldata/TUNE0/*.json`) relative to the current working directory.

All four Stage 1 steering cards live in `simulation/graniitti/`:

| Steering Card | Physics Model | Screening (`LOOPSCREEN`) | Wall-Clock Time (200k events) |
| :--- | :--- | :---: | :---: |
| `simulation/graniitti/star510_gp_el_noscreen.json` | `GP[RES]<F> -> e+ e- @RES{jpsi:1}` | `false` | `10.3 s` |
| `simulation/graniitti/star510_gp_el_screen.json` | `GP[RES]<F> -> e+ e- @RES{jpsi:1}` | `true` | `47.6 s` |
| `simulation/graniitti/star510_ygg_el_noscreen.json` | `ygg[jpsi]<F> -> e+ e-` | `false` | `28.2 s` |
| `simulation/graniitti/star510_ygg_el_screen.json` | `ygg[jpsi]<F> -> e+ e-` | `true` | `14m 36.8s` |

Run all four Stage 1 simulations and convert their `.hepmc3` files into fast `.npz` caches for the Jupyter analysis notebook:

```bash
source .venv/bin/activate
mkdir -p data/graniitti/stage1

cd graniitti_src
for card in \
    ../simulation/graniitti/star510_gp_el_noscreen.json \
    ../simulation/graniitti/star510_gp_el_screen.json \
    ../simulation/graniitti/star510_ygg_el_noscreen.json \
    ../simulation/graniitti/star510_ygg_el_screen.json
do
    name=$(basename "$card" .json)
    ./bin/gr -i "$card" | tee "../data/graniitti/stage1/${name}.log"
done
cd ..

# Pre-extract kinematics, weights, Mandelstam |t|, and HX/CS polarization angles (~12 s/file)
python3 scripts/hepmc3_to_npz.py data/graniitti/stage1/*.hepmc3
```

### Useful CLI Overrides for `./bin/gr`
You do not need to edit a JSON card just to run a quick test—any common steering option can be overridden on the command line:
* `-i <card.json>`: Path to the steering card.
* `-n <NEVENTS>`: Override number of events (e.g., `-n 10000` for a 5-second test).
* `-w <true|false>`: Toggle weighted (`true`) vs. unweighted (`false`) generation.
* `-l <true|false>`: Toggle the eikonal gap-survival screening loop (`LOOPSCREEN`).
* `-o <output_prefix>`: Override the output path prefix.

---

## 5. GRANIITTI Asset Inventory Inside `sartrepp/`

```text
sartrepp/
├── graniitti_src/                       # Upstream GRANIITTI v1.5 source & compiled bin/gr (gitignored)
├── graniitti_local/                     # Self-contained HepMC3 3.3.1 + LHAPDF 6.5.5 + PDFs (gitignored)
├── graniitti_gcc15.patch                # Clean GCC 15.2.0 / C++20 verification record
├── simulation/
│   └── graniitti/                       # Tracked Stage 1 steering cards (.json)
│       ├── star510_gp_el_noscreen.json
│       ├── star510_gp_el_screen.json
│       ├── star510_ygg_el_noscreen.json
│       └── star510_ygg_el_screen.json
├── scripts/
│   └── hepmc3_to_npz.py                 # Fast pyhepmc -> compressed NumPy (.npz) converter
├── data/
│   └── graniitti/
│       ├── install_report.txt           # Full build, smoke-test & Stage 1 audit log
│       ├── smoke/                       # LHCb benchmark & YFS FSR verification files
│       └── stage1/                      # 200k-event Stage 1 .hepmc3, .npz, .vgrid & .log files
└── book/
    ├── graniitti_README.md              # This setup & installation guide
    └── graniitti_elastic_baseline.ipynb # Stage 1 physics guide, steering card & analysis plots
```
