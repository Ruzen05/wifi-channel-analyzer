"""Channel congestion modeling, adjacent interference weights, and best-channel picker."""

from __future__ import annotations

from wifi_channel_analyzer.models import (
    ChannelCongestion,
    WifiAnalysisReport,
    WifiNetwork,
)

CHANNELS_24 = list(range(1, 12))
PREFERRED_24 = [1, 6, 11]
CHANNELS_5 = [36, 40, 44, 48, 149, 153, 157, 161, 165]


def _signal_weight(signal_pct: int) -> float:
    return max(0.2, signal_pct / 100.0)


def _overlap_factor_24(distance: int) -> float:
    # Standard 22 MHz Wi-Fi channel width spans +-2 channels (~5 MHz spacing)
    weights = {0: 1.0, 1: 0.8, 2: 0.55, 3: 0.3, 4: 0.15}
    return weights.get(distance, 0.0)


def _classify_status(score: float) -> str:
    if score < 25.0:
        return "clear"
    if score < 60.0:
        return "moderate"
    return "congested"


def analyze_wifi_networks(networks: list[WifiNetwork]) -> WifiAnalysisReport:
    """Compute per-channel congestion scores, optimal channels, and security warnings."""
    nets_24 = [n for n in networks if n.band == "2.4GHz"]
    nets_5 = [n for n in networks if n.band == "5GHz"]

    ch24_metrics: list[ChannelCongestion] = []
    for ch in CHANNELS_24:
        co = 0
        overlap = 0
        strongest: int | None = None
        load = 0.0
        for ap in nets_24:
            dist = abs(ap.channel - ch)
            factor = _overlap_factor_24(dist)
            if factor > 0.0:
                if dist == 0:
                    co += 1
                    strongest = ap.rssi_dbm if strongest is None else max(strongest, ap.rssi_dbm)
                else:
                    overlap += 1
                load += factor * _signal_weight(ap.signal_pct) * 28.0
        score = round(min(100.0, load), 1)
        ch24_metrics.append(
            ChannelCongestion(
                channel=ch,
                band="2.4GHz",
                co_channel_aps=co,
                overlapping_aps=overlap,
                strongest_rssi_dbm=strongest,
                congestion_score=score,
                status=_classify_status(score),  # type: ignore[arg-type]
            )
        )

    ch5_metrics: list[ChannelCongestion] = []
    for ch in CHANNELS_5:
        aps = [ap for ap in nets_5 if ap.channel == ch]
        strongest = max((ap.rssi_dbm for ap in aps), default=None)
        load = sum(_signal_weight(ap.signal_pct) * 25.0 for ap in aps)
        score = round(min(100.0, load), 1)
        ch5_metrics.append(
            ChannelCongestion(
                channel=ch,
                band="5GHz",
                co_channel_aps=len(aps),
                overlapping_aps=0,
                strongest_rssi_dbm=strongest,
                congestion_score=score,
                status=_classify_status(score),  # type: ignore[arg-type]
            )
        )

    pref_24 = [c for c in ch24_metrics if c.channel in PREFERRED_24]
    best_24 = min(pref_24, key=lambda c: (c.congestion_score, c.co_channel_aps)).channel
    best_5 = min(ch5_metrics, key=lambda c: (c.congestion_score, c.co_channel_aps)).channel

    warnings: list[str] = []
    for ap in networks:
        sec_upper = ap.security.upper()
        if "OPEN" in sec_upper or sec_upper == "NONE":
            warnings.append(f"Open unencrypted network '{ap.ssid}' ({ap.bssid}) on ch {ap.channel}")
        elif "WEP" in sec_upper or "TKIP" in sec_upper:
            warnings.append(f"Weak encryption ({ap.security}) on '{ap.ssid}' ({ap.bssid})")

    return WifiAnalysisReport(
        networks=sorted(networks, key=lambda n: n.signal_pct, reverse=True),
        channels_24ghz=ch24_metrics,
        channels_5ghz=ch5_metrics,
        recommended_24ghz=best_24,
        recommended_5ghz=best_5,
        security_warnings=warnings,
    )
