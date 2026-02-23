"""
main.py - FlightBot ARG | Buscador de vuelos baratos con alertas Discord
=========================================================================

Fuente de datos: Google Flights (via fast-flights, sin registro)
Destinos:        Lista configurable en config.py
Alertas:         Discord webhook

Uso:
    python main.py              # Bot completo (busca ahora + cada X horas)
    python main.py --test       # Envía mensaje de prueba a Discord y sale
    python main.py --buscar     # Una búsqueda sin notificar Discord

Setup:
    1. cp .env.example .env     # Completar DISCORD_WEBHOOK_URL
    2. pip install -r requirements.txt
    3. python main.py
"""

import sys
# Fix encoding en Windows para que los emojis no rompan el terminal
if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import argparse
import logging
import sys
import time
from datetime import datetime, timedelta

import schedule
from rich import box
from rich.console import Console
from rich.table import Table

from config import (
    DESTINATIONS,
    MAX_PRICE_USD,
    MIN_DISCOUNT_PERCENT,
    ORIGINS,
    SEARCH_INTERVAL_HOURS,
    validate_config,
)
from discord_notifier import send_deals_summary, send_error_fare_alert, send_test_message
from flight_searcher import format_flight, search_all_routes
from price_tracker import PriceTracker

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
# Silenciar librerías internas ruidosas de fast-flights
logging.getLogger("primp").setLevel(logging.WARNING)
logging.getLogger("fast_flights").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)
console = Console()
tracker = PriceTracker()


# ---------------------------------------------------------------------------
# Búsqueda principal
# ---------------------------------------------------------------------------

def run_search(notify: bool = True) -> list[dict]:
    """
    Busca vuelos baratos en todas las rutas configuradas,
    detecta error fares y envía alertas a Discord.
    """
    now = datetime.now()
    console.rule(f"[bold cyan]Búsqueda iniciada: {now.strftime('%d/%m/%Y %H:%M')}")
    console.print(
        f"  Orígenes:  [yellow]{', '.join(ORIGINS)}[/]\n"
        f"  Destinos:  [yellow]{len(DESTINATIONS)} destinos populares[/]\n"
        f"  Max USD:   [yellow]{MAX_PRICE_USD}[/]\n"
    )

    # Obtener vuelos (búsqueda paralela en Google Flights)
    raw_results = search_all_routes()

    deals: list[dict] = []
    for raw in raw_results:
        flight = format_flight(raw)
        if not flight or flight["price"] <= 0:
            continue
        if flight["price"] > MAX_PRICE_USD:
            continue

        route_key = f"{flight['from_code']}-{flight['to_code']}"
        tracker.add_price(route_key, flight["price"])

        flight["discount"] = tracker.calculate_discount(route_key, flight["price"])
        flight["avg_price"] = tracker.get_average_price(route_key)
        flight["is_error_fare"] = flight["discount"] >= MIN_DISCOUNT_PERCENT

        deals.append(flight)

    # Ordenar por precio
    deals.sort(key=lambda f: f["price"])

    _display_table(deals)

    if notify:
        _notify_new_deals(deals)
    else:
        console.print("\n[dim](--buscar: sin notificaciones Discord)[/]")

    _print_next_run()
    return deals


def _notify_new_deals(deals: list[dict]) -> None:
    """
    Estrategia de notificación:
    1. Recopila todos los deals nuevos (no notificados aún)
    2. Envía UN solo mensaje resumen con todos ellos
    3. Envía alertas individuales (@everyone) para los error fares
    """
    nuevos: list[dict] = []
    for deal in deals:
        fid = deal.get("id", "")
        if fid and not tracker.is_notified(fid):
            nuevos.append(deal)

    if not nuevos:
        console.print("\n[dim]Sin vuelos nuevos para notificar (ya enviados antes)[/]")
        return

    # 1. Mensaje resumen con todos los deals nuevos (un solo mensaje)
    if send_deals_summary(nuevos):
        for deal in nuevos:
            tracker.mark_notified(deal["id"])
        console.print(f"\n[green]✅ Resumen enviado a Discord: {len(nuevos)} oferta(s)[/]")

    # 2. Alertas individuales urgentes para error fares (con @everyone)
    error_fares = [d for d in nuevos if d.get("is_error_fare")]
    for ef in error_fares:
        time.sleep(0.5)  # Evitar rate limit
        send_error_fare_alert(ef)
        console.print(f"[bold red]🔥 Error fare alertado: {ef['from_code']}➜{ef['to_code']} USD {ef['price']:.0f}[/]")


