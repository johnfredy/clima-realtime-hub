from datetime import datetime
from typing import Any, Literal

from django.db.models import Avg, Count, Max, Min
from django.utils.dateparse import parse_datetime
from pydantic import BaseModel, Field, field_validator

from .models import WeatherData
from .services import build_city_filter_q


class ConsultarClimaInput(BaseModel):
    city: str | None = Field(default=None, min_length=1, max_length=100)
    start_date: str | None = Field(default=None, description="ISO 8601 datetime or YYYY-MM-DD")
    end_date: str | None = Field(default=None, description="ISO 8601 datetime or YYYY-MM-DD")
    limit: int = Field(default=10, ge=1, le=50)

    @field_validator("city")
    @classmethod
    def clean_city(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = " ".join(v.strip().split())
        return cleaned or None


class CalcularEstadisticaInput(BaseModel):
    metric: Literal["temperature", "humidity", "wind_speed"]
    city: str | None = Field(default=None, min_length=1, max_length=100)
    start_date: str | None = Field(default=None, description="ISO 8601 datetime or YYYY-MM-DD")
    end_date: str | None = Field(default=None, description="ISO 8601 datetime or YYYY-MM-DD")

    @field_validator("city")
    @classmethod
    def clean_city(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = " ".join(v.strip().split())
        return cleaned or None


def _parse_bound(raw: str | None, is_end: bool = False) -> datetime | None:
    if not raw:
        return None
    raw = raw.strip()
    dt = parse_datetime(raw)
    if dt is not None:
        return dt
    if len(raw) == 10:
        suffix = "T23:59:59.999999" if is_end else "T00:00:00"
        return parse_datetime(f"{raw}{suffix}")
    raise ValueError(f"Fecha inválida: '{raw}'. Usa formato YYYY-MM-DD o ISO 8601.")


def _filtered_queryset(
    city: str | None,
    start_date: str | None,
    end_date: str | None,
):
    qs = WeatherData.objects.all()
    filters_applied: dict[str, Any] = {}

    if city:
        qs = qs.filter(build_city_filter_q(city))
        filters_applied["city"] = city

    start_dt = _parse_bound(start_date, is_end=False)
    if start_date and start_dt is None:
        raise ValueError(f"Fecha inicial inválida: '{start_date}'.")
    if start_dt is not None:
        qs = qs.filter(timestamp__gte=start_dt)
        filters_applied["start_date"] = start_date

    end_dt = _parse_bound(end_date, is_end=True)
    if end_date and end_dt is None:
        raise ValueError(f"Fecha final inválida: '{end_date}'.")
    if end_dt is not None:
        qs = qs.filter(timestamp__lte=end_dt)
        filters_applied["end_date"] = end_date

    return qs.order_by("-timestamp", "-id"), filters_applied


def tool_consultar_clima(raw_args: dict[str, Any]) -> dict[str, Any]:
    args = ConsultarClimaInput.model_validate(raw_args)
    qs, filters_applied = _filtered_queryset(args.city, args.start_date, args.end_date)

    total_matching = qs.count()
    rows_qs = list(qs[: args.limit])
    rows = [
        {
            "id": r.id,
            "city": r.city,
            "temperature": r.temperature,
            "humidity": r.humidity,
            "wind_speed": r.wind_speed,
            "timestamp": r.timestamp.isoformat(),
        }
        for r in rows_qs
    ]

    return {
        "filters_applied": filters_applied,
        "total_matching_records": total_matching,
        "returned_count": len(rows),
        "record_ids": [r["id"] for r in rows],
        "records": rows,
        "has_data": len(rows) > 0,
    }


def tool_calcular_estadistica(raw_args: dict[str, Any]) -> dict[str, Any]:
    args = CalcularEstadisticaInput.model_validate(raw_args)
    qs, filters_applied = _filtered_queryset(args.city, args.start_date, args.end_date)

    agg = qs.aggregate(
        count=Count("id"),
        avg=Avg(args.metric),
        min=Min(args.metric),
        max=Max(args.metric),
    )
    count = agg["count"] or 0
    sample_ids = list(qs.values_list("id", flat=True)[:25])

    if count == 0:
        return {
            "metric": args.metric,
            "filters_applied": filters_applied,
            "count": 0,
            "has_data": False,
            "record_ids": [],
            "stats": None,
        }

    return {
        "metric": args.metric,
        "filters_applied": filters_applied,
        "count": count,
        "has_data": True,
        "record_ids": sample_ids,
        "stats": {
            "average": round(float(agg["avg"]), 2),
            "min": round(float(agg["min"]), 2),
            "max": round(float(agg["max"]), 2),
        },
    }


TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "consultar_clima",
            "description": (
                "Consulta registros históricos de WeatherData en PostgreSQL filtrando por ciudad "
                "y/o rango de fechas. Devuelve filas reales y conteos desde la base de datos."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "Nombre de ciudad, p. ej. Bogota o Medellin."},
                    "start_date": {"type": "string", "description": "Fecha inicio (YYYY-MM-DD o ISO 8601)."},
                    "end_date": {"type": "string", "description": "Fecha fin (YYYY-MM-DD o ISO 8601)."},
                    "limit": {"type": "integer", "description": "Máximo de filas a devolver (1 a 50).", "default": 10},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calcular_estadistica",
            "description": (
                "Calcula promedio, mínimo y máximo de una métrica climática (temperature, humidity o wind_speed) "
                "sobre el histórico guardado en base de datos, con aritmética exacta en backend."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "metric": {
                        "type": "string",
                        "enum": ["temperature", "humidity", "wind_speed"],
                        "description": "Métrica a evaluar.",
                    },
                    "city": {"type": "string", "description": "Ciudad opcional para filtrar."},
                    "start_date": {"type": "string", "description": "Fecha inicio opcional (YYYY-MM-DD o ISO 8601)."},
                    "end_date": {"type": "string", "description": "Fecha fin opcional (YYYY-MM-DD o ISO 8601)."},
                },
                "required": ["metric"],
            },
        },
    },
]

TOOL_REGISTRY = {
    "consultar_clima": tool_consultar_clima,
    "calcular_estadistica": tool_calcular_estadistica,
}