from django.urls import path

from .views import (
    ChatAskView,
    ChatSessionDetailView,
    ChatSessionListCreateView,
    DashboardDataView,
    WeatherExportCSVView,
    WeatherFetchView,
    WeatherListCreateView,
)

urlpatterns = [
    path("weather/", WeatherListCreateView.as_view(), name="weather-list-create"),
    path("weather/fetch/", WeatherFetchView.as_view(), name="weather-fetch"),
    path("weather/export/", WeatherExportCSVView.as_view(), name="weather-export-csv"),
    path("dashboard-data/", DashboardDataView.as_view(), name="dashboard-data"),
    path("chat/sessions/", ChatSessionListCreateView.as_view(), name="chat-session-list-create"),
    path("chat/sessions/<int:session_id>/", ChatSessionDetailView.as_view(), name="chat-session-detail"),
    path("chat/ask/", ChatAskView.as_view(), name="chat-ask"),
]