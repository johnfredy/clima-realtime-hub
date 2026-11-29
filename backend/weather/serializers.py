from rest_framework import serializers

from .models import WeatherData


class WeatherDataSerializer(serializers.ModelSerializer):
    class Meta:
        model = WeatherData
        fields = ["id", "city", "temperature", "humidity", "wind_speed", "timestamp"]
        read_only_fields = ["id", "timestamp"]

    def validate_city(self, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError("El nombre de la ciudad debe tener al menos 2 caracteres.")
        return cleaned

    def validate_humidity(self, value: float) -> float:
        if not (0 <= value <= 100):
            raise serializers.ValidationError("La humedad debe estar entre 0 y 100.")
        return value

    def validate_wind_speed(self, value: float) -> float:
        if value < 0:
            raise serializers.ValidationError("La velocidad del viento no puede ser negativa.")
        return value


class FetchWeatherSerializer(serializers.Serializer):
    cities = serializers.ListField(
        child=serializers.CharField(min_length=2, max_length=120),
        min_length=1,
        max_length=10,
    )
    force_refresh = serializers.BooleanField(required=False, default=False)