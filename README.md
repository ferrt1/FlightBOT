# FlightBot ARG ✈️

Bot que busca vuelos baratos desde **Buenos Aires (EZE)** y **Córdoba (COR)** a más de 30 destinos en el mundo, y manda alertas automáticas a Discord.

Usa Google Flights como fuente de datos (sin API key, sin registro).

---

## ¿Qué hace?

- Busca el vuelo más barato en cada ruta cada X horas (configurable)
- Muestra los resultados en una tabla en la consola
- Manda un resumen a Discord con precio en **ARS**, fecha, escalas y links para comprar
- Detecta **error fares**: precios anormalmente bajos respecto al historial → alerta con @everyone
- No manda el mismo vuelo dos veces (historial de notificados)

## Destinos que monitorea

Sudamérica, Centroamérica, México, Miami, Nueva York, Los Ángeles, Chicago, Madrid, Barcelona, Lisboa, París, Londres, Roma, Ámsterdam, Frankfurt, Estambul, Dubái, Doha, Tokio, Sídney, Johannesburgo y más.

---

## Setup

### 1. Clonar e instalar dependencias

```bash
git clone https://github.com/tu-usuario/flightbot-arg.git
cd flightbot-arg
pip install -r requirements.txt
```

### 2. Crear el webhook de Discord

1. En tu servidor de Discord: **Configuración del canal → Integraciones → Webhooks → Nuevo webhook**
2. Copiá la URL del webhook

### 3. Configurar el `.env`

```bash
cp .env.example .env
```

Editá `.env` con tus valores:

```env
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/...

ORIGINS=EZE,COR          # Aeropuertos de origen (separados por coma)
MAX_PRICE_USD=400         # Precio máximo en USD para mostrar un vuelo
MIN_DISCOUNT_PERCENT=40   # Descuento mínimo (%) para alertar como error fare
SEARCH_INTERVAL_HOURS=6   # Cada cuántas horas buscar
SEAT=economy              # economy | business | first
```

### 4. Probar la conexión con Discord

```bash
python main.py --test
```

### 5. Correr el bot

```bash
python main.py
```

---

## Comandos

| Comando | Descripción |
|---|---|
| `python main.py` | Inicia el bot completo (busca ahora + repite cada X horas) |
| `python main.py --test` | Manda un mensaje de prueba a Discord y sale |
| `python main.py --buscar` | Hace una búsqueda única sin notificar Discord |

---

## Cómo funciona

```
main.py
├── flight_searcher.py   → Busca vuelos en Google Flights (via fast-flights)
│                           Búsqueda paralela con ThreadPoolExecutor
│                           Convierte precios ARS→USD con open.er-api.com
├── price_tracker.py     → Guarda historial de precios en data/
│                           Calcula descuentos y evita notificaciones duplicadas
├── discord_notifier.py  → Manda resúmenes y alertas a Discord via webhook
└── config.py            → Lista de destinos, nombres de ciudades, variables de entorno
```

**Detección de error fares:**
El bot guarda el historial de precios por ruta en `data/price_history.json`. Cuando el precio actual es ≥ 40% más bajo que el promedio histórico (necesita al menos 3 registros previos), lo marca como error fare y manda una alerta individual con @everyone.

**Links en Discord:**
Cada vuelo incluye links a [Kayak](https://kayak.com.ar) y [Despegar](https://despegar.com.ar) para buscar el vuelo. Los precios son una foto del momento de la búsqueda — al hacer click pueden haber variado.

---

## Estructura de archivos

```
flightbot-arg/
├── main.py
├── config.py
├── flight_searcher.py
├── discord_notifier.py
├── price_tracker.py
├── requirements.txt
├── .env.example
├── .env                  ← no subir a GitHub
└── data/                 ← generado automáticamente, no subir a GitHub
    ├── price_history.json
    └── notified_flights.json
```

---

## .gitignore recomendado

```
.env
data/
__pycache__/
*.pyc
```

---

## Requisitos

- Python 3.11+
- Las dependencias de `requirements.txt`
- Un servidor de Discord con permisos para crear webhooks

---

## Fuente de datos

[fast-flights](https://github.com/AWeirdDev/fast-flights) — scraper no oficial de Google Flights. No requiere API key ni registro. Los precios pueden diferir levemente de lo que muestra Google Flights directamente.
