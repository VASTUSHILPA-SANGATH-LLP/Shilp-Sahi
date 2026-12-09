# Shilp Sahi — NBC 2026 BIM Compliance Add-On for Archicad

Native C++ / Rust Archicad Add-On (Archicad 27, 28, and 29 on Windows and macOS) that extracts live 3D/2D BIM geometry directly via `ACAPI_*`, evaluates 86 National Building Construction Standards (NBC 2026 / SP 7) rules, highlights non-compliant elements in Archicad, and exports Audit PDF and Excel reports.

---

## Installation

### Windows (Archicad 29 — One-Click Installer)
1. Download **`ShilpSahi_Installer.exe`** from the [GitHub Releases](../../releases) page.
2. Close Archicad.
3. Run `ShilpSahi_Installer.exe` — it installs `ShilpSahi_AC29.apx` into Archicad's `Add-Ons` folder and seeds the pre-indexed `nbc_checker.db` database (`%LOCALAPPDATA%\ShilpSahi\`).
4. Launch Archicad and open **Shilp Sahi > Open Compliance Palette** from the top menu bar.

### Windows (Manual `.apx` for Archicad 27 / 28 / 29)
1. Download the matching `ShilpSahi_AC27.apx`, `ShilpSahi_AC28.apx`, or `ShilpSahi_AC29.apx` from [GitHub Releases](../../releases).
2. Copy the `.apx` file into your Archicad `Add-Ons` directory (for example, `C:\Program Files\Graphisoft\Archicad 29\Add-Ons\`).
3. Copy `data/nbc_checker.db` into `%LOCALAPPDATA%\ShilpSahi\nbc_checker.db`.
4. Launch Archicad.

### macOS (Archicad 27 / 28 / 29)
1. Download **`ShilpSahi-AC27-macOS.zip`**, **`ShilpSahi-AC28-macOS.zip`**, or **`ShilpSahi-AC29-macOS.zip`** from [GitHub Releases](../../releases) and unzip it.
2. Copy `ShilpSahi_AC*.bundle` into `/Applications/Graphisoft/Archicad <version>/Add-Ons/`.
3. Copy `nbc_checker.db` into `~/Library/Application Support/ShilpSahi/nbc_checker.db`.
4. If macOS Gatekeeper blocks the unsigned bundle on first launch, allow it in **System Settings > Privacy & Security** or run:
   ```bash
   xattr -dr com.apple.quarantine "/Applications/Graphisoft/Archicad 29/Add-Ons/ShilpSahi_AC29.bundle"
   ```
5. Launch Archicad and open **Shilp Sahi > Open Compliance Palette**.

---

## Usage

1. Open your `.pln` project in Archicad (works in both full and `-DEMO` mode).
2. Go to **New check**, click **Extract BIM**, review extracted parameters and occupancy profile, and fill any unmodeled inputs if needed.
3. Click **Run Check** to evaluate applicable NBC 2026 rules.
4. In **Results**, inspect findings, click **Select** to zoom to and highlight elements in Archicad (with automatic story switching in Floor Plan view), and export **Excel** or **Audit PDF**.
5. Optional: in **Settings**, paste a local/network path to `sp7_2026_nbc.pdf` to render original NBC pages inside **Source viewer** (all 8,413 indexed clauses already work offline from `nbc_checker.db` without the PDF).

---

## Building from Source

### Prerequisites
- Rust toolchain (`cargo`)
- CMake (`3.16+`) and Python 3
- Graphisoft Archicad API Development Kit (`27.6003`, `28.4001`, or `29.3100`)
- Windows: Visual Studio 2022 (`v143` for AC29; `v142` + Windows 10/11 SDK `10.0.22621.0` or `10.0.20348.0` for AC27/AC28)
- macOS: Xcode Command Line Tools

### Build Steps
```powershell
# 1. Build the Rust static core
cargo test --release --manifest-path core/Cargo.toml
cargo build --release --manifest-path core/Cargo.toml

# 2. Configure and build the Archicad C++ Add-On
cmake -S addon -B build -DAC_API_DEVKIT_DIR="C:/path/to/API.Development.Kit.WIN.29.3100"
cmake --build build --config Release

# 3. (Windows) Build the one-click installer
cargo build --release --manifest-path installer/Cargo.toml
```

---

## Repository Layout

- `core/` — Rust static library (`shilp_sahi_core`): SQLite store, NBC 2026 rule engine (including `table_lookup` evaluator), Excel/PDF exporters, and C FFI.
- `addon/` — Native Archicad C++ Add-On (`BimExtractor`, `ArchicadActions`, `Palette`, `PdfRenderer`).
- `frontend/` — Docked WebView2/WKWebView palette UI (`New check`, `Results`, `Reports`, `Rule library`, `Formulas`, `Notepad`, `Source viewer`, `Settings`, `Help`).
- `installer/` — One-click Windows installer (`ShilpSahi_Installer.exe`).
- `data/` — Pre-indexed NBC 2026 clause database (`nbc_checker.db`), rule definitions, and lookup tables.
- `.github/workflows/build-addon.yml` — Automated Windows + macOS builds (AC27–AC29) and GitHub Releases.

*(The earlier standalone Python/Tapir web app is preserved on the `standalone-web-app` branch.)*
