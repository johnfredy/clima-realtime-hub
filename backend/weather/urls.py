from django.urls import path

from .views import (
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
]