# Voice Lab — Laboratorio Independiente de Voz (Piper TTS Nativo / es_MX)

Este módulo vive separado del backend principal para que puedas:
1. **Grabar tu voz (y luego la de tu compañero)** con guiones diseñados específicamente para español de México (`es_MX`), progresivos y cómodos de leer en voz alta.
2. **Entrenar de forma 100 % nativa con Piper (`OHF-Voice/piper1-gpl`)**, usando `piper-recording-studio` y `python3 -m piper_tts.train fit`.
3. **Probar y afinar pronunciaciones en vivo** en el motor aislado (`http://localhost:5000/docs`, endpoints `/lexicon`, `/phonemize` y `/synthesize`).

---

## Recomendaciones para tu hardware detectado

| Componente | Detectado en tu equipo | Parámetro nativo recomendado en Piper |
| --- | --- | --- |
| **CPU** | AMD HawkPoint (12 hilos) | `--data.num_workers 4` |
| **RAM** | 14 GiB | Mantener clips de **2 a 9 segundos** |
| **GPU** | **NVIDIA GeForce RTX 3050 6 GB Laptop** | `--data.batch_size 8` y `--trainer.precision 16-mixed` + `--model.warmstart_ckpt` |

> **Nota de GPU**: Si `nvidia-smi` muestra `Driver/library version mismatch`, reinicia tu equipo una vez para sincronizar el driver NVIDIA con el kernel antes de iniciar el entrenamiento.

---

## Guiones listos para grabar (Tu voz / Voz de tu compañero)

Entra a [prompts/guion_voz_prototipo/](./prompts/guion_voz_prototipo/):
- [00_guia_de_grabacion.md](./prompts/guion_voz_prototipo/00_guia_de_grabacion.md) — Consejos de micrófono, ritmo y uso con `piper-recording-studio`.
- [01_frases_cortas.md](./prompts/guion_voz_prototipo/01_frases_cortas.md) — **50 frases cortas** (2–3.5 s): ritmo ágil, respuestas, preguntas y palabras compuestas cotidianas.
- [02_frases_medianas.md](./prompts/guion_voz_prototipo/02_frases_medianas.md) — **50 frases medianas** (4–6 s): tono natural/académico con palabras compuestas fáciles de articular.
- [03_guiones_largos.md](./prompts/guion_voz_prototipo/03_guiones_largos.md) — **3 guiones largos coherentes** con la misma estructura (*Introducción → Desarrollo → Cierre*) en 3 niveles progresivos: **Fácil**, **Medio-medio** y **Elaborado pero cómodo de decir** (55 oraciones numeradas listas para Piper).
- [prompts_piper_recording_studio.txt](./prompts/guion_voz_prototipo/prompts_piper_recording_studio.txt) — Archivo plano (1 frase por línea) listo para importar directo en **`piper-recording-studio`**.
- [metadata_completo.csv](./prompts/guion_voz_prototipo/metadata_completo.csv) — Archivo LJSpeech (`id|texto`) listo para entrenamiento nativo si grabas con Audacity u otra herramienta.

*(También siguen disponibles los guiones complementarios [01_calibracion_fonetica_es_mx.md](./prompts/01_calibracion_fonetica_es_mx.md) y [02_corpus_academico_y_conversacional_es_mx.md](./prompts/02_corpus_academico_y_conversacional_es_mx.md) cuando quieras ampliar tu corpus a 300–355 clips.)*

---

## Flujo nativo oficial de Piper (`OHF-Voice/piper1-gpl`)

### 1. Grabar el dataset
- **Opción A (nativa recomendada)**: usar [`piper-recording-studio`](https://github.com/rhasspy/piper-recording-studio) cargando `prompts_piper_recording_studio.txt`. Te muestra una frase a la vez en el navegador, grabas con barra espaciadora y exporta directamente la carpeta `wavs/` + `metadata.csv`.
- **Opción B (Audacity / DAW)**: grabas en WAV mono y nombras cada clip según `metadata_completo.csv` (`cor_001.wav`, `med_001.wav`, `lf_001.wav`, etc.). Opcionalmente puedes verificar formato/duración/clipping con [scripts/validate_dataset.py](./scripts/validate_dataset.py).

### 2. Entrenar nativamente con `piper_tts.train` (fine-tuning desde checkpoint `es_MX`)
Descarga un checkpoint base en español de México (`.ckpt`) desde `rhasspy/piper-checkpoints` en Hugging Face (por ejemplo `es_MX-ald-medium` para voz masculina o `es_MX-claude-high` para voz femenina) y ejecuta directamente el comando nativo de `OHF-Voice/piper1-gpl`:

```bash
python3 -m piper_tts.train fit \
  --data.voice_name "voz_victor_es_mx" \
  --data.csv_path /ruta/a/tu_dataset/metadata.csv \
  --data.audio_dir /ruta/a/tu_dataset/wavs \
  --data.espeak_voice "es-419" \
  --data.cache_dir /ruta/a/tu_dataset/cache \
  --data.config_path /ruta/a/tu_dataset/voz_victor_es_mx.onnx.json \
  --data.batch_size 8 \
  --data.num_workers 4 \
  --model.sample_rate 22050 \
  --model.warmstart_ckpt /ruta/al/checkpoint_base_es_mx.ckpt \
  --trainer.accelerator gpu \
  --trainer.devices 1 \
  --trainer.precision 16-mixed \
  --trainer.max_epochs 1000
```

### 3. Exportar nativamente a ONNX y probar en Catrina
```bash
python3 -m piper_tts.train.export_onnx \
  --checkpoint /ruta/a/lightning_logs/version_0/checkpoints/last.ckpt \
  --output-file voz_victor_es_mx.onnx
```

Copia `voz_victor_es_mx.onnx` y `voz_victor_es_mx.onnx.json` dentro del volumen `catrina_voices` (`/data/voices`) y quedará disponible automáticamente en `http://localhost:5000/docs` y `http://localhost:8000/api/v1/voices`.
