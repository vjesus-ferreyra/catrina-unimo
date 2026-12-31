# catrina-unimo (Backend)

_Autores: [Víctor Jesús Torres Ferreyra](https://github.com/vjesus-ferreyra) y [Alejandro Govea Martinez](https://github.com/GoveaSQD)_

Backend API para el gestor institucional de motores **Text-to-Speech (TTS)** de la Universidad Montrer, diseñado con arquitectura desacoplada y portable para ejecutarse con **Docker Compose** o **Podman**.

## Arquitectura y decisiones clave

- **FastAPI + Uvicorn (ADR-0002)**: API REST/JSON con validación Pydantic v2 y contrato OpenAPI interactivo en `/docs`.
- **PostgreSQL + Alembic (ADR-0001)**: persistencia de usuarios, proyectos, versiones de guion (RF-07/RF-08), reglas de pronunciación y auditoría de audios.
- **Piper TTS aislado en microservicio (ADR-0003 / RNF-05)**: `tts_service/` ejecuta `OHF-Voice/piper1-gpl` en un contenedor separado vía HTTP detrás de la interfaz `TTSAdapter`, aislando la licencia GPL-3.0 y permitiendo cambiar o sumar motores/voces sin tocar la lógica del API.
- **Auditoría WAV + Exportación MP3**:
  - Todo audio generado se archiva internamente en **WAV sin pérdida** con hash **SHA-256** para auditoría, control de calidad y mejora futura del sistema.
  - Las respuestas de generación y descarga por defecto entregan **MP3** (`ffmpeg`), y el endpoint `/api/v1/audios/{id}/download?format=wav` permite recuperar el WAV maestro.
- **Autenticación desacoplada (RF-09)**: soporta `AUTH_MODE=disabled` (MVP) y `AUTH_MODE=google` (verificación OIDC con lista múltiple de dominios en `ALLOWED_EMAIL_DOMAINS`).
- **Sin semillas acopladas**: las reglas de pronunciación se administran en vivo vía `/api/v1/pronunciation-rules`, manteniendo el backend reutilizable para cualquier proyecto.

## Estructura del proyecto

```text
catrina-unimo/
├── app/
│   ├── adapters/tts/    # Interfaz TTSAdapter, PiperHTTPAdapter y alias de voces
│   ├── api/v1/          # Routers: tts, voices, audios, projects, rules, users, auth, system
│   ├── core/            # Configuración (.env), errores uniformes (RF-06), logs, seguridad
│   ├── db/              # SQLAlchemy 2.0 ORM y gestión de sesiones
│   ├── schemas/         # Contratos Pydantic v2
│   └── services/        # Orquestación TTS, WAV/MP3 (ffmpeg), normalizador, almacenamiento, métricas
├── alembic/             # Migraciones versionadas de PostgreSQL
├── tts_service/         # Microservicio HTTP dedicado a Piper TTS (OHF-Voice/piper1-gpl)
├── tests/               # Plan de pruebas, pruebas unitarias e integración (TDD)
├── compose.yaml         # Orquestación estándar (db + tts + api) para Docker Compose / Podman
└── Dockerfile           # Imagen multi-etapa (base, test, runtime)
```

## Inicio rápido con Contenedores (Docker Compose / Podman)

1. Crea tu archivo de variables de entorno:

```bash
cp .env.example .env
```

2. Levanta los 3 servicios (`db`, `tts` y `api`):

```bash
# Con Docker Compose (servidor físico o Docker Desktop)
docker compose up --build -d

# Con Podman (desarrollo local)
podman compose up --build -d
```

> **Nota sobre primera ejecución**: el servicio `tts` descarga automáticamente las voces configuradas en `TTS_VOICES_TO_PRELOAD` (`es_MX-ald-medium`, `es_MX-claude-high`, `es_ES-davefx-medium`) en el volumen persistente `catrina_voices`. Los arranques posteriores son inmediatos.

3. Verifica la disponibilidad y abre la documentación interactiva:

- Salud básica: `http://localhost:8000/health`
- Salud profunda (API + PostgreSQL + Piper): `http://localhost:8000/api/v1/system/health`
- Swagger / OpenAPI: `http://localhost:8000/docs`

4. Conecta el frontend (`catrina-unimo-frontend`):

En `.env.local` del frontend, apunta:

```dotenv
VITE_API_BASE_URL=http://localhost:8000
```

## Principales endpoints (`/api/v1`)

| Método | Ruta | Descripción |
| --- | --- | --- |
| `POST` | `/api/v1/tts/generate` | Genera monólogo en MP3 y archiva WAV maestro + auditoría en DB |
| `POST` | `/api/v1/tts/dialogue/generate` | Genera diálogo de 2 interlocutores (A/B) en MP3 y archiva WAV maestro |
| `POST` | `/api/v1/tts/normalize` | Normaliza texto español y aplica reglas activas de pronunciación |
| `GET` | `/api/v1/voices` | Lista modelos de voz disponibles (alias frontend + IDs Piper + licencias) |
| `GET` | `/api/v1/audios` | Lista biblioteca e historial de audios (búsqueda y filtros) |
| `GET` | `/api/v1/audios/{id}/download` | Descarga MP3 (`?format=mp3`) o WAV maestro de auditoría (`?format=wav`) |
| `POST` | `/api/v1/projects` | Crea un proyecto con su primera versión de guion |
| `POST` | `/api/v1/projects/{id}/versions` | Guarda una nueva versión corregida del guion (RF-07) |
| `CRUD` | `/api/v1/pronunciation-rules` | Administra reglas dinámicas de pronunciación |
| `GET/POST` | `/api/v1/users` | Gestión de usuarios, `/users/me` y `/users/{id}/history` |
| `GET` | `/api/v1/system/health` | Estado de API, PostgreSQL y Piper TTS |
| `GET` | `/api/v1/system/metrics` | Métricas de producción (audios, horas sintetizadas, caracteres) |
| `GET` | `/api/v1/system/logs` | Últimos eventos del servidor para el panel de TI |

## Pruebas automatizadas y calidad (TDD)

El plan de pruebas completo está en [tests/test_plan.md](./tests/test_plan.md). Para ejecutar toda la suite y el linter dentro del contenedor de pruebas (sin instalar dependencias en el sistema anfitrión):

```bash
# Con Podman
make test
make lint

# Con Docker
make test CONTAINER_ENGINE=docker
make lint CONTAINER_ENGINE=docker
```

## Cómo agregar voces institucionales en el futuro

Cuando tengas un modelo propio entrenado en formato Piper (`.onnx` + `.onnx.json`), solo colócalo dentro del volumen `catrina_voices` (`/data/voices`) y quedará disponible automáticamente en `/api/v1/voices` sin recompilar el backend.
