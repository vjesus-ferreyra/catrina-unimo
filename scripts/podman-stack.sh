#!/usr/bin/env bash
# Orquestador nativo para Podman (sin requerir docker-compose ni podman-compose).
# Mantiene exactamente la misma topología de red y volúmenes que compose.yaml.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ROOT_DIR}/.env"

if [[ -f "${ENV_FILE}" ]]; then
    while IFS= read -r line || [[ -n "${line}" ]]; do
        [[ -z "${line}" || "${line}" =~ ^[[:space:]]*# ]] && continue
        if [[ "${line}" =~ ^[[:space:]]*([A-Za-z_][A-Za-z0-9_]*)=(.*)$ ]]; then
            key="${BASH_REMATCH[1]}"
            val="${BASH_REMATCH[2]}"
            val="${val#\"}"
            val="${val%\"}"
            val="${val#\'}"
            val="${val%\'}"
            export "${key}=${val}"
        fi
    done < "${ENV_FILE}"
fi

NETWORK="catrina-net"
VOL_PG="catrina_pgdata"
VOL_VOICES="catrina_voices"
VOL_AUDIOS="catrina_audios"

POSTGRES_DB="${POSTGRES_DB:-catrina_tts}"
POSTGRES_USER="${POSTGRES_USER:-catrina}"
POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-catrina_dev_password}"
POSTGRES_PORT="${POSTGRES_PORT:-5432}"
API_PORT="${API_PORT:-8000}"
TTS_PORT="${TTS_PORT:-5000}"
TTS_VOICES_TO_PRELOAD="${TTS_VOICES_TO_PRELOAD:-es_MX-ald-medium,es_MX-claude-high,es_ES-davefx-medium}"
CORS_ORIGINS="${CORS_ORIGINS:-http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173}"
AUTH_MODE="${AUTH_MODE:-disabled}"
GOOGLE_CLIENT_ID="${GOOGLE_CLIENT_ID:-}"
ALLOWED_EMAIL_DOMAINS="${ALLOWED_EMAIL_DOMAINS:-}"

ensure_infra() {
    podman network exists "${NETWORK}" || podman network create "${NETWORK}" >/dev/null
    podman volume exists "${VOL_PG}" || podman volume create "${VOL_PG}" >/dev/null
    podman volume exists "${VOL_VOICES}" || podman volume create "${VOL_VOICES}" >/dev/null
    podman volume exists "${VOL_AUDIOS}" || podman volume create "${VOL_AUDIOS}" >/dev/null
}

wait_for_http() {
    local url="$1"
    local label="$2"
    local retries="${3:-60}"
    echo "[catrina] Esperando a ${label} (${url})..."
    for ((i = 1; i <= retries; i++)); do
        if curl -fsS "${url}" >/dev/null 2>&1; then
            echo "[catrina] ${label} listo."
            return 0
        fi
        sleep 2
    done
    echo "[catrina] ERROR: ${label} no respondió a tiempo." >&2
    return 1
}

wait_for_pg() {
    echo "[catrina] Esperando a PostgreSQL (catrina-db)..."
    for ((i = 1; i <= 30; i++)); do
        if podman exec catrina-db pg_isready -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" >/dev/null 2>&1; then
            echo "[catrina] PostgreSQL listo."
            return 0
        fi
        sleep 2
    done
    echo "[catrina] ERROR: PostgreSQL no respondió a tiempo." >&2
    return 1
}

cmd_build() {
    echo "[catrina] Construyendo imagen del motor Piper TTS (catrina-tts:latest)..."
    podman build -t catrina-tts:latest "${ROOT_DIR}/tts_service"
    echo "[catrina] Construyendo imagen del API Backend (catrina-api:latest)..."
    podman build --target runtime -t catrina-api:latest "${ROOT_DIR}"
}

cmd_down() {
    for c in catrina-api catrina-tts catrina-db; do
        if podman container exists "${c}"; then
            echo "[catrina] Deteniendo y eliminando ${c}..."
            podman rm -f "${c}" >/dev/null
        fi
    done
}

cmd_up() {
    ensure_infra
    if [[ "${SKIP_BUILD:-false}" != "true" ]]; then
        cmd_build
    fi
    cmd_down

    echo "[catrina] Iniciando PostgreSQL (catrina-db)..."
    podman run -d --name catrina-db \
        --network "${NETWORK}" --network-alias db \
        -e "POSTGRES_DB=${POSTGRES_DB}" \
        -e "POSTGRES_USER=${POSTGRES_USER}" \
        -e "POSTGRES_PASSWORD=${POSTGRES_PASSWORD}" \
        -p "127.0.0.1:${POSTGRES_PORT}:5432" \
        -v "${VOL_PG}:/var/lib/postgresql/data" \
        docker.io/library/postgres:17-alpine >/dev/null

    echo "[catrina] Iniciando motor Piper TTS aislado (catrina-tts)..."
    podman run -d --name catrina-tts \
        --network "${NETWORK}" --network-alias tts \
        -e "VOICES_DIR=/data/voices" \
        -e "TTS_VOICES_TO_PRELOAD=${TTS_VOICES_TO_PRELOAD}" \
        -p "127.0.0.1:${TTS_PORT}:5000" \
        -v "${VOL_VOICES}:/data/voices" \
        catrina-tts:latest >/dev/null

    wait_for_pg
    wait_for_http "http://127.0.0.1:${TTS_PORT}/health" "Motor Piper TTS" 120

    echo "[catrina] Iniciando API Backend FastAPI (catrina-api)..."
    podman run -d --name catrina-api \
        --network "${NETWORK}" --network-alias api \
        -e "DATABASE_URL=postgresql+psycopg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@db:5432/${POSTGRES_DB}" \
        -e "TTS_SERVICE_URL=http://tts:5000" \
        -e "AUDIO_STORAGE_DIR=/data/audios" \
        -e "CORS_ORIGINS=${CORS_ORIGINS}" \
        -e "AUTH_MODE=${AUTH_MODE}" \
        -e "GOOGLE_CLIENT_ID=${GOOGLE_CLIENT_ID}" \
        -e "ALLOWED_EMAIL_DOMAINS=${ALLOWED_EMAIL_DOMAINS}" \
        -p "127.0.0.1:${API_PORT}:8000" \
        -v "${VOL_AUDIOS}:/data/audios" \
        catrina-api:latest >/dev/null

    wait_for_http "http://127.0.0.1:${API_PORT}/health" "Catrina API Backend" 40

    echo ""
    echo "================================================================"
    echo "  Catrina TTS Stack activo en Podman:"
    echo "  - API Docs (Swagger):   http://localhost:${API_PORT}/docs"
    echo "  - Salud del sistema:    http://localhost:${API_PORT}/api/v1/system/health"
    echo "  - Motor Piper (Docs):   http://localhost:${TTS_PORT}/docs"
    echo "  - PostgreSQL:           127.0.0.1:${POSTGRES_PORT}/${POSTGRES_DB}"
    echo "================================================================"
}

cmd_status() {
    podman ps --filter "name=catrina-" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
}

cmd_logs() {
    local svc="${1:-catrina-api}"
    podman logs -f "${svc}"
}

case "${1:-help}" in
    up) cmd_up ;;
    down) cmd_down ;;
    build) cmd_build ;;
    restart) cmd_down && cmd_up ;;
    status) cmd_status ;;
    logs) cmd_logs "${2:-catrina-api}" ;;
    *)
        echo "Uso: $0 {up|down|restart|build|status|logs [catrina-api|catrina-tts|catrina-db]}"
        exit 1
        ;;
esac
