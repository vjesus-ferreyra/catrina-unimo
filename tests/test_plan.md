# Plan de Pruebas Automatizadas — Catrina TTS Backend

Este plan define la especificación ejecutable del backend **antes** de su implementación (enfoque TDD), asegurando compatibilidad total con el frontend ([catrina-unimo-frontend](../../catrina-unimo-frontend)) y trazabilidad contra los requisitos de la bóveda (RF-01 a RF-09, RNF-01 a RNF-06).

## Estrategia por capas

| Nivel | Carpeta | Objetivo | Dependencias externas |
| --- | --- | --- | --- |
| **Unitarias** (`@pytest.mark.unit`) | `tests/unit/` | Validar lógica pura: procesador de audio (WAV/MP3/pausas), normalizador de texto en español + reglas dinámicas, adaptador TTS (RNF-05) y política de seguridad/dominios. | Ninguna (usa `ffmpeg` local para pruebas de codificación MP3). |
| **Integración** (`@pytest.mark.integration`) | `tests/integration/` | Validar todos los endpoints FastAPI, contratos HTTP/JSON/binarios, CORS (`Access-Control-Expose-Headers`), persistencia en base de datos, auditoría WAV y manejo uniforme de errores (RF-06). | Base de datos aislada por prueba + `FakeTTSAdapter` determinista que genera audio WAV real. |
| **E2E (opcional)** (`@pytest.mark.e2e`) | `tests/e2e/` | Smoke test contra contenedores levantados (`api` + `tts` Piper real + `db` PostgreSQL). | Contenedores levantados vía Compose. |

## Matriz de trazabilidad

| ID | Requisito / Contrato | Casos de prueba | Archivo |
| --- | --- | --- | --- |
| RF-01, RF-02, RF-05 | Generación de narración (`POST /api/v1/tts/generate`), velocidad, selección por alias (`es_MX_1`) o ID canónico, respuesta MP3 con `Content-Disposition` | Generación exitosa MP3, validación de texto vacío / >20,000 chars / velocidad inválida / voz desconocida, pausa por `\n\n` | `tests/integration/test_tts_api.py` |
| RF-03, RF-04 | Diálogo 2 interlocutores (`POST /api/v1/tts/dialogue/generate`), orden y asignación A/B | Generación de diálogo multiparte MP3, orden preservado, rechazo de diálogo sin ambos interlocutores o intervenciones vacías | `tests/integration/test_tts_api.py` |
| RF-06 | Reporte uniforme de errores cuando el motor falla o no está disponible | Error 502/503 con cuerpo `{code, message, utterance_index}` en fallo total y fallo parcial en la intervención N | `tests/integration/test_tts_api.py`, `tests/unit/test_tts_adapter.py` |
| RF-07, RF-08 | Persistencia de proyectos, versiones de guion, auditoría WAV interna y biblioteca de audios | Creación de proyecto, nuevas versiones de guion, verificación de archivo WAV íntegro en disco con SHA-256, descarga en MP3 (exportación) y WAV (auditoría), filtrado y borrado | `tests/integration/test_audios_api.py`, `tests/integration/test_projects_api.py` |
| RF-09 | Cuentas, roles y modo de autenticación desacoplado (pendiente de dominio institucional) | `AUTH_MODE=disabled` permite operación MVP; `AUTH_MODE=google` exige token válido y valida lista múltiple de dominios permitidos; CRUD básico de `/api/v1/users`, `/users/me`, `/users/{id}/history` | `tests/unit/test_security.py`, `tests/integration/test_users_api.py` |
| RNF-01 | Normalización de texto español (`POST /api/v1/tts/normalize`) sin semillas acopladas | Normalización genérica (espacios, símbolos, moneda, porcentajes) + aplicación de reglas dinámicas creadas vía `/api/v1/pronunciation-rules` | `tests/unit/test_normalizer.py`, `tests/integration/test_rules_api.py` |
| RNF-04 | Auditoría e integridad de audios | Almacenamiento de WAV maestro inmutable en volumen + hash SHA-256 + registro de usuario/tiempos/errores | `tests/unit/test_audio_processor.py`, `tests/integration/test_audios_api.py` |
| RNF-05 | Desacoplamiento del motor TTS | Interfaz `TTSAdapter` intercambiable, resolución de alias, `PiperHTTPAdapter` traduce errores HTTP y `length_scale = 1 / speed` | `tests/unit/test_tts_adapter.py` |
| Operación / TI | Salud de servicios, métricas de producción y visor de logs | `GET /health`, `GET /api/v1/system/health`, `GET /api/v1/system/metrics`, `GET /api/v1/system/logs`, `GET /api/v1/voices` | `tests/integration/test_system_api.py`, `tests/integration/test_voices_api.py` |
