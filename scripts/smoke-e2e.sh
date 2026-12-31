#!/usr/bin/env bash
# Prueba extremo a extremo (E2E) contra el stack levantado (API :8000 + Piper :5000 + PostgreSQL).
set -euo pipefail

API_URL="${API_URL:-http://127.0.0.1:8000}"
TTS_URL="${TTS_URL:-http://127.0.0.1:5000}"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT

echo "1) Verificando Swagger UI (/docs) en API y Motor Piper..."
API_DOCS_CODE=$(curl -s -o /dev/null -w "%{http_code}" "${API_URL}/docs")
TTS_DOCS_CODE=$(curl -s -o /dev/null -w "%{http_code}" "${TTS_URL}/docs")
echo "   API /docs -> HTTP ${API_DOCS_CODE} | Piper /docs -> HTTP ${TTS_DOCS_CODE}"
[[ "${API_DOCS_CODE}" == "200" && "${TTS_DOCS_CODE}" == "200" ]]

echo "2) Verificando salud profunda (API + PostgreSQL + Piper)..."
curl -fsS "${API_URL}/api/v1/system/health"
echo ""

echo "3) Listando voces reales cargadas en Piper..."
curl -fsS "${API_URL}/api/v1/voices"
echo ""

echo "4) Probando inspección de fonemas IPA en motor independiente (/phonemize)..."
curl -fsS -X POST "${TTS_URL}/phonemize" \
    -H "Content-Type: application/json" \
    -d '{"text":"Hola desde la Universidad Montrer.","voice":"es_MX-ald-medium"}'
echo ""

echo "5) Generando monólogo real en español (MP3 export + WAV auditoría)..."
curl -fsS -D "${TMP_DIR}/mono.headers" -o "${TMP_DIR}/mono.mp3" \
    -X POST "${API_URL}/api/v1/tts/generate" \
    -H "Content-Type: application/json" \
    -d '{"text":"Hola, esta es una prueba real del motor Piper en español de México.","voice_id":"es_MX_1","speed":1.0}'

AUDIO_ID=$(grep -i '^x-audio-id:' "${TMP_DIR}/mono.headers" | awk '{print $2}' | tr -d '\r')
MP3_SIZE=$(wc -c < "${TMP_DIR}/mono.mp3")
echo "   Monólogo generado -> audio_id=${AUDIO_ID}, mp3=${MP3_SIZE} bytes"
[[ "${MP3_SIZE}" -gt 2000 ]]

echo "6) Verificando descarga del maestro WAV de auditoría (?format=wav)..."
curl -fsS -o "${TMP_DIR}/audit.wav" "${API_URL}/api/v1/audios/${AUDIO_ID}/download?format=wav"
WAV_SIZE=$(wc -c < "${TMP_DIR}/audit.wav")
WAV_MAGIC=$(head -c 4 "${TMP_DIR}/audit.wav")
echo "   Auditoría WAV -> ${WAV_SIZE} bytes, cabecera=${WAV_MAGIC}"
[[ "${WAV_MAGIC}" == "RIFF" && "${WAV_SIZE}" -gt 5000 ]]

echo "7) Generando diálogo real de 2 interlocutores (es_MX_1 y es_MX_2)..."
curl -fsS -o "${TMP_DIR}/dialogue.mp3" \
    -X POST "${API_URL}/api/v1/tts/dialogue/generate" \
    -H "Content-Type: application/json" \
    -d '{"voice_a_id":"es_MX_1","voice_b_id":"es_MX_2","utterances":[{"speaker":"A","text":"Hola, ¿ya funciona el sistema Catrina?"},{"speaker":"B","text":"Sí, ya estamos generando diálogos en español de México."}]}'
DIAL_SIZE=$(wc -c < "${TMP_DIR}/dialogue.mp3")
echo "   Diálogo generado -> mp3=${DIAL_SIZE} bytes"
[[ "${DIAL_SIZE}" -gt 4000 ]]

echo "8) Consultando métricas reales en PostgreSQL..."
curl -fsS "${API_URL}/api/v1/system/metrics"
echo ""
echo ""
echo "=== VERIFICACIÓN E2E COMPLETADA CON ÉXITO ==="
