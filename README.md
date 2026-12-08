# wifi-channel-analyzer

[![CI](https://github.com/Ruzen05/wifi-channel-analyzer/actions/workflows/ci.yml/badge.svg)](https://github.com/Ruzen05/wifi-channel-analyzer/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

A cross-platform Wi-Fi channel analyzer that surveys nearby 2.4 GHz and 5 GHz access points, models both co-channel and adjacent-channel overlap congestion, audits security posture (Open/WEP vs WPA2/WPA3), recommends optimal channels, and exports interactive SVG/HTML dashboards.

## Architecture

```mermaid
flowchart LR
    Adapter["System Wi-Fi Adapter (netsh / nmcli) or File/Sample"] --> Parser["Normalized WifiNetwork Parser"]
    Parser --> Scorer["2.4 GHz Overlap Kernel & 5 GHz Channel Scorer"]
    Scorer --> Rec["Best Channel Picker (Ch 1/6/11 & UNII)"]
    Scorer --> Charts["Inline SVG Spectrum Charts & HTML Report"]
    Scorer --> CLI["Rich Table CLI & FastAPI Dashboard"]
```

## Features

- **Cross-Platform Survey**: Supports Windows (`netsh wlan show networks mode=bssid`), Linux (`nmcli`), macOS (`airport -s`), offline captured dumps, and built-in sample spectrum generation.
- **2.4 GHz Overlap Kernel**: Accounts for adjacent-channel spectral overlap (`|ch_a - ch_b| < 5`) weighted by AP signal strength when scoring channels 1–11 and selecting among non-overlapping channels `1`, `6`, `11`.
- **Security Posture Audit**: Flags open networks and legacy WEP/TKIP configurations alongside signal strength in `%` and `dBm`.
- **Visual SVG Spectrum**: Interactive HTML/FastAPI spectrum bar chart per band.

## Quickstart

```bash
uv sync --dev

# Analyze your current Wi-Fi adapter (or sample survey with --sample)
uv run wifi-analyzer scan --sample

# Generate an HTML spectrum chart report
uv run wifi-analyzer report reports/wifi.html --sample

# Start the live FastAPI web UI on http://127.0.0.1:8000
uv run wifi-analyzer serve
```

## Running Tests

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest -v
```
