"""
discord_notifier.py
Envía alertas a Discord via webhook.

Estrategia:
  - Un mensaje resumen por ciclo de búsqueda con todos los deals
  - Alertas individuales urgentes (@everyone) solo para 🔥 error fares
"""

import logging
import time
import requests
from datetime import datetime, timezone

from config import DISCORD_WEBHOOK_URL, city_name

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _kayak_link(from_code: str, to_code: str, date: str) -> str:
    """Kayak — comparador con muchas aerolíneas y OTAs."""
    return f"https://www.kayak.com.ar/flights/{from_code}-{to_code}/{date}/1adults?sort=bestflight_a"


def _despegar_link(from_code: str, to_code: str, date: str) -> str:
    """Despegar.com.ar — búsqueda directa por fecha y ruta."""
    return f"https://www.despegar.com.ar/shop/flights/results/oneway/{from_code}/{to_code}/{date}/1/0/0"


def _embed_color(price: float, is_error_fare: bool) -> int:
    if is_error_fare:
        return 0xFF4444
    if price < 150:
        return 0x00FF7F
    if price < 300:
        return 0xFFAA00
    return 0x5865F2


def _stops_label(stops) -> str:
    try:
        stops = int(stops)
    except (TypeError, ValueError):
        return str(stops) if stops else "-"
    if stops == 0:
        return "Directo ✅"
    return f"{stops} esc."


def _post(payload: dict) -> bool:
    try:
        resp = requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=10)
        resp.raise_for_status()
        return True
    except requests.exceptions.HTTPError as e:
        logger.error(f"Discord HTTP {e.response.status_code}: {e.response.text[:200]}")
        return False
    except requests.RequestException as e:
        logger.error(f"Error Discord: {e}")
        return False


# ---------------------------------------------------------------------------
# Mensaje resumen
# ---------------------------------------------------------------------------

def send_deals_summary(deals: list[dict]) -> bool:
    """
    Envía los deals en mensajes de hasta 10 vuelos cada uno.
    """
    if not DISCORD_WEBHOOK_URL or not deals:
        return False

    deals_sorted = sorted(deals, key=lambda d: d["price"])
    best = deals_sorted[0]
    best_ars = f"$ {best.get('price_ars', 0):,}".replace(",", ".")
    total = len(deals_sorted)
    chunk_size = 10

    def _build_line(d: dict) -> str:
        icon      = "🔥" if d.get("is_error_fare") else "✈️"
        from_city = city_name(d["from_code"])
        to_city   = city_name(d["to_code"])
        ars_str   = f"$ {d.get('price_ars', 0):,}".replace(",", ".")
        dep_raw   = d.get("departure", "")
        dep_short = datetime.strptime(dep_raw, "%Y-%m-%d").strftime("%d/%m") if dep_raw else "-"
        stops     = _stops_label(d.get("stops", 0))
        disc      = f"(-{d['discount']:.0f}%) " if d.get("discount", 0) >= 5 else ""
        kay_link  = _kayak_link(d["from_code"], d["to_code"], d["departure"])
        dep_link  = _despegar_link(d["from_code"], d["to_code"], d["departure"])
        return (
            f"{icon} **{d['from_code']}({from_city})➜{d['to_code']}({to_city})**"
            f" · **{ars_str}** {disc}· {dep_short} · {stops}"
            f" · [Kayak]({kay_link}) · [Despegar]({dep_link})"
        )

    chunks = [deals_sorted[i:i+chunk_size] for i in range(0, total, chunk_size)]
    ok = True
    for idx, chunk in enumerate(chunks, start=1):
        part_label = f" (parte {idx}/{len(chunks)})" if len(chunks) > 1 else ""
        title = (
            f"🛫 {total} oferta{'s' if total > 1 else ''} nueva{'s' if total > 1 else ''}"
            f"{part_label} — Mejor: {best_ars} ({best['from_code']} ➜ {best['to_code']})"
        )
        description = "\n".join(_build_line(d) for d in chunk)
        embed = {
            "title": title,
            "description": description,
            "color": _embed_color(best["price"], best.get("is_error_fare", False)),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "footer": {
                "text": "FlightBot ARG 🛫 · Precios al momento de la búsqueda — pueden cambiar"
            },
        }
        if not _post({"username": "FlightBot ARG", "embeds": [embed]}):
            ok = False
        time.sleep(0.5)  # evitar rate limit entre mensajes

    if ok:
        logger.info(f"Resumen Discord: {total} oferta(s) en {len(chunks)} mensaje(s), mejor USD {best['price']:.0f}")
    return ok


