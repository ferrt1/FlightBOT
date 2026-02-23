import os
from dotenv import load_dotenv

load_dotenv()

# --- Discord ---
DISCORD_WEBHOOK_URL: str = os.getenv("DISCORD_WEBHOOK_URL", "")

# --- Origenes ---
ORIGINS: list[str] = [o.strip() for o in os.getenv("ORIGINS", "EZE,COR").split(",")]

# --- Parametros ---
MAX_PRICE_USD: int = int(os.getenv("MAX_PRICE_USD", "500"))
MIN_DISCOUNT_PERCENT: float = float(os.getenv("MIN_DISCOUNT_PERCENT", "40"))
SEARCH_INTERVAL_HOURS: int = int(os.getenv("SEARCH_INTERVAL_HOURS", "6"))
SEAT: str = os.getenv("SEAT", "economy")

# --- Minimo de historial para calcular promedio (error fare) ---
MIN_HISTORY_FOR_AVERAGE: int = 3

# --- Destinos populares desde Argentina ---
# Se busca el vuelo mas barato de cada origen a cada destino.
# Podés editar esta lista según tus intereses.
DESTINATIONS: list[str] = [
    # Sudamérica
    "SCL",  # Santiago, Chile
    "MVD",  # Montevideo, Uruguay
    "ASU",  # Asunción, Paraguay
    "GRU",  # São Paulo, Brasil
    "GIG",  # Rio de Janeiro, Brasil
    "LIM",  # Lima, Perú
    "BOG",  # Bogotá, Colombia
    "MDE",  # Medellín, Colombia
    "UIO",  # Quito, Ecuador
    "CCS",  # Caracas, Venezuela
    # Centroamérica / Caribe / México
    "CUN",  # Cancún
    "MIA",  # Miami
    "MEX",  # Ciudad de México
    "HAV",  # La Habana
    # Norteamérica
    "JFK",  # Nueva York
    "LAX",  # Los Angeles
    "ORD",  # Chicago
    # Europa
    "MAD",  # Madrid
    "BCN",  # Barcelona
    "LIS",  # Lisboa
    "CDG",  # París
    "LHR",  # Londres
    "FCO",  # Roma
    "AMS",  # Ámsterdam
    "FRA",  # Frankfurt
    "IST",  # Estambul
    # Asia / Oceanía / Otros
    "DXB",  # Dubai
    "DOH",  # Doha
    "NRT",  # Tokio
    "SYD",  # Sídney
    "JNB",  # Johannesburgo
]


# --- Nombres de ciudades por código IATA ---
# Usado en las notificaciones de Discord para mostrar nombre completo
CITY_NAMES: dict[str, str] = {
    # Orígenes Argentina
    "BUE": "Buenos Aires",
    "EZE": "Buenos Aires",
    "AEP": "Buenos Aires",
    "COR": "Córdoba",
    "ROS": "Rosario",
    "MDZ": "Mendoza",
    # Sudamérica
    "SCL": "Santiago de Chile",
    "MVD": "Montevideo",
    "ASU": "Asunción",
    "GRU": "São Paulo",
    "GIG": "Río de Janeiro",
    "LIM": "Lima",
    "BOG": "Bogotá",
    "MDE": "Medellín",
    "UIO": "Quito",
    "CCS": "Caracas",
    "VVI": "Santa Cruz",
    "CBB": "Cochabamba",
    "LPB": "La Paz",
    # Centroamérica / Caribe / México
    "CUN": "Cancún",
    "MEX": "Ciudad de México",
    "HAV": "La Habana",
    "SJO": "San José (CR)",
    "PTY": "Ciudad de Panamá",
    "SDQ": "Santo Domingo",
    # Norteamérica
    "MIA": "Miami",
    "JFK": "Nueva York",
    "LAX": "Los Ángeles",
    "ORD": "Chicago",
    "DFW": "Dallas",
    "YYZ": "Toronto",
    "YUL": "Montreal",
    # Europa
    "MAD": "Madrid",
    "BCN": "Barcelona",
    "LIS": "Lisboa",
    "CDG": "París",
    "LHR": "Londres",
    "FCO": "Roma",
    "AMS": "Ámsterdam",
    "FRA": "Frankfurt",
    "IST": "Estambul",
    "ZRH": "Zúrich",
    "MUC": "Múnich",
    "VIE": "Viena",
    "ATH": "Atenas",
    "DUB": "Dublín",
    "CPH": "Copenhague",
    # Medio Oriente
    "DXB": "Dubái",
    "DOH": "Doha",
    "AUH": "Abu Dabi",
    # Asia
    "NRT": "Tokio",
    "SIN": "Singapur",
    "BKK": "Bangkok",
    "HKG": "Hong Kong",
    "ICN": "Seúl",
    "PEK": "Pekín",
    # Oceanía
    "SYD": "Sídney",
    "MEL": "Melbourne",
    "AKL": "Auckland",
    # África
    "JNB": "Johannesburgo",
    "CPT": "Ciudad del Cabo",
    "CAI": "El Cairo",
}


def city_name(iata: str) -> str:
    """Retorna el nombre de la ciudad o el código IATA si no está mapeado."""
    return CITY_NAMES.get(iata.upper(), iata)


def validate_config() -> None:
    """Verifica que las variables obligatorias estén configuradas."""
    if not DISCORD_WEBHOOK_URL:
        raise ValueError(
            "DISCORD_WEBHOOK_URL no está configurada.\n"
            "Copia .env.example a .env y agrega la URL de tu webhook de Discord."
        )
