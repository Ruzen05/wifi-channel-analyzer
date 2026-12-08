"""SVG spectrum visualization and standalone HTML report exporter."""

from __future__ import annotations

import html
from pathlib import Path

from wifi_channel_analyzer.models import ChannelCongestion, WifiAnalysisReport


def render_spectrum_svg(channels: list[ChannelCongestion], title: str) -> str:
    """Render an inline SVG bar chart of Wi-Fi channel congestion (0-100)."""
    width = 680
    height = 220
    pad_l, pad_r, pad_t, pad_b = 42, 20, 32, 34
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    count = max(len(channels), 1)
    slot_w = plot_w / count
    bar_w = max(14.0, slot_w * 0.62)

    bars: list[str] = []
    for idx, ch in enumerate(channels):
        cx = pad_l + idx * slot_w + (slot_w - bar_w) / 2
        bh = (ch.congestion_score / 100.0) * plot_h
        by = pad_t + (plot_h - bh)
        color = (
            "#22c55e"
            if ch.status == "clear"
            else "#f59e0b"
            if ch.status == "moderate"
            else "#ef4444"
        )
        bars.append(
            f'<rect x="{cx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" '
            f'rx="4" fill="{color}" />'
            f'<text x="{cx + bar_w / 2:.1f}" y="{height - 12}" font-size="11" '
            f'fill="#94a3b8" text-anchor="middle">Ch {ch.channel}</text>'
            f'<text x="{cx + bar_w / 2:.1f}" y="{max(by - 5, 14):.1f}" font-size="10" '
            f'fill="#e2e8f0" text-anchor="middle">{ch.congestion_score:.0f}%</text>'
        )

    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" '
        f'style="background:#0f172a;border-radius:8px">'
        f'<text x="{pad_l}" y="20" font-size="14" font-weight="600" fill="#f8fafc">'
        f"{html.escape(title)}</text>" + "".join(bars) + "</svg>"
    )


def build_html_report(report: WifiAnalysisReport) -> str:
    """Build a standalone HTML dashboard document from a WifiAnalysisReport."""
    svg24 = render_spectrum_svg(report.channels_24ghz, "2.4 GHz Channel Congestion")
    svg5 = render_spectrum_svg(report.channels_5ghz, "5 GHz Channel Congestion")
    rows = "".join(
        f"<tr><td>{html.escape(ap.ssid)}</td><td>{html.escape(ap.bssid)}</td>"
        f"<td>{ap.band}</td><td>Ch {ap.channel}</td>"
        f"<td>{ap.signal_pct}% ({ap.rssi_dbm} dBm)</td>"
        f"<td>{html.escape(ap.security)}</td></tr>"
        for ap in report.networks
    )
    warns = "".join(f"<li>{html.escape(w)}</li>" for w in report.security_warnings)
    if not warns:
        warns = "<li>No insecure Open/WEP access points detected</li>"

    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<title>Wi-Fi Channel Analyzer</title>"
        "<style>body{font-family:system-ui,sans-serif;max-width:1020px;margin:2rem auto;"
        "padding:0 1rem;background:#020617;color:#e2e8f0}.grid{display:grid;"
        "grid-template-columns:1fr 1fr;gap:1rem;margin:1rem 0}.box{background:#0f172a;"
        "padding:1rem;border-radius:8px;border:1px solid #1e293b}table{width:100%;"
        "border-collapse:collapse}th,td{border:1px solid #334155;padding:.55rem;"
        "text-align:left}th{background:#1e293b}</style></head><body>"
        "<h1>Wi-Fi Channel Congestion & Signal Analyzer</h1>"
        "<div class='grid'>"
        "<div class='box'>Recommended 2.4 GHz: "
        f"<strong>Ch {report.recommended_24ghz}</strong></div>"
        "<div class='box'>Recommended 5 GHz: "
        f"<strong>Ch {report.recommended_5ghz}</strong></div>"
        "</div>"
        f"<div class='grid'><div>{svg24}</div><div>{svg5}</div></div>"
        f"<h2>Security Warnings</h2><ul>{warns}</ul>"
        "<h2>Detected Access Points</h2><table><thead><tr><th>SSID</th><th>BSSID</th>"
        "<th>Band</th><th>Channel</th><th>Signal</th><th>Security</th></tr></thead>"
        f"<tbody>{rows}</tbody></table></body></html>"
    )


def write_html_report(report: WifiAnalysisReport, output_path: Path) -> Path:
    """Persist standalone HTML report to disk."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(build_html_report(report), encoding="utf-8")
    return output_path
