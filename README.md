# Clima Realtime Hub — Weather Dashboard y Agente

Solución full stack construida con **Django 5.1**, **Django REST Framework**, **Django Channels (Daphne)**, **Redis**, **PostgreSQL 16**, **React + Vite** y **Docker Compose**, complementada con un módulo de agente conversacional sobre el histórico climático usando **LiteLLM** y herramientas tipadas con **Pydantic**.

---

## Arquitectura y flujo del sistema

El proyecto se ejecuta en 4 servicios orquestados mediante Docker Compose (`db`, `redis`, `backend`, `frontend`):

- **Frontend (`React + Vite + Recharts`):** Dashboard comparativo de ciudades, tarjetas de métricas actuales (temperatura, humedad y velocidad del viento), gráficos de series de tiempo y comparación, tabla histórica paginada con filtro por ciudad, exportación a CSV y conexión en tiempo real vía WebSocket.
- **Backend (`Django 5.1 + DRF + Channels/Daphne`):** Expone la API REST (`GET /api/weather/`, `POST /api/weather/`, `POST /api/weather/fetch/`, `GET /api/dashboard-data/`, `GET /api/weather/export/`), los endpoints del agente (`/api/chat/sessions/`, `/api/chat/sessions/<id>/`, `/api/chat/ask/`) y el consumer WebSocket en `/ws/weather/`.
- **Redis:** Funciona como caché de lecturas recientes por ciudad (TTL configurable mediante `REDIS_CACHE_TTL_SECONDS`, por defecto `300s`) y como broker (`ChannelLayer`) para transmitir actualizaciones en vivo a los clientes conectados.
- **PostgreSQL 16:** Persiste el histórico meteorológico (`WeatherData`: `id`, `city`, `temperature`, `humidity`, `wind_speed`, `timestamp` con índices) y la trazabilidad del agente (`ChatSession`, `ChatMessage`, `AgentToolRun`).
- **OpenWeather API:** Proveedor externo consultado desde el backend con mecanismo de *fallback* automático hacia PostgreSQL ante errores de red, cuotas o ausencia de API key.

---

## Cómo levantar el proyecto con Docker Compose

1. **Clonar el repositorio:**
   ```bash
   git clone https://github.com/johnfredy/clima-realtime-hub.git
   cd clima-realtime-hub
   ```

2. **Configurar las variables de entorno:**
   Copia el archivo de ejemplo (sin credenciales reales) a `.env`:
   ```bash
   cp .env.example .env
   ```
   *(Opcional)* Edita `.env` para agregar tu `OPENWEATHER_API_KEY` y/o `GEMINI_API_KEY` (o `GROQ_API_KEY` si cambias `LLM_MODEL`). Incluso sin llaves externas, el sistema levanta y opera con datos locales y *fallback* a base de datos.

3. **Construir y levantar los servicios:**
   ```bash
   docker compose up --build
   ```
   *(El contenedor `backend` aplica las migraciones de Django automáticamente antes de iniciar Daphne).*

4. **Puntos de acceso:**
   - **Frontend:** `http://localhost:5173`
   - **Backend API:** `http://localhost:8000/api/`
   - **WebSocket:** `ws://localhost:8000/ws/weather/`

---

## Variables de entorno

Definidas en `.env.example`:

| Variable | Descripción | Valor por defecto / ejemplo |
| :--- | :--- | :--- |
| `DJANGO_SECRET_KEY` | Clave secreta de Django | `cambia-esta-clave-en-tu-env-local` |
| `DJANGO_DEBUG` | Modo debug de Django | `True` |
| `DJANGO_ALLOWED_HOSTS` | Hosts permitidos | `localhost,127.0.0.1,backend` |
| `POSTGRES_DB` | Nombre de la base de datos | `weather_db` |
| `POSTGRES_USER` | Usuario de PostgreSQL | `weather_user` |
| `POSTGRES_PASSWORD` | Contraseña de PostgreSQL | `weather_pass` |
| `POSTGRES_HOST` | Host del servicio DB en Docker | `db` |
| `POSTGRES_PORT` | Puerto de PostgreSQL | `5432` |
| `REDIS_HOST` | Host del servicio Redis en Docker | `redis` |
| `REDIS_PORT` | Puerto de Redis | `6379` |
| `REDIS_CACHE_TTL_SECONDS` | Tiempo de vida de caché en segundos | `300` |
| `OPENWEATHER_API_KEY` | API key de OpenWeatherMap | *(vacío por defecto)* |
| `OPENWEATHER_BASE_URL` | URL base de OpenWeatherMap | `https://api.openweathermap.org/data/2.5` |
| `VITE_API_BASE_URL` | URL base del API para el frontend | `http://localhost:8000/api` |
| `VITE_WS_BASE_URL` | URL base WebSocket para el frontend | `ws://localhost:8000` |
| `LLM_MODEL` | Modelo y proveedor para LiteLLM | `gemini/gemini-3.8-flash` |
| `GEMINI_API_KEY` | API key de Google AI Studio (Gemini) | *(vacío por defecto)* |

