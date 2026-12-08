"""Pydantic domain models for Wi-Fi networks, channel metrics, and recommendations."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class WifiNetwork(BaseModel):
    """Discovered BSSID / Access Point observation."""

    ssid: str
    bssid: str
    channel: int = Field(ge=1)
    band: Literal["2.4GHz", "5GHz", "6GHz"]
    frequency_mhz: int
    signal_pct: int = Field(ge=0, le=100)
    rssi_dbm: int = Field(le=0)
    security: str = "WPA2"
    radio_type: str = "802.11ax"


class ChannelCongestion(BaseModel):
    """Congestion and signal interference summary for a single RF channel."""

    channel: int
    band: Literal["2.4GHz", "5GHz", "6GHz"]
    co_channel_aps: int = 0
    overlapping_aps: int = 0
    strongest_rssi_dbm: int | None = None
    congestion_score: float = Field(ge=0.0, le=100.0)
    status: Literal["clear", "moderate", "congested"]


class WifiAnalysisReport(BaseModel):
    """Complete Wi-Fi spectrum scan and channel recommendation report."""

    networks: list[WifiNetwork]
    channels_24ghz: list[ChannelCongestion]
    channels_5ghz: list[ChannelCongestion]
    recommended_24ghz: int
    recommended_5ghz: int
    security_warnings: list[str] = Field(default_factory=list)