# ---------------------------------------------------------------------------
# Alerta individual urgente (solo error fares)
# ---------------------------------------------------------------------------

def send_error_fare_alert(flight: dict) -> bool:
    """Alerta urgente con @everyone para posibles error fares."""
    if not DISCORD_WEBHOOK_URL:
        return False

    price_ars = flight.get("price_ars", 0)
    ars_str   = f"$ {price_ars:,}".replace(",", ".")
    discount  = flight.get("discount", 0.0)
    avg_price = flight.get("avg_price")
    kay_link  = _kayak_link(flight["from_code"], flight["to_code"], flight["departure"])
    dep_link  = _despegar_link(flight["from_code"], flight["to_code"], flight["departure"])
    from_city = city_name(flight["from_code"])
    to_city   = city_name(flight["to_code"])

    embed = {
        "title": f"🔥 POSIBLE ERROR FARE | {flight['from_code']} ({from_city}) ➜ {flight['to_code']} ({to_city})",
        "description": f"⚠️ Precio **{discount:.0f}% por debajo** del promedio histórico para esta ruta",
        "color": 0xFF4444,
        "fields": [
            {
                "name": "💰 Precio",
                "value": f"**{ars_str}**",
                "inline": True,
            },
            {
                "name": "📊 Promedio histórico",
                "value": f"USD {avg_price:.0f} → ahorro {discount:.0f}%" if avg_price else "–",
                "inline": True,
            },
            {
                "name": "📅 Fecha de salida",
                "value": flight.get("departure_display", flight["departure"]),
                "inline": True,
            },
            {
                "name": "🔁 Escalas",
                "value": _stops_label(flight.get("stops", 0)),
                "inline": True,
            },
            {
                "name": "✈️ Aerolínea",
                "value": flight.get("airline") or "–",
                "inline": True,
            },
            {
                "name": "🔗 Buscar vuelo",
                "value": f"[Kayak]({kay_link}) · [Despegar]({dep_link})",
                "inline": False,
            },
        ],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "footer": {"text": "FlightBot ARG 🛫 · Datos: Google Flights"},
    }

    payload = {
        "username": "FlightBot ARG",
        "content": "@everyone 🔥 **¡ERROR FARE DETECTADO!** Precio anormalmente bajo — actuá rápido",
        "embeds": [embed],
    }

    ok = _post(payload)
    if ok:
        logger.info(f"Error fare alert: {flight['from_code']}➜{flight['to_code']} USD {flight['price']:.0f} (-{discount:.0f}%)")
    return ok


# ---------------------------------------------------------------------------
# Test
# ---------------------------------------------------------------------------

def send_test_message() -> bool:
    if not DISCORD_WEBHOOK_URL:
        print("ERROR: DISCORD_WEBHOOK_URL no configurada en .env")
        return False

    payload = {
        "username": "FlightBot ARG",
        "embeds": [{
            "title": "✅ FlightBot ARG — Conexión exitosa",
            "description": (
                "El bot está listo para buscar vuelos baratos desde **Buenos Aires** y **Córdoba** al mundo.\n\n"
                "**Cómo funciona:**\n"
                "• Cada búsqueda manda **un solo mensaje resumen** con todas las ofertas\n"
                "• Incluye nombre de ciudad, aerolínea, escalas y link a Skyscanner\n"
                "• Los 🔥 **error fares** mandan alerta individual con @everyone\n"
                "• Con historial detecta caídas anormales de precio"
            ),
            "color": 0x00FF7F,
            "footer": {"text": "FlightBot ARG 🛫"},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }],
    }

    ok = _post(payload)
    if ok:
        print("✅ Mensaje de prueba enviado a Discord")
    return ok