> **Nota sobre proveedores LLM:** Gracias a LiteLLM, puedes cambiar de proveedor únicamente modificando `.env` sin alterar el código fuente (por ejemplo, `LLM_MODEL=groq/llama-3.3-70b-versatile` con `GROQ_API_KEY=...`).

---

## Endpoints principales

### Parte A — Clima, Dashboard y Tiempo Real
- `GET /api/weather/` — Lista registros paginados (`?city=`, `?page=`, `?page_size=`).
- `POST /api/weather/` — Crea un registro climático manual en PostgreSQL y emite evento WebSocket.
- `POST /api/weather/fetch/` — Consulta OpenWeather (con caché Redis y *fallback* a PostgreSQL), guarda el registro y notifica vía WebSocket.
- `GET /api/dashboard-data/` — Devuelve métricas actuales, series históricas y agregados por ciudad.
- `GET /api/weather/export/` — Exporta el histórico filtrado en CSV compatible con Excel en español (`UTF-8 BOM` y separador `;`).
- `WS /ws/weather/` — Canal en tiempo real para actualizaciones de clima.

### Parte B — Agente conversacional (LiteLLM)
- `GET /api/chat/sessions/` y `POST /api/chat/sessions/` — Lista y crea sesiones de conversación persistentes.
- `GET /api/chat/sessions/<id>/` — Recupera el historial de mensajes y ejecuciones de tools de una sesión.
- `POST /api/chat/ask/` — Procesa una pregunta del usuario (`{"message": "...", "session_id": 1}`), ejecuta tools tipadas si corresponde y devuelve la respuesta con trazabilidad.

---

## Diseño del agente y herramientas (Parte B)

- **Abstracción multi-proveedor con LiteLLM:** El servicio `agent_service.py` invoca `litellm.completion` leyendo `LLM_MODEL` desde entorno, desacoplando la lógica de negocio del proveedor específico.
- **Herramientas tipadas (`agent_tools.py`):**
  - `consultar_clima`: Filtra registros reales en PostgreSQL por ciudad y rango de fechas (`start_date`, `end_date`, `limit`).
  - `calcular_estadistica`: Calcula promedio, mínimo y máximo (`Avg`, `Min`, `Max`) de `temperature`, `humidity` o `wind_speed` directamente mediante consultas ORM en Python/PostgreSQL (nunca delegando aritmética ni SQL libre al LLM).
- **Grounding, abstención y persistencia:** El agente está instruido para respaldar toda cifra con los datos devueltos por las tools (incluyendo filtros, conteos e IDs de evidencia) y abstenerse cuando no existen registros en la base de datos o faltan parámetros. Cada turno persiste `ChatMessage` y `AgentToolRun` en PostgreSQL.

---

## Decisiones técnicas y trade-offs

- **Daphne (ASGI) como servidor único de backend:** Permite servir tanto las peticiones HTTP/REST de DRF como las conexiones WebSocket de Django Channels en el puerto `8000`, simplificando la arquitectura en contenedores.
- **Resiliencia con caché Redis + fallback a PostgreSQL:** Evita saturar la API externa dentro del TTL configurado y garantiza disponibilidad del dashboard incluso sin conexión externa o ante errores `401`/`429`/`503` del proveedor.
- **Normalización de nombres de ciudad:** Las consultas unifican variantes con y sin tilde (ej. `Bogota` / `Bogotá`, `Medellin` / `Medellín`) para mantener consistencia en gráficos, filtros y agregaciones.
- **Exportación CSV con `utf-8-sig`:** Incluye Byte Order Mark y punto y coma (`;`) para apertura directa en Excel sin pérdida de caracteres especiales.

---

## Limitaciones conocidas

- Las API keys recién generadas en OpenWeather pueden tardar algunos minutos en activarse; asimismo, los endpoints gratuitos de proveedores LLM pueden experimentar picos temporales de demanda (`503 Service Unavailable`), los cuales son capturados de forma segura sin exponer trazas internas ni credenciales al cliente.
- El proyecto está diseñado para ejecución local de desarrollo/evaluación mediante Docker Compose (no incluye autenticación de usuarios ni configuración SSL de producción).

---

## Tiempo invertido y metodología

- **Tiempo real invertido:** `4 dias interumpidos por temas laborales`.
- **Metodología:** Desarrollo incremental por etapas (infraestructura Docker, API + caché + WebSockets, frontend interactivo, agente con herramientas tipadas y documentación), apoyado con asistencia de IA y validación manual en navegador, Postman y PostgreSQL.