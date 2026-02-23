"""
price_tracker.py
Mantiene un historial de precios por ruta para detectar error fares
y evitar mandar notificaciones duplicadas a Discord.

Los datos se guardan en la carpeta `data/` como JSON.
"""

import json
import logging
from datetime import datetime
from pathlib import Path

from config import MIN_HISTORY_FOR_AVERAGE

logger = logging.getLogger(__name__)

DATA_DIR = Path("data")
HISTORY_FILE = DATA_DIR / "price_history.json"
NOTIFIED_FILE = DATA_DIR / "notified_flights.json"

# Cuantos precios historicos guardar por ruta (evita que el archivo crezca infinito)
MAX_HISTORY_PER_ROUTE = 50
# Cuantos IDs de vuelos notificados recordar
MAX_NOTIFIED_IDS = 2000


class PriceTracker:
    def __init__(self) -> None:
        DATA_DIR.mkdir(exist_ok=True)
        # {route_key: [{"price": float, "date": str}, ...]}
        self._history: dict[str, list[dict]] = self._load(HISTORY_FILE, {})
        # ["flight_id_1", "flight_id_2", ...]
        self._notified: list[str] = self._load(NOTIFIED_FILE, [])

    # ------------------------------------------------------------------
    # Historial de precios
    # ------------------------------------------------------------------

    def add_price(self, route_key: str, price: float) -> None:
        """Registra un nuevo precio para una ruta."""
        if route_key not in self._history:
            self._history[route_key] = []

        self._history[route_key].append({
            "price": price,
            "date": datetime.now().isoformat(),
        })

        # Recortar al maximo
        if len(self._history[route_key]) > MAX_HISTORY_PER_ROUTE:
            self._history[route_key] = self._history[route_key][-MAX_HISTORY_PER_ROUTE:]

        self._save(HISTORY_FILE, self._history)

    def get_average_price(self, route_key: str) -> float | None:
        """
        Retorna el precio promedio historico de una ruta.
        Retorna None si no hay suficientes datos (< MIN_HISTORY_FOR_AVERAGE).
        """
        entries = self._history.get(route_key, [])
        if len(entries) < MIN_HISTORY_FOR_AVERAGE:
            return None
        prices = [e["price"] for e in entries]
        return sum(prices) / len(prices)

    def calculate_discount(self, route_key: str, current_price: float) -> float:
        """
        Calcula el porcentaje de descuento respecto al precio promedio.
        Retorna 0.0 si no hay suficiente historial.
        """
        avg = self.get_average_price(route_key)
        if avg is None or avg <= 0:
            return 0.0
        discount = (1 - current_price / avg) * 100
        return round(max(discount, 0.0), 1)

    # ------------------------------------------------------------------
    # Control de notificaciones duplicadas
    # ------------------------------------------------------------------

    def is_notified(self, flight_id: str) -> bool:
        """Devuelve True si ya se mando notificacion para este vuelo."""
        return flight_id in self._notified

    def mark_notified(self, flight_id: str) -> None:
        """Marca un vuelo como ya notificado."""
        if flight_id not in self._notified:
            self._notified.append(flight_id)
            if len(self._notified) > MAX_NOTIFIED_IDS:
                self._notified = self._notified[-MAX_NOTIFIED_IDS:]
            self._save(NOTIFIED_FILE, self._notified)

    # ------------------------------------------------------------------
    # Helpers de I/O
    # ------------------------------------------------------------------

    @staticmethod
    def _load(path: Path, default):
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError) as e:
                logger.warning(f"No se pudo leer {path}: {e}. Usando valor por defecto.")
        return default

    @staticmethod
    def _save(path: Path, data) -> None:
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except OSError as e:
            logger.error(f"No se pudo guardar {path}: {e}")
