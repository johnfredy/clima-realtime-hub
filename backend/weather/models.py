from django.db import models
from django.utils import timezone


class WeatherData(models.Model):
    city = models.CharField(max_length=120, db_index=True)
    temperature = models.FloatField(help_text="Temperatura en grados Celsius")
    humidity = models.FloatField(help_text="Humedad relativa en porcentaje")
    wind_speed = models.FloatField(help_text="Velocidad del viento en m/s o km/h")
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-timestamp", "-id"]
        indexes = [
            models.Index(fields=["city", "-timestamp"]),
        ]

    def __str__(self) -> str:
        return f"{self.city} ({self.temperature}°C) @ {self.timestamp:%Y-%m-%d %H:%M}"

class ChatSession(models.Model):
    title = models.CharField(max_length=160, default="Nueva consulta climática")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]

    def __str__(self) -> str:
        return f"Session #{self.id}: {self.title}"


class ChatMessage(models.Model):
    ROLE_USER = "user"
    ROLE_ASSISTANT = "assistant"
    ROLE_CHOICES = [
        (ROLE_USER, "User"),
        (ROLE_ASSISTANT, "Assistant"),
    ]

    STATUS_COMPLETED = "completed"
    STATUS_ABSTAINED = "abstained"
    STATUS_ERROR = "error"
    STATUS_CHOICES = [
        (STATUS_COMPLETED, "Completed"),
        (STATUS_ABSTAINED, "Abstained"),
        (STATUS_ERROR, "Error"),
    ]

    session = models.ForeignKey(
        ChatSession,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    role = models.CharField(max_length=16, choices=ROLE_CHOICES)
    content = models.TextField()
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_COMPLETED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class AgentToolRun(models.Model):
    message = models.ForeignKey(
        ChatMessage,
        on_delete=models.CASCADE,
        related_name="tool_runs",
    )
    tool_name = models.CharField(max_length=80)
    arguments_json = models.JSONField(default=dict)
    result_summary_json = models.JSONField(default=dict)
    status = models.CharField(max_length=24, default="ok")
    error_message = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]