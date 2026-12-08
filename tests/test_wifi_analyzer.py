"""Tests for Wi-Fi parsers, channel overlap congestion scoring, HTML reports, and API/CLI."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from typer.testing import CliRunner

from wifi_channel_analyzer.cli import app as cli_app
from wifi_channel_analyzer.services.analyzer import analyze_wifi_networks
from wifi_channel_analyzer.services.charts import write_html_report
from wifi_channel_analyzer.services.scanner import (
    generate_sample_scan,
    parse_airport_output,
    parse_netsh_wlan_output,
    parse_nmcli_output,
)
from wifi_channel_analyzer.web import create_web_app


def test_parsers_support_netsh_nmcli_and_airport() -> None:
    netsh_text = """
SSID 1 : CorpWiFi
    Network type            : Infrastructure
    Authentication          : WPA2-Personal
    Encryption              : CCMP
    BSSID 1                 : aa:bb:cc:dd:ee:01
         Signal             : 90%
         Radio type         : 802.11ax
         Channel            : 11
"""
    nets = parse_netsh_wlan_output(netsh_text)
    assert len(nets) == 1
    assert nets[0].ssid == "CorpWiFi"
    assert nets[0].channel == 11
    assert nets[0].band == "2.4GHz"
    assert nets[0].signal_pct == 90

    nmcli_text = r"Home5G:AA\:BB\:CC\:11\:22\:33:149:74:WPA3"
    n2 = parse_nmcli_output(nmcli_text)
    assert len(n2) == 1
    assert n2[0].band == "5GHz"
    assert n2[0].channel == 149

    airport_text = (
        "                            SSID BSSID             RSSI CHANNEL HT CC SECURITY\n"
        "                        StudioNet 11:22:33:44:55:66 -55  36      Y  US WPA2(PSK)\n"
    )
    n3 = parse_airport_output(airport_text)
    assert len(n3) == 1
    assert n3[0].ssid == "StudioNet"
    assert n3[0].signal_pct == 90


def test_congestion_scorer_picks_clear_channel_and_flags_security(tmp_path: Path) -> None:
    nets = generate_sample_scan()
    report = analyze_wifi_networks(nets)

    # Channel 6 and overlapping 5/7 are crowded in sample data; Ch 11 is clear!
    assert report.recommended_24ghz == 11
    # Channel 36 and 40 are occupied; 44+ are completely clear
    assert report.recommended_5ghz in {44, 48, 149, 153, 157, 161, 165}
    assert len(report.security_warnings) == 2

    out_html = write_html_report(report, tmp_path / "wifi.html")
    content = out_html.read_text(encoding="utf-8")
    assert "<svg" in content
    assert "HomeFiber_5G" in content


def test_web_api_and_cli() -> None:
    client = TestClient(create_web_app(use_sample_fallback=True))
    assert client.get("/").status_code == 200
    scan_json = client.get("/api/scan", params={"sample": True}).json()
    assert scan_json["recommended_24ghz"] == 11

    parsed = client.post(
        "/api/parse",
        json={"text": r"CoffeeNet:aa\:11\:22\:33\:44\:55:6:80:Open"},
    ).json()
    assert len(parsed["networks"]) == 1
    assert len(parsed["security_warnings"]) == 1

    runner = CliRunner()
    res = runner.invoke(cli_app, ["scan", "--sample"])
    assert res.exit_code == 0
    assert "Best 2.4 GHz: Ch 11" in res.output
