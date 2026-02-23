"""
diagnostico.py - Prueba distintas APIs de vuelos.

Uso:
    python diagnostico.py
"""

import requests
from datetime import datetime, timedelta

now = datetime.now()
DATE_FROM = (now + timedelta(days=7)).strftime("%d/%m/%Y")
DATE_TO   = (now + timedelta(days=90)).strftime("%d/%m/%Y")
ORIGEN    = "EZE"

print(f"\n{'='*60}")
print(f" Diagnóstico de APIs de vuelos")
print(f" Origen: {ORIGEN}  |  Rango: {DATE_FROM} → {DATE_TO}")
print(f"{'='*60}\n")

# ------------------------------------------------------------------
# Test 1: fast-flights con la nueva API (sin create_filter)
# ------------------------------------------------------------------
print("[Test 1] fast-flights – nueva API")
try:
    from fast_flights import FlightData, Passengers, get_flights
    from datetime import datetime, timedelta

    fecha = (datetime.now() + timedelta(weeks=6)).strftime("%Y-%m-%d")
    result = get_flights(
        flight_data=[FlightData(date=fecha, from_airport="EZE", to_airport="MAD")],
        trip="one-way",
        passengers=Passengers(adults=1),
        seat="economy",
    )
    flights = getattr(result, "flights", None) or []
    if flights:
        print(f"  ✅ {len(flights)} vuelo(s) encontrados")
        for fl in flights[:2]:
            print(f"     {fl.name}: {fl.price}")
    else:
        print(f"  ⚠️  Respondió pero sin vuelos (result={result})")
except Exception as e:
    print(f"  ❌ {type(e).__name__}: {e}")

print()

# ------------------------------------------------------------------
# Test 2: Skypicker API (Kiwi.com backend, sin registro)
# ------------------------------------------------------------------
print("[Test 2] Skypicker API (Kiwi backend)")
try:
    params = {
        "fly_from": ORIGEN,
        "fly_to": "anywhere",
        "date_from": DATE_FROM,
        "date_to": DATE_TO,
        "partner": "picky",
        "v": 3,
        "curr": "USD",
        "limit": 5,
        "sort": "price",
        "asc": 1,
        "adults": 1,
        "one_for_city": 1,
    }
    headers = {"User-Agent": "Mozilla/5.0 (compatible; FlightBot/1.0)"}
    resp = requests.get(
        "https://api.skypicker.com/flights",
        params=params,
        headers=headers,
        timeout=20,
    )
    print(f"  HTTP {resp.status_code}")
    if resp.status_code == 200:
        data = resp.json().get("data", [])
        if data:
            print(f"  ✅ {len(data)} vuelo(s) encontrados")
            for f in data[:3]:
                print(f"     {f.get('cityFrom','?')} → {f.get('cityTo','?')}: USD {f.get('price','?')}")
        else:
            print("  ⚠️  Respondió 200 pero sin datos")
    else:
        print(f"  ❌ Respuesta: {resp.text[:300]}")
except Exception as e:
    print(f"  ❌ {type(e).__name__}: {e}")

print()

# ------------------------------------------------------------------
# Test 3: Tequila / Kiwi v2 (necesita API key – solo para verificar)
# ------------------------------------------------------------------
print("[Test 3] Tequila API v2 (Kiwi.com oficial)")
try:
    import os; from dotenv import load_dotenv; load_dotenv()
    key = os.getenv("TEQUILA_API_KEY", "")
    if not key:
        print("  ⏭️  Sin TEQUILA_API_KEY en .env, se omite este test")
    else:
        resp = requests.get(
            "https://api.tequila.kiwi.com/v2/search",
            headers={"apikey": key},
            params={"fly_from": ORIGEN, "fly_to": "anywhere", "date_from": DATE_FROM,
                    "date_to": DATE_TO, "curr": "USD", "limit": 3, "sort": "price"},
            timeout=20,
        )
        print(f"  HTTP {resp.status_code}")
        data = resp.json().get("data", [])
        if data:
            print(f"  ✅ {len(data)} vuelo(s)")
            for f in data[:2]:
                print(f"     {f.get('cityFrom')} → {f.get('cityTo')}: USD {f.get('price')}")
        else:
            print(f"  ⚠️  Sin datos: {resp.text[:200]}")
except Exception as e:
    print(f"  ❌ {type(e).__name__}: {e}")

print(f"\n{'='*60}")
