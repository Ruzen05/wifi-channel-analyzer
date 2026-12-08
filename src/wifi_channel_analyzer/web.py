"""FastAPI dashboard and REST API for Wi-Fi channel analysis."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from wifi_channel_analyzer.services.analyzer import analyze_wifi_networks
from wifi_channel_analyzer.services.charts import build_html_report
from wifi_channel_analyzer.services.scanner import (
    generate_sample_scan,
    parse_scan_text,
    scan_system_wifi,
)


class RawScanPayload(BaseModel):
    """Raw Wi-Fi CLI output payload (`netsh`, `nmcli`, or `airport`)."""

    text: str


def create_web_app(use_sample_fallback: bool = True) -> FastAPI:
    """Create the FastAPI Wi-Fi spectrum analyzer web application."""
    app = FastAPI(title="Wi-Fi Channel Analyzer", version="0.1.0")

    def _get_networks() -> list:
        nets = scan_system_wifi()
        if not nets and use_sample_fallback:
            return generate_sample_scan()
        return nets

    @app.get("/", response_class=HTMLResponse)
    def dashboard() -> str:
        report = analyze_wifi_networks(_get_networks())
        return build_html_report(report)

    @app.get("/api/scan")
    def scan_api(sample: bool = False) -> dict[str, object]:
        nets = generate_sample_scan() if sample else _get_networks()
        return analyze_wifi_networks(nets).model_dump(mode="json")

    @app.post("/api/parse")
    def parse_api(payload: RawScanPayload) -> dict[str, object]:
        nets = parse_scan_text(payload.text)
        return analyze_wifi_networks(nets).model_dump(mode="json")

    return app
