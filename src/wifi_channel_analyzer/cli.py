"""Typer + Rich CLI for scanning Wi-Fi congestion and finding clear channels."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
import uvicorn
from rich.console import Console
from rich.table import Table

from wifi_channel_analyzer.services.analyzer import analyze_wifi_networks
from wifi_channel_analyzer.services.charts import write_html_report
from wifi_channel_analyzer.services.scanner import (
    generate_sample_scan,
    parse_scan_text,
    scan_system_wifi,
)
from wifi_channel_analyzer.web import create_web_app

app = typer.Typer(
    name="wifi-analyzer",
    help="Analyze nearby Wi-Fi APs for channel congestion, overlap, and signal strength.",
    no_args_is_help=True,
)
console = Console()


def _load_networks(sample: bool, from_file: Path | None) -> list:
    if from_file is not None:
        return parse_scan_text(from_file.read_text(encoding="utf-8", errors="replace"))
    if sample:
        return generate_sample_scan()
    nets = scan_system_wifi()
    return nets if nets else generate_sample_scan()


@app.command()
def scan(
    sample: Annotated[bool, typer.Option("--sample", help="Use realistic sample survey")] = False,
    from_file: Annotated[
        Path | None, typer.Option("--from-file", help="Parse saved netsh/nmcli/airport dump")
    ] = None,
) -> None:
    """List nearby Wi-Fi networks, signal strength, and recommended clear channels."""
    report = analyze_wifi_networks(_load_networks(sample=sample, from_file=from_file))

    table = Table(title="Nearby Wi-Fi Networks")
    table.add_column("SSID", style="cyan")
    table.add_column("BSSID")
    table.add_column("Band")
    table.add_column("Ch", justify="right")
    table.add_column("Signal", justify="right")
    table.add_column("Security")
    for ap in report.networks:
        table.add_row(
            ap.ssid,
            ap.bssid,
            ap.band,
            str(ap.channel),
            f"{ap.signal_pct}% ({ap.rssi_dbm} dBm)",
            ap.security,
        )
    console.print(table)
    console.print(
        f"[bold green]Best 2.4 GHz:[/bold green] Ch {report.recommended_24ghz} | "
        f"[bold green]Best 5 GHz:[/bold green] Ch {report.recommended_5ghz}"
    )


@app.command()
def report(
    output: Annotated[Path, typer.Argument()] = Path("reports/wifi_report.html"),
    sample: Annotated[bool, typer.Option("--sample")] = False,
    from_file: Annotated[Path | None, typer.Option("--from-file")] = None,
) -> None:
    """Export an SVG + HTML Wi-Fi spectrum congestion report."""
    analysis = analyze_wifi_networks(_load_networks(sample=sample, from_file=from_file))
    written = write_html_report(analysis, output)
    console.print(f"[green]Wrote Wi-Fi congestion report to[/green] {written}")


@app.command()
def serve(
    host: Annotated[str, typer.Option()] = "127.0.0.1",
    port: Annotated[int, typer.Option()] = 8000,
) -> None:
    """Run the FastAPI Wi-Fi spectrum analyzer web dashboard."""
    uvicorn.run(create_web_app(), host=host, port=port)
