# Guía Rápida de Grabación — Prototipo de Voz (Español de México)

Esta carpeta contiene un kit completo y progresivo de **155 oraciones** pensado para que grabes primero tu voz (y después tu compañero la suya) de forma cómoda, clara y natural, sin trabalenguas innecesarios.

## Estructura del kit

| Archivo | Contenido | Duración aprox. por clip | Tiempo total estimado |
| --- | --- | --- | --- |
| [01_frases_cortas.md](./01_frases_cortas.md) | **50 frases cortas** (saludos, confirmaciones, preguntas breves, expresiones y palabras compuestas simples) | 2 – 3.5 s | ~3 – 4 min |
| [02_frases_medianas.md](./02_frases_medianas.md) | **50 frases medianas** (narración natural, entorno universitario/técnico y palabras compuestas cotidianas) | 4 – 6 s | ~5 – 6 min |
| [03_guiones_largos.md](./03_guiones_largos.md) | **3 guiones largos** con la misma estructura (*Introducción → Desarrollo → Cierre*) en 3 niveles: **Fácil**, **Medio-medio** y **Elaborado cómodo** (55 oraciones en total) | 5 – 8 s por oración | ~7 – 9 min |

**Total del kit base**: ~15 a 20 minutos de audio limpio (~155 clips), ideales para tu primera prueba de *fine-tuning* nativo en Piper con `--model.warmstart_ckpt` sobre un checkpoint `es_MX`.

> **Tip importante sobre los 3 guiones largos**: cada guion largo está escrito como un texto continuo con sentido completo (para que mantengas una entonación natural y fluida de principio a fin), pero dividido en oraciones numeradas de 5 a 8 segundos. Así puedes grabarlo con comodidad y alimentarlo **nativamente a Piper** sin provocar saturación de los **6 GB de VRAM** de tu RTX 3050.

## Consejos prácticos antes de presionar "Grabar"

1. **Tono real, no de locutor exagerado**: habla exactamente como quieres que suene el sistema en clases y podcasts (claro, tranquilo y constante).
2. **Misma distancia y misma habitación**: mantente a unos 15–20 cm del micrófono; si grabas en dos días distintos, intenta conservar la misma posición y ganancia de entrada.
3. **Respeta comas y signos**: una coma es una pausa corta natural; `¿...?` y `¡...!` le enseñan a Piper la curva melódica del español de México.
4. **Si te trabas en una frase**: no sigas apurado; detente un segundo, respira y vuelve a grabar esa sola línea tranquila.
5. **Agua natural a la mano**: evita café o bebidas muy frías justo antes de grabar (reducen clics de saliva).

## Archivos listos para Piper nativo

- Para **`piper-recording-studio`**: usa [prompts_piper_recording_studio.txt](./prompts_piper_recording_studio.txt) (una oración por línea, en orden: cortas → medianas → 3 guiones largos).
- Para **grabación manual (Audacity / Reaper / OBS)**: usa [metadata_completo.csv](./metadata_completo.csv) con formato LJSpeech estándar (`id|texto`).
