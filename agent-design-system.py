"""
🎯 Agente de design system (modo ejecución)

Misión: mantener coherencia y convertir tokens a formatos modernos.

1. Inspecciona la carpeta, detecta inconsistencias
2. Convierte colores (hex) → OKLCH
3. Convierte spacing y typography (px) → em

Para chat conversacional (solo traduce, no ejecuta): ollama run design-system-chat
  (crear modelo antes: ollama create design-system-chat -f Modelfile.chat)

Uso: python agent-design-system.py
"""

import json
import os
import re
import urllib.request
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass

try:
    from coloraide import Color
except ImportError:
    Color = None  # fallback si no hay coloraide

from openai import OpenAI

BASE = Path(__file__).parent / "design-system"
BASE.mkdir(exist_ok=True)


def listar_archivos(carpeta: str = ".") -> str:
    """Lista los archivos del design system. OBLIGATORIO llamar primero."""
    if not BASE.exists():
        return f"Error: {BASE} no existe"
    files = [f.name for f in BASE.iterdir() if f.is_file()]
    return json.dumps(files) if files else "[] (carpeta vacía)"


def leer_archivo(archivo: str) -> str:
    """Lee el contenido de un archivo. Usa esto para ver qué hay antes de cambiar."""
    p = BASE / archivo
    if not p.exists():
        return f"Error: {archivo} no existe"
    return p.read_text(encoding="utf-8")


def escribir_archivo(archivo: str, contenido: str) -> str:
    """Escribe o sobrescribe un archivo del design system."""
    p = BASE / archivo
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(contenido, encoding="utf-8")
    return f"Escrito: {archivo}"


DUPLICADOS_CONCEPTUALES = [{"primary", "primario"}, {"secondary", "secundario"}, {"success", "exito"}]


def analizar_tokens(contenido_json: str) -> str:
    """Analiza tokens JSON y devuelve problemas (nombres duplicados, formatos mezclados, etc)."""
    try:
        data = json.loads(contenido_json)
    except json.JSONDecodeError as e:
        return f"JSON inválido: {e}"
    issues = []
    if isinstance(data, dict):
        keys_lower = {k.lower() for k in data.keys()}
        for grupo in DUPLICADOS_CONCEPTUALES:
            found = grupo & keys_lower
            if len(found) > 1:
                issues.append(f"Inconsistencia: {', '.join(found)} (elegir uno)")
    return "OK" if not issues else "; ".join(issues)


def _hex_to_oklch(hex_val: str) -> str:
    """Convierte #RRGGBB a oklch(L C H)."""
    if not Color:
        return hex_val
    try:
        c = Color(hex_val)
        return c.convert("oklch").to_string()
    except Exception:
        return hex_val


