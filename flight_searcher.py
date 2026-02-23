"""
flight_searcher.py
Busca vuelos baratos usando fast-flights (datos de Google Flights, sin registro).

Los precios llegan en ARS desde Google Flights Argentina. Se convierten a USD
usando el tipo de cambio oficial obtenido de una API gratuita.
"""

import logging
import re
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta

from fast_flights import FlightData, Passengers, get_flights

from config import DESTINATIONS, ORIGINS, SEAT

logger = logging.getLogger(__name__)

MAX_WORKERS = 10


# ---------------------------------------------------------------------------
# Tipo de cambio ARS → USD
# ---------------------------------------------------------------------------

def _fetch_ars_to_usd() -> float:
    """
    Obtiene el tipo de cambio ARS/USD desde open.er-api.com (gratis, sin registro).
    Retorna cuántos USD vale 1 ARS.
    """
    try:
        resp = requests.get("https://open.er-api.com/v6/latest/USD", timeout=8)
        resp.raise_for_status()
        ars_per_usd = resp.json()["rates"]["ARS"]
        logger.info(f"Tipo de cambio: 1 USD = {ars_per_usd:.0f} ARS")
        return 1.0 / ars_per_usd
    except Exception as e:
        logger.warning(f"No se pudo obtener tipo de cambio ({e}). Usando 1 USD = 1200 ARS como fallback.")
        return 1.0 / 1200.0


# Se obtiene una vez al iniciar (se puede refrescar llamando a _refresh_rate())
_ARS_TO_USD: float = _fetch_ars_to_usd()


def refresh_exchange_rate() -> None:
    """Refresca el tipo de cambio. Se llama automáticamente al inicio de cada búsqueda."""
    global _ARS_TO_USD
    _ARS_TO_USD = _fetch_ars_to_usd()


# ---------------------------------------------------------------------------
# Parsers
# ---------------------------------------------------------------------------

def _parse_price(price_str: str) -> float:
    """
    Convierte el precio de fast-flights a USD.

    Ejemplos:
        "ARS 1,624,896" → ~1354 USD  (convierte usando tipo de cambio)
        "USD 450"        → 450.0 USD
        "$ 1.234.567"   → convierte desde ARS
    """
    if not price_str:
        return 0.0
    digits = re.sub(r"[^\d]", "", price_str)
    value = float(digits) if digits else 0.0
    upper = price_str.upper()
    if "ARS" in upper or ("USD" not in upper and "EUR" not in upper):
        # Sin moneda explícita o ARS → asumimos pesos argentinos
        return round(value * _ARS_TO_USD, 2)
    return value  # USD u otra moneda, la tomamos tal cual


def _parse_duration(duration_str: str) -> float:
    """'12 hr 30 min' → 12.5"""
    h = re.search(r"(\d+)\s*hr", duration_str or "")
    m = re.search(r"(\d+)\s*min", duration_str or "")
    return round((int(h.group(1)) if h else 0) + (int(m.group(1)) if m else 0) / 60, 1)


# ---------------------------------------------------------------------------
# Búsqueda individual (un hilo)
# ---------------------------------------------------------------------------

def _search_one(origin: str, destination: str, date_str: str) -> dict | None:
    """
    Busca el vuelo más barato de origin a destination para date_str (YYYY-MM-DD).
    Usa la nueva API de fast-flights: get_flights() con parámetros directos.
    """
    try:
        result = get_flights(
            flight_data=[FlightData(date=date_str, from_airport=origin, to_airport=destination)],
            trip="one-way",
            passengers=Passengers(adults=1),
            seat=SEAT,
        )
        if not result or not result.flights:
            return None

        cheapest = min(result.flights, key=lambda fl: _parse_price(fl.price))
        return {
            "origin": origin,
            "destination": destination,
            "date": date_str,
            "flight": cheapest,
        }

    except Exception as e:
        # "No flights found" es esperado para rutas sin cobertura (ej: COR→JNB)
        # Se loguea en DEBUG para no ensuciar la consola
        short_msg = str(e).split("\n")[0][:120]
        logger.debug(f"[{origin}→{destination} {date_str}] {type(e).__name__}: {short_msg}")
        return None


# ---------------------------------------------------------------------------
# Búsqueda masiva paralela
# ---------------------------------------------------------------------------

def search_all_routes() -> list[dict]:
    """
    Busca el vuelo más barato en cada combinación origen × destino,
    consultando 2 fechas futuras y quedándose con el precio mínimo.

    Returns:
        Lista de dicts con la mejor oferta por ruta.
    """
    # Refrescar tipo de cambio al inicio de cada ciclo de búsqueda
    refresh_exchange_rate()

    now = datetime.now()
    dates = [
        (now + timedelta(weeks=5)).strftime("%Y-%m-%d"),
        (now + timedelta(weeks=10)).strftime("%Y-%m-%d"),
    ]

    tasks: list[tuple[str, str, str]] = [
        (origin, dest, date)
        for origin in ORIGINS
        for dest in DESTINATIONS
        for date in dates
        if origin != dest
    ]

    logger.info(f"Lanzando {len(tasks)} búsquedas ({MAX_WORKERS} hilos)…")

    best_by_route: dict[tuple[str, str], dict] = {}

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_map = {
            executor.submit(_search_one, o, d, date): (o, d, date)
            for o, d, date in tasks
        }

        for future in as_completed(future_map):
            res = future.result()
            if res is None:
                continue
            key = (res["origin"], res["destination"])
            existing = best_by_route.get(key)
            if existing is None or _parse_price(res["flight"].price) < _parse_price(existing["flight"].price):
                best_by_route[key] = res

    logger.info(f"Rutas con resultado: {len(best_by_route)}/{len(tasks) // len(dates)}")
    return list(best_by_route.values())


# ---------------------------------------------------------------------------
# Formato interno
# ---------------------------------------------------------------------------

def format_flight(raw: dict) -> dict:
    """Convierte un resultado de fast-flights al formato interno de la app."""
    fl = raw["flight"]
    raw_price_str = fl.price  # ej: "ARS 1,624,896"
    price_usd = _parse_price(raw_price_str)  # Para filtrar por MAX_PRICE_USD

    # Precio en ARS para mostrar al usuario
    ars_digits = re.sub(r"[^\d]", "", raw_price_str)
    if "ARS" in raw_price_str.upper() and ars_digits:
        price_ars = int(ars_digits)
    else:
        # Si no vino en ARS, convertir de vuelta (aproximado)
        price_ars = int(price_usd / _ARS_TO_USD) if _ARS_TO_USD > 0 else 0

    duration_h = _parse_duration(getattr(fl, "duration", "") or "")
    dep_date = raw["date"]

    return {
        "id": f"{raw['origin']}-{raw['destination']}-{dep_date}-{int(price_usd)}",
        "from_code": raw["origin"],
        "to_code": raw["destination"],
        "price": price_usd,       # USD — para filtrado y comparación
        "price_ars": price_ars,   # ARS — para mostrar al usuario
        "departure": dep_date,
        "departure_display": datetime.strptime(dep_date, "%Y-%m-%d").strftime("%d/%m/%Y"),
        "airline": getattr(fl, "name", "") or "–",
        "duration_hours": duration_h,
        "stops": int(s) if (s := str(getattr(fl, "stops", 0) or 0)).isdigit() else 0,
        "deep_link": "",
        "is_best": getattr(fl, "is_best", False),
    }
