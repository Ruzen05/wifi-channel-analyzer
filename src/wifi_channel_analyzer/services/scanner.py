"""Cross-platform Wi-Fi scan parsers (`netsh`, `nmcli`, `airport`) & sample data."""

from __future__ import annotations

import platform
import re
import subprocess
from typing import Literal

from wifi_channel_analyzer.models import WifiNetwork

_BSSID_RE = re.compile(r"([0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5})")


def signal_pct_to_dbm(pct: int) -> int:
    """Convert 0-100 signal quality percentage to approximate RSSI in dBm."""
    clamped = max(0, min(100, pct))
    return int(round((clamped / 2.0) - 100))


def dbm_to_signal_pct(dbm: int) -> int:
    """Convert RSSI dBm (-100..-30) into 0-100 signal quality percentage."""
    if dbm <= -100:
        return 0
    if dbm >= -50:
        return 100
    return int(2 * (dbm + 100))


def channel_to_band_and_freq(channel: int) -> tuple[Literal["2.4GHz", "5GHz", "6GHz"], int]:
    """Infer Wi-Fi band and center frequency (MHz) from IEEE channel number."""
    if 1 <= channel <= 14:
        freq = 2484 if channel == 14 else 2407 + 5 * channel
        return "2.4GHz", freq
    if 32 <= channel <= 177:
        return "5GHz", 5000 + 5 * channel
    return "6GHz", 5950 + 5 * channel


def parse_netsh_wlan_output(text: str) -> list[WifiNetwork]:
    """Parse Windows `netsh wlan show networks mode=bssid` output."""
    networks: list[WifiNetwork] = []
    current_ssid = "<hidden>"
    current_auth = "WPA2"
    pending_bssid: str | None = None
    pending_signal = 50
    pending_channel = 1
    pending_radio = "802.11n"

    def _flush() -> None:
        nonlocal pending_bssid, pending_signal, pending_channel, pending_radio
        if pending_bssid is None:
            return
        band, freq = channel_to_band_and_freq(pending_channel)
        networks.append(
            WifiNetwork(
                ssid=current_ssid,
                bssid=pending_bssid,
                channel=pending_channel,
                band=band,
                frequency_mhz=freq,
                signal_pct=pending_signal,
                rssi_dbm=signal_pct_to_dbm(pending_signal),
                security=current_auth,
                radio_type=pending_radio,
            )
        )
        pending_bssid = None
        pending_signal = 50
        pending_channel = 1

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("SSID ") and ":" in line:
            _flush()
            name = line.split(":", 1)[1].strip()
            current_ssid = name or "<hidden>"
            continue
        if line.startswith("Authentication") and ":" in line:
            current_auth = line.split(":", 1)[1].strip()
            continue
        if line.startswith("BSSID ") and ":" in line:
            _flush()
            m = _BSSID_RE.search(line)
            if m:
                pending_bssid = m.group(1).lower()
            continue
        if line.startswith("Signal") and ":" in line:
            val = line.split(":", 1)[1].strip().rstrip("%")
            if val.isdigit():
                pending_signal = int(val)
            continue
        if line.startswith("Radio type") and ":" in line:
            pending_radio = line.split(":", 1)[1].strip()
            continue
        if line.startswith("Channel") and ":" in line:
            val = line.split(":", 1)[1].strip()
            if val.isdigit():
                pending_channel = int(val)
    _flush()
    return networks


def parse_nmcli_output(text: str) -> list[WifiNetwork]:
    """Parse `nmcli -t -f SSID,BSSID,CHAN,SIGNAL,SECURITY dev wifi list` output."""
    networks: list[WifiNetwork] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        # Escape colons inside BSSID (e.g. AA\:BB\:CC...)
        safe = line.replace(r"\:", "|")
        parts = safe.split(":")
        if len(parts) < 5:
            continue
        ssid = parts[0] or "<hidden>"
        bssid = parts[1].replace("|", ":").lower()
        try:
            channel = int(parts[2])
            signal_pct = int(parts[3])
        except ValueError:
            continue
        security = parts[4] or "Open"
        band, freq = channel_to_band_and_freq(channel)
        networks.append(
            WifiNetwork(
                ssid=ssid,
                bssid=bssid,
                channel=channel,
                band=band,
                frequency_mhz=freq,
                signal_pct=signal_pct,
                rssi_dbm=signal_pct_to_dbm(signal_pct),
                security=security,
            )
        )
    return networks


