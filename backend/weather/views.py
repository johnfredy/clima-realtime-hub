import csv
import io

from django.db.models import Avg, Max, Min
from django.http import HttpResponse
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import WeatherData
from .services import normalize_city_name, build_city_filter_q
from .serializers import FetchWeatherSerializer, WeatherDataSerializer
from .services import broadcast_weather_created, get_or_fetch_city_weather

#LLM
from .agent_service import run_agent_turn
from .models import ChatMessage, ChatSession


class WeatherPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100


class WeatherListCreateView(APIView):
    """
    GET /api/weather/ -> Lista paginada; soporta ?city=...
    POST /api/weather/ -> Crea un registro validado y emite evento WebSocket.
    """

    def get(self, request):
        queryset = WeatherData.objects.all()
        city = request.query_params.get("city", "").strip()
        if city:
            queryset = queryset.filter(city__icontains=city)

        paginator = WeatherPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = WeatherDataSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = WeatherDataSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record = serializer.save()
        broadcast_weather_created(record)
        return Response(WeatherDataSerializer(record).data, status=status.HTTP_201_CREATED)


class WeatherFetchView(APIView):
    """POST /api/weather/fetch/ -> Consulta/actualiza una o varias ciudades."""

    def post(self, request):
        serializer = FetchWeatherSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        results = []
        errors = []
        for city in serializer.validated_data["cities"]:
            try:
                data = get_or_fetch_city_weather(
                    city=city,
                    force_refresh=serializer.validated_data["force_refresh"],
                )
                results.append(data)
            except LookupError as exc:
                errors.append({"city": city, "detail": str(exc)})

        status_code = status.HTTP_200_OK if results else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response({"results": results, "errors": errors}, status=status_code)


class DashboardDataView(APIView):
    """
    GET /api/dashboard-data/?city_a=Bogota&city_b=Medellin&limit=20
    Devuelve resumen, agregados y serie reciente para comparar dos ciudades.
    """

    def get(self, request):
        city_a = request.query_params.get("city_a", "").strip()
        city_b = request.query_params.get("city_b", "").strip()

        try:
            limit = max(1, min(int(request.query_params.get("limit", "20")), 200))
        except ValueError:
            return Response(
                {"detail": "El parámetro 'limit' debe ser un número entero."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        cities = [c for c in [city_a, city_b] if c]
        if not cities:
            cities = list(
                WeatherData.objects.values_list("city", flat=True).distinct()[:2]
            )

        comparison = {}
        for city_name in cities:
            qs = WeatherData.objects.filter(build_city_filter_q(city_name)).order_by("-timestamp")
            stats = qs.aggregate(
                avg_temperature=Avg("temperature"),
                min_temperature=Min("temperature"),
                max_temperature=Max("temperature"),
                avg_humidity=Avg("humidity"),
                avg_wind_speed=Avg("wind_speed"),
            )
            recent_rows = list(
                qs[:limit].values("id", "city", "temperature", "humidity", "wind_speed", "timestamp")
            )
            recent_rows.reverse()  # Orden cronológico ascendente para gráficos de serie de tiempo
            comparison[city_name] = {
                "latest": recent_rows[-1] if recent_rows else None,
                "stats": stats,
                "series": recent_rows,
            }

        return Response({"cities": cities, "comparison": comparison})


class WeatherExportCSVView(APIView):
    """GET /api/weather/export/?city=... -> Exporta registros históricos en CSV."""

    def get(self, request):
        queryset = WeatherData.objects.all().order_by("-timestamp")
        city = request.query_params.get("city", "").strip()
        if city:
            queryset = queryset.filter(build_city_filter_q(city))

        response = HttpResponse(content_type="text/csv; charset=utf-8-sig")
        response["Content-Disposition"] = 'attachment; filename="weather_history.csv"'

        # Escribe UTF-8 BOM para que Excel reconozca tildes (Medellín) correctamente
        response.write("\ufeff")

        writer = csv.writer(response, delimiter=";")
        writer.writerow(["id", "Ciudad", "Temperatura", "Humedad", "Vel Viento", "Fecha y hora"])

        for item in queryset.iterator():
            writer.writerow([
                item.id,
                item.city,
                item.temperature,
                item.humidity,
                item.wind_speed,
                item.timestamp.isoformat(),
            ])

        return response


class ChatSessionListCreateView(APIView):
    def get(self, request):
        sessions = ChatSession.objects.all()[:30]
        data = [
            {
                "id": s.id,
                "title": s.title,
                "created_at": s.created_at.isoformat(),
                "updated_at": s.updated_at.isoformat(),
            }
            for s in sessions
        ]
        return Response({"results": data})

    def post(self, request):
        title = (request.data.get("title") or "Nueva consulta climática").strip()[:160]
        session = ChatSession.objects.create(title=title or "Nueva consulta climática")
        return Response(
            {
                "id": session.id,
                "title": session.title,
                "created_at": session.created_at.isoformat(),
                "updated_at": session.updated_at.isoformat(),
            },
            status=status.HTTP_201_CREATED,
        )


class ChatSessionDetailView(APIView):
    def get(self, request, session_id: int):
        try:
            session = ChatSession.objects.prefetch_related("messages__tool_runs").get(id=session_id)
        except ChatSession.DoesNotExist:
            return Response({"detail": "Sesión de chat no encontrada."}, status=status.HTTP_404_NOT_FOUND)

        messages_data = []
        for m in session.messages.all():
            runs_data = [
                {
                    "id": tr.id,
                    "tool_name": tr.tool_name,
                    "arguments": tr.arguments_json,
                    "result_summary": tr.result_summary_json,
                    "status": tr.status,
                    "error_message": tr.error_message,
                }
                for tr in m.tool_runs.all()
            ]
            messages_data.append(
                {
                    "id": m.id,
                    "role": m.role,
                    "content": m.content,
                    "status": m.status,
                    "created_at": m.created_at.isoformat(),
                    "tool_runs": runs_data,
                }
            )

        return Response(
            {
                "id": session.id,
                "title": session.title,
                "created_at": session.created_at.isoformat(),
                "updated_at": session.updated_at.isoformat(),
                "messages": messages_data,
            }
        )


class ChatAskView(APIView):
    def post(self, request):
        prompt = (request.data.get("message") or "").strip()
        if not prompt:
            return Response(
                {"detail": "El campo 'message' es obligatorio."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        session_id = request.data.get("session_id")
        if session_id is not None:
            try:
                session = ChatSession.objects.get(id=int(session_id))
            except (ValueError, TypeError, ChatSession.DoesNotExist):
                return Response(
                    {"detail": "Sesión de chat inválida o inexistente."},
                    status=status.HTTP_404_NOT_FOUND,
                )
        else:
            session = ChatSession.objects.create(title=prompt[:80])

        result = run_agent_turn(session=session, user_prompt=prompt)
        return Response(result, status=status.HTTP_200_OK)