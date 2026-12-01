# Clima Realtime Hub — Weather Dashboard y Agente

Solución full stack construida con **Django 5.1**, **Django REST Framework**, **Django Channels (Daphne)**, **Redis**, **PostgreSQL 16**, **React + Vite** y **Docker Compose**, con un módulo de chat/agente sobre el histórico climático usando **LiteLLM** y herramientas tipadas[cite: 12, 13, 14, 16, 17, 18].

## Arquitectura y flujo del sistema

El sistema se ejecuta en 4 servicios orquestados con Docker Compose (`db`, `redis`, `backend`, `frontend`):

- **Frontend (React + Vite):** Dashboard comparativo de dos ciudades, tarjetas de temperatura/humedad/viento, gráficos de series de tiempo y comparación, tabla paginada con filtro por ciudad, exportación CSV y consumo del canal WebSocket[cite: 13].
- **Backend (Django + DRF + Channels/Daphne):** Expone la API REST (`GET /api/weather/`, `POST /api/weather/`, `POST /api/weather/fetch/`, `GET /api/dashboard-data/`, `GET /api/weather/export/`), los endpoints de chat (`/api/chat/...`) y el consumer WebSocket en `/ws/weather/`[cite: 13, 18, 20].
- **Redis:** Actúa como caché de lecturas recientes por ciudad (TTL configurable vía `REDIS_CACHE_TTL_SECONDS`, por defecto `300s`) y como broker (`ChannelLayer`) para eventos en tiempo real[cite: 13, 18].
- **PostgreSQL 16:** Almacena el histórico `WeatherData` (`id`, `city`, `temperature`, `humidity`, `wind_speed`, `timestamp`) y la persistencia de sesiones/mensajes/runs de herramientas del chat[cite: 13, 14, 16].
- **OpenWeather API:** Proveedor meteorológico externo consultado desde el backend con *fallback* automático a PostgreSQL ante errores o falta de clave/disponibilidad.

## Cómo levantar el proyecto con Docker Compose

1. Clona el repositorio y entra a la carpeta del proyecto:
   ```bash
   git clone <URL_DEL_REPO>
   cd clima-realtime-hub
   ```
2. Levanta todos los servicios (aplica migraciones automáticamente al iniciar el backend):
    ```bash
   docker compose up --build
   ```
3. Acceder a:
    ```bash
   Frontend: http://localhost:5173   
   Backend API: http://localhost:8000/api/   
   WebSocket: ws://localhost:8000/ws/weather/
   ```