def parse_airport_output(text: str) -> list[WifiNetwork]:
    """Parse macOS `airport -s` scan output."""
    networks: list[WifiNetwork] = []
    row_re = re.compile(
        r"^\s*(.+?)\s+([0-9a-fA-F:]{17})\s+(-?\d+)\s+(\d+)(?:,\S+)?\s+\S+\s+\S+\s+(.*)$"
    )
    for idx, line in enumerate(text.splitlines()):
        if idx == 0 and "BSSID" in line:
            continue
        m = row_re.match(line)
        if not m:
            continue
        ssid, bssid, rssi_s, chan_s, sec = m.groups()
        rssi = int(rssi_s)
        chan = int(chan_s)
        band, freq = channel_to_band_and_freq(chan)
        networks.append(
            WifiNetwork(
                ssid=ssid.strip() or "<hidden>",
                bssid=bssid.lower(),
                channel=chan,
                band=band,
                frequency_mhz=freq,
                signal_pct=dbm_to_signal_pct(rssi),
                rssi_dbm=rssi,
                security=sec.strip() or "Open",
            )
        )
    return networks


def parse_scan_text(text: str) -> list[WifiNetwork]:
    """Auto-detect `netsh`, `nmcli`, or `airport` scan format and parse networks."""
    if "BSSID " in text and "Signal" in text:
        return parse_netsh_wlan_output(text)
    if "RSSI" in text and "CHANNEL" in text:
        return parse_airport_output(text)
    if ":" in text and (r"\:" in text or text.count(":") >= 4):
        parsed = parse_nmcli_output(text)
        if parsed:
            return parsed
    return parse_airport_output(text)


def scan_system_wifi() -> list[WifiNetwork]:
    """Query the local Wi-Fi adapter cleanly, returning empty list if unavailable."""
    system = platform.system()
    try:
        if system == "Windows":
            proc = subprocess.run(
                ["netsh", "wlan", "show", "networks", "mode=bssid"],
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
            )
            return parse_netsh_wlan_output(proc.stdout)
        if system == "Linux":
            proc = subprocess.run(
                [
                    "nmcli",
                    "-t",
                    "-f",
                    "SSID,BSSID,CHAN,SIGNAL,SECURITY",
                    "dev",
                    "wifi",
                    "list",
                ],
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
            )
            return parse_nmcli_output(proc.stdout)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return []
    return []


def generate_sample_scan() -> list[WifiNetwork]:
    """Return a realistic apartment-building 2.4 GHz + 5 GHz Wi-Fi environment."""
    raw = [
        ("HomeFiber_5G", "aa:11:22:33:44:01", 36, 88, "WPA3-Personal"),
        ("CafeGuest", "aa:11:22:33:44:02", 6, 76, "Open"),
        ("Neighbor_Net", "aa:11:22:33:44:03", 6, 82, "WPA2-Personal"),
        ("PrinterDirect_HP", "aa:11:22:33:44:04", 5, 65, "WPA2-Personal"),
        ("SmartHub_Legacy", "aa:11:22:33:44:05", 7, 60, "WEP"),
        ("Apt4B_Mesh", "aa:11:22:33:44:06", 1, 70, "WPA2-Personal"),
        ("Office_24G", "aa:11:22:33:44:07", 2, 52, "WPA2-Personal"),
        ("Neighbor_5G", "aa:11:22:33:44:08", 36, 62, "WPA2-Personal"),
        ("Studio_5G", "aa:11:22:33:44:09", 40, 58, "WPA3-Personal"),
    ]
    out: list[WifiNetwork] = []
    for ssid, bssid, chan, sig, sec in raw:
        band, freq = channel_to_band_and_freq(chan)
        out.append(
            WifiNetwork(
                ssid=ssid,
                bssid=bssid,
                channel=chan,
                band=band,
                frequency_mhz=freq,
                signal_pct=sig,
                rssi_dbm=signal_pct_to_dbm(sig),
                security=sec,
            )
        )
    return out
