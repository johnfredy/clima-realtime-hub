import logging
import os
import unicodedata

from django.db.models import Q
from typing import Any
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.core.cache import cache
from django.utils import timezone
import requests

from .models import WeatherData

logger = logging.getLogger(__name__)

WEATHER_UPDATES_GROUP = "weather_updates"


def _cache_key_for_city(city: str) -> str:
    return f"weather:latest:{city.strip().lower()}"


def broadcast_weather_created(weather_obj: WeatherData) -> None:
    """Emite un evento en tiempo real por Django Channels al crear un WeatherData."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return

    payload = {
        "id": weather_obj.id,
        "city": weather_obj.city,
        "temperature": weather_obj.temperature,
        "humidity": weather_obj.humidity,
        "wind_speed": weather_obj.wind_speed,
        "timestamp": weather_obj.timestamp.isoformat(),
    }
    try:
        async_to_sync(channel_layer.group_send)(
            WEATHER_UPDATES_GROUP,
            {
                "type": "weather.created",
                "data": payload,
            },
        )
    except Exception as exc:
        logger.warning("No se pudo emitir evento WebSocket para %s: %s", weather_obj.city, exc)


def get_or_fetch_city_weather(city: str, force_refresh: bool = False) -> dict[str, Any]:
    """
    Obtiene datos recientes de una ciudad:
    1. Revisa caché Redis (salvo force_refresh=True).
    2. Consulta OpenWeather y persiste en PostgreSQL + Redis + WebSocket.
    3. Ante error o caída externa, hace fallback al último registro en PostgreSQL.
    """
    canonical_city = normalize_city_name(city)
    clean_city = canonical_city.strip()
    cache_key = _cache_key_for_city(clean_city)
    ttl = int(os.environ.get("REDIS_CACHE_TTL_SECONDS", "300"))

    if not force_refresh:
        cached = cache.get(cache_key)
        if cached is not None:
            logger.info("Cache HIT en Redis para ciudad '%s'", clean_city)
            return {**cached, "source": "redis_cache"}

    logger.info("Cache MISS para '%s', consultando proveedor externo", clean_city)
    api_key = os.environ.get("OPENWEATHER_API_KEY", "").strip()
    base_url = os.environ.get(
        "OPENWEATHER_BASE_URL", "https://api.openweathermap.org/data/2.5"
    ).rstrip("/")

    if api_key:
        try:
            response = requests.get(
                f"{base_url}/weather",
                params={"q": clean_city, "appid": api_key, "units": "metric"},
                timeout=6,
            )
            response.raise_for_status()
            body = response.json()

            resolved_city = body.get("name") or clean_city
            record = WeatherData.objects.create(
                city=resolved_city,
                temperature=float(body["main"]["temp"]),
                humidity=float(body["main"]["humidity"]),
                wind_speed=float(body["wind"]["speed"]),
                timestamp=timezone.now(),
            )
            broadcast_weather_created(record)

            item = {
                "id": record.id,
                "city": record.city,
                "temperature": record.temperature,
                "humidity": record.humidity,
                "wind_speed": record.wind_speed,
                "timestamp": record.timestamp.isoformat(),
            }
            cache.set(cache_key, item, timeout=ttl)
            return {**item, "source": "openweather"}
        except Exception as exc:
            logger.error(
                "Error consultando OpenWeather para '%s': %s. Activando fallback a DB.",
                clean_city,
                exc,
            )
    else:
        logger.warning(
            "OPENWEATHER_API_KEY no configurada para '%s'; usando fallback a DB.",
            clean_city,
        )

    latest_db = (
        WeatherData.objects.filter(city__iexact=clean_city)
        .order_by("-timestamp", "-id")
        .first()
    )
    if latest_db is not None:
        item = {
            "id": latest_db.id,
            "city": latest_db.city,
            "temperature": latest_db.temperature,
            "humidity": latest_db.humidity,
            "wind_speed": latest_db.wind_speed,
            "timestamp": latest_db.timestamp.isoformat(),
        }
        cache.set(cache_key, item, timeout=min(ttl, 60))
        return {**item, "source": "db_fallback"}

    raise LookupError(
        f"No se pudo obtener clima externo ni existen registros previos en DB para '{clean_city}'."
    )


def normalize_city_name(city: str) -> str:
    clean = " ".join(city.strip().split())
    without_accents = "".join(
        c for c in unicodedata.normalize("NFD", clean)
        if unicodedata.category(c) != "Mn"
    )
    return without_accents.title()


def build_city_filter_q(city: str, field_name: str = "city") -> Q:
    raw = " ".join(city.strip().split())
    canonical = normalize_city_name(raw)

    accent_map = {
        "a": ["a", "á"],
        "e": ["e", "é"],
        "i": ["i", "í"],
        "o": ["o", "ó"],
        "u": ["u", "ú"],
    }
    variants = {raw, canonical}
    base_lower = canonical.lower()
    current = {base_lower}
    for idx, ch in enumerate(base_lower):
        if ch in accent_map:
            next_set = set()
            for item in current:
                for repl in accent_map[ch]:
                    next_set.add(item[:idx] + repl + item[idx + 1:])
            current = next_set
    variants.update(current)

    q = Q()
    for v in variants:
        if v:
            q |= Q(**{f"{field_name}__iexact": v})
    return q
