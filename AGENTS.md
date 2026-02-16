# AGENTS.md

Instrucciones para agentes de IA que trabajen en este proyecto.

## Resumen del proyecto

Proyecto de design system: normaliza tokens (colores → OKLCH, spacing/typography → em) y genera paletas de colores inspiradas en ciudades.

## Setup

```bash
pip install -r requirements.txt

# Ollama local (por defecto)
ollama serve
ollama pull qwen2.5-coder
```

Variables de entorno en `.env` (copiar desde `.env.example`):

- `OLLAMA_MODEL`, `OLLAMA_BASE_URL` – Ollama local (por defecto)
- `USE_OPENAI=1` y `OPENAI_API_KEY` – Usar OpenAI en lugar de Ollama

## Comandos principales

| Comando | Descripción |
|---------|-------------|
| `ollama run design-system-chat` | Chat conversacional: traduce hex→OKLCH, px→em (no ejecuta) |
| `python agent-design-system.py` | Agente: normaliza tokens en archivos (determinista) |
| `python agent.py "Paleta Barcelona"` | Genera paleta de colores en `~/Desktop/{ciudad}/` |

**Modelo chat:** `ollama create design-system-chat -f Modelfile.chat` (una vez)

## Design system

- **Ubicación**: `design-system/`
- **Archivos**: `colors.json`, `spacing.json`, `typography.json`

**Convenciones:**

- Colores: formato **OKLCH** (no HEX)
- Spacing y typography: unidades **em** (base 16px)

**Normalización de tokens (determinista):** Ejecutar siempre `python agent-design-system.py`. No intentar convertir colores o unidades manualmente: el script es la fuente de verdad para mantener consistencia.

## Estilo de código

- Python 3.11+
- Docstrings en español
- Usar `pathlib.Path` para rutas

## Estructura del repositorio

```
.
├── agent-design-system.py   # Agente de normalización (determinista)
├── agent.py                 # Generador de paletas por ciudad
├── design-system/           # Tokens (colors, spacing, typography)
├── requirements.txt
└── .env                     # Configuración local (no versionado)
```