# ---------------------------------------------------------------------------
# Display
# ---------------------------------------------------------------------------

def _display_table(deals: list[dict]) -> None:
    if not deals:
        console.print(
            f"[bold red]No se encontraron vuelos bajo USD {MAX_PRICE_USD}.[/]\n"
            "[dim]Probá aumentar MAX_PRICE_USD en .env o revisar los destinos en config.py[/]"
        )
        return

    table = Table(
        title=f"Vuelos encontrados ({len(deals)})",
        box=box.ROUNDED,
        header_style="bold magenta",
    )
    table.add_column("Desde",      style="cyan",        no_wrap=True)
    table.add_column("Hacia",      style="green",       no_wrap=True)
    table.add_column("USD",        style="bold yellow", justify="right")
    table.add_column("Desc.",      style="red",         justify="right")
    table.add_column("Salida",     style="blue",        no_wrap=True)
    table.add_column("Duración",   style="dim",         justify="right")
    table.add_column("Escalas",    style="dim",         justify="center")
    table.add_column("Aerolínea",  style="dim",         max_width=20)

    for d in deals:
        icon = " 🔥" if d.get("is_error_fare") else ""
        disc = f"{d['discount']:.0f}%" if d["discount"] > 0 else "-"
        stops = d.get("stops")
        stops_str = "Directo" if stops == 0 else (str(stops) if stops is not None else "-")
        dur = f"{d['duration_hours']}h" if d.get("duration_hours") else "-"

        table.add_row(
            d["from_code"],
            f"{d['to_code']}{icon}",
            str(int(d["price"])),
            disc,
            d.get("departure_display", d.get("departure", "-")),
            dur,
            stops_str,
            d.get("airline") or "-",
        )

    console.print(table)


def _print_next_run() -> None:
    t = datetime.now() + timedelta(hours=SEARCH_INTERVAL_HOURS)
    console.print(
        f"\n[dim]Próxima búsqueda: {t.strftime('%d/%m/%Y %H:%M')} "
        f"(cada {SEARCH_INTERVAL_HOURS}h)[/]"
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="FlightBot ARG - Buscador de vuelos baratos")
    parser.add_argument("--test",   action="store_true", help="Mensaje de prueba a Discord y sale")
    parser.add_argument("--buscar", action="store_true", help="Búsqueda única sin notificar Discord")
    args = parser.parse_args()

    try:
        validate_config()
    except ValueError as e:
        console.print(f"\n[bold red]{e}[/]\n")
        sys.exit(1)

    if args.test:
        send_test_message()
        return

    if args.buscar:
        console.print("[bold cyan]Búsqueda única (sin notificaciones Discord)[/]\n")
        run_search(notify=False)
        return

    console.print(
        "\n[bold green]🛫 FlightBot ARG - Buscador de Vuelos Baratos[/]\n"
        f"  Orígenes:   [yellow]{', '.join(ORIGINS)}[/]\n"
        f"  Destinos:   [yellow]{len(DESTINATIONS)} ciudades populares del mundo[/]\n"
        f"  Max USD:    [yellow]{MAX_PRICE_USD}[/]\n"
        f"  Error fare: precio >[yellow]{MIN_DISCOUNT_PERCENT:.0f}%[/] bajo el promedio histórico\n"
        f"  Intervalo:  cada [yellow]{SEARCH_INTERVAL_HOURS}h[/]\n"
        "  Fuente:     Google Flights (sin API key)\n\n"
        "  Presioná [bold]Ctrl+C[/] para detener.\n"
    )

    run_search(notify=True)

    schedule.every(SEARCH_INTERVAL_HOURS).hours.do(run_search, notify=True)

    try:
        while True:
            schedule.run_pending()
            time.sleep(60)
    except KeyboardInterrupt:
        console.print("\n\n[yellow]Bot detenido.[/]")


if __name__ == "__main__":
    main()