def _convert_colors_recursive(obj):
    """Recorre el JSON y convierte valores hex a OKLCH."""
    if isinstance(obj, dict):
        return {k: _convert_colors_recursive(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_convert_colors_recursive(v) for v in obj]
    if isinstance(obj, str) and re.match(r"^#[0-9A-Fa-f]{3,8}$", obj):
        return _hex_to_oklch(obj)
    return obj


def convertir_colores_a_oklch(contenido_json: str) -> str:
    """Convierte todos los valores hex en el JSON de colores a OKLCH."""
    try:
        data = json.loads(contenido_json)
    except json.JSONDecodeError as e:
        return f"Error JSON: {e}"
    converted = _convert_colors_recursive(data)
    return json.dumps(converted, indent=2, ensure_ascii=False)


def _px_to_em(val: str, base: float = 16) -> str:
    """Convierte '12px' a '0.75em', etc. Valores sin px se devuelven igual."""
    m = re.match(r"^([\d.]+)\s*px$", str(val).strip())
    if m:
        num = float(m.group(1))
        em = round(num / base, 4)
        return f"{em}em"
    return str(val)


def _convert_px_to_em_recursive(obj, base: float = 16):
    """Recorre el JSON y convierte valores con px a em."""
    if isinstance(obj, dict):
        return {k: _convert_px_to_em_recursive(v, base) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_convert_px_to_em_recursive(v, base) for v in obj]
    if isinstance(obj, str) and "px" in obj.lower():
        return _px_to_em(obj, base)
    return obj


def convertir_a_em(contenido_json: str, base_px: float = 16) -> str:
    """Convierte valores con px a em (p. ej. spacing, font-size). base_px=16 por defecto."""
    try:
        data = json.loads(contenido_json)
    except json.JSONDecodeError as e:
        return f"Error JSON: {e}"
    converted = _convert_px_to_em_recursive(data, base_px)
    return json.dumps(converted, indent=2, ensure_ascii=False)


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "listar_archivos",
            "description": "Lista archivos en la carpeta. SIEMPRE llama esto PRIMERO para saber qué existe.",
            "parameters": {"type": "object", "properties": {"carpeta": {"type": "string", "description": "Usa '.' para listar la carpeta design-system"}}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "leer_archivo",
            "description": "Lee el contenido de un archivo. Usa esto antes de modificar o para detectar problemas.",
            "parameters": {"type": "object", "properties": {"archivo": {"type": "string"}}, "required": ["archivo"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "analizar_tokens",
            "description": "Analiza JSON de tokens y devuelve inconsistencias (nombres duplicados, etc).",
            "parameters": {"type": "object", "properties": {"contenido_json": {"type": "string"}}, "required": ["contenido_json"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "escribir_archivo",
            "description": "Crea o sobrescribe un archivo.",
            "parameters": {
                "type": "object",
                "properties": {"archivo": {"type": "string"}, "contenido": {"type": "string"}},
                "required": ["archivo", "contenido"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "convertir_colores_a_oklch",
            "description": "Convierte colores hex en JSON a OKLCH. Pasa el contenido de colors.json.",
            "parameters": {"type": "object", "properties": {"contenido_json": {"type": "string"}}, "required": ["contenido_json"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "convertir_a_em",
            "description": "Convierte valores px a em en JSON (spacing, typography). base_px=16 por defecto.",
            "parameters": {
                "type": "object",
                "properties": {
                    "contenido_json": {"type": "string"},
                    "base_px": {"type": "number", "description": "Base para em (default 16)"},
                },
                "required": ["contenido_json"],
            },
        },
    },
]


def run_tool(name: str, args: dict) -> str:
    if name == "listar_archivos":
        return listar_archivos(args.get("carpeta", "."))
    if name == "leer_archivo":
        return leer_archivo(args.get("archivo", ""))
    if name == "analizar_tokens":
        return analizar_tokens(args.get("contenido_json", "{}"))
    if name == "escribir_archivo":
        return escribir_archivo(args.get("archivo", ""), args.get("contenido", ""))
    if name == "convertir_colores_a_oklch":
        return convertir_colores_a_oklch(args.get("contenido_json", "{}"))
    if name == "convertir_a_em":
        return convertir_a_em(args.get("contenido_json", "{}"), args.get("base_px", 16))
    return f"Herramienta desconocida: {name}"


def main():
    prompt = """Revisa el design system en ./design-system.

1. Lista los archivos
2. Lee colors.json, spacing.json, typography.json (los que existan)
3. Detecta inconsistencias en colores (analizar_tokens)
4. CONVIERTE colores hex → OKLCH con convertir_colores_a_oklch
5. CONVIERTE spacing y typography: valores px → em con convertir_a_em (base 16)
6. Escribe los archivos actualizados con escribir_archivo

Crea typography.json o spacing.json si no existen (con em desde el principio)."""

    use_openai = os.getenv("USE_OPENAI", "").lower() in ("1", "true", "yes")
    api_key = os.getenv("OPENAI_API_KEY")
    if use_openai and api_key:
        client = OpenAI(api_key=api_key)
        model = "gpt-4o-mini"
    else:
        # Ollama local (por defecto)
        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1").rstrip("/")
        model = os.getenv("OLLAMA_MODEL", "qwen2.5-coder")
        base_host = base_url.replace("/v1", "").rstrip("/")
        try:
            urllib.request.urlopen(f"{base_host}/api/tags", timeout=3)
        except Exception as e:
            print("❌ Ollama no responde. ¿Está ejecutándose? Ejecuta: ollama serve")
            print(f"   {base_host}")
            raise SystemExit(1) from e
        client = OpenAI(base_url=base_url if "/v1" in base_url else f"{base_host}/v1", api_key="ollama")

    messages = [{"role": "user", "content": prompt}]
    max_turns = 15

    print("🎯 AGENTE DE DESIGN SYSTEM")
    print(f"   Modelo: {model} (Ollama local)" if not (use_openai and api_key) else f"   Modelo: {model} (OpenAI)")
    print("   Sin inspección previa, un prompt generaría a ciegas.\n")

    for turn in range(max_turns):
        try:
            r = client.chat.completions.create(model=model, messages=messages, tools=TOOLS, tool_choice="auto")
        except Exception as e:
            err = str(e).lower()
            if "not found" in err or "404" in err:
                print(f"❌ Modelo '{model}' no encontrado en Ollama.")
                print(f"   Instálalo con: ollama pull {model}")
                raise SystemExit(1) from e
            raise
        msg = r.choices[0].message

        if msg.content:
            txt = (msg.content or "")[:400]
            print(f"💬 {txt}{'...' if len(msg.content or '') > 400 else ''}\n")

        if not msg.tool_calls:
            print("✅ Fin")
            break

        assistant_msg = {"role": "assistant", "content": msg.content or None}
        if hasattr(msg, "tool_calls") and msg.tool_calls:
            assistant_msg["tool_calls"] = [
                {"id": tc.id, "type": "function", "function": {"name": tc.function.name, "arguments": tc.function.arguments or "{}"}}
                for tc in msg.tool_calls
            ]
        messages.append(assistant_msg)

        for tc in msg.tool_calls:
            name = tc.function.name
            args = json.loads(tc.function.arguments or "{}")
            arg_str = json.dumps(args, ensure_ascii=False)
            print(f"🔧 {name}({arg_str[:80]}{'...' if len(arg_str) > 80 else ''})")
            result = run_tool(name, args)
            print(f"   → {result[:150]}{'...' if len(result) > 150 else ''}\n")
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})

    print(f"\n📁 Resultado en: {BASE.absolute()}")


if __name__ == "__main__":
    main()
