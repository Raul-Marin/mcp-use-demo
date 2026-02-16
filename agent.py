"""
🎨 Design System Agent
Genera sistemas de colores con Ollama (local) o OpenAI.
Crea HTML final con paleta, map, temperatura, CSS y JSON copiables.

Uso:
  python agent.py                           # Prompt por defecto
  python agent.py "Paleta Barcelona"        # Ciudad en el prompt
"""

import os
import sys
import json
import re
import urllib.request
import urllib.parse
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass

try:
    from openai import OpenAI
except ImportError:
    print("pip install openai python-dotenv")
    exit(1)

BRIEF_DEFAULT = """Crea un sistema de colores inspirado en Barcelona:
- Primario: azul mediterráneo
- Secundario: gris piedra
- Success, error, warning
Escalas 50-900. Formato hex."""

PROMPT_SISTEMA = """Eres experto en sistemas de diseño. Responde SOLO JSON válido.
Formato: {"colores": {...}, "css": "string", "descripcion": "string", "ciudad": "NombreCiudad"}
- colores: primario, secundario, success, error, warning (50-900 hex)
- css: variables CSS
- descripcion: breve
- ciudad: ciudad que inspira la paleta (ej: Barcelona, Paris, Tokyo)"""


def crear_cliente():
    use_openai = os.getenv("USE_OPENAI", "").lower() in ("1", "true", "yes")
    api_key = os.getenv("OPENAI_API_KEY")

    if use_openai and api_key:
        return OpenAI(api_key=api_key), "gpt-4o-mini", "openai"

    base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
    model = os.getenv("OLLAMA_MODEL", "qwen3-coder:480b-cloud")
    client = OpenAI(base_url=base, api_key="ollama")
    return client, model, "ollama"


def generar(brief: str) -> dict:
    client, model, provider = crear_cliente()
    try:
        r = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": PROMPT_SISTEMA},
                {"role": "user", "content": brief},
            ],
            temperature=0.7,
        )
    except Exception as e:
        err = str(e).lower()
        if provider == "ollama":
            if "connection" in err or "refused" in err:
                api_key = os.getenv("OPENAI_API_KEY")
                if api_key:
                    client = OpenAI(api_key=api_key)
                    model = "gpt-4o-mini"
                    r = client.chat.completions.create(
                        model=model,
                        messages=[
                            {"role": "system", "content": PROMPT_SISTEMA},
                            {"role": "user", "content": brief},
                        ],
                        temperature=0.7,
                    )
                else:
                    print("Ollama no corre. Ejecuta: ollama serve")
                    exit(1)
            elif "not found" in err or "404" in err:
                print("Modelo no encontrado. ollama list → ollama run <modelo>")
                exit(1)
            else:
                raise
        else:
            raise

    txt = r.choices[0].message.content.strip()
    if txt.startswith("```"):
        txt = txt.split("```")[1]
        if txt.startswith("json"):
            txt = txt[4:]
    txt = txt.strip()
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        return {"colores": {}, "css": txt, "descripcion": "Generado"}


def _extraer_ciudad(brief: str, datos: dict) -> str:
    """Extrae la ciudad del JSON o del brief."""
    ciudad = datos.get("ciudad", "").strip() or ""
    if not ciudad:
        for name in ["Barcelona", "Madrid", "Paris", "Tokyo", "London", "New York", "Berlin", "Roma", "Lisboa", "Sevilla", "Valencia"]:
            if name.lower() in brief.lower():
                return name
    return ciudad or "Barcelona"


def _carpeta_destino(brief: str, datos: dict) -> Path:
    """Carpeta en Escritorio con nombre de la ciudad."""
    ciudad = _extraer_ciudad(brief, datos)
    nombre = re.sub(r"[^\w\s-]", "", ciudad).strip().replace(" ", "-") or "paleta"
    return Path.home() / "Desktop" / nombre


def guardar(datos: dict, carpeta: str = "/tmp/design-output"):
    Path(carpeta).mkdir(parents=True, exist_ok=True)
    p = Path(carpeta)
    if datos.get("colores"):
        (p / "colors.json").write_text(json.dumps(datos["colores"], indent=2, ensure_ascii=False), encoding="utf-8")
    if datos.get("css"):
        (p / "colors.css").write_text(datos["css"], encoding="utf-8")
    desc = datos.get("descripcion", "Sistema de colores")
    (p / "README.md").write_text(f"# Sistema de Diseño\n\n{desc}\n", encoding="utf-8")
    return str(p)


def _obtener_geo_y_clima(ciudad: str):
    """Obtiene lat, lon y temperatura actual. Retorna (lat, lon, temp) o (41.76, -2.47, None) si falla."""
    try:
        url = f"https://geocoding-api.open-meteo.com/v1/search?name={urllib.parse.quote(ciudad)}&count=1"
        with urllib.request.urlopen(url, timeout=5) as r:
            data = json.loads(r.read().decode())
        if not data.get("results"):
            return 41.76, -2.47, None
        r = data["results"][0]
        lat, lon = r["latitude"], r["longitude"]
        url2 = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m"
        with urllib.request.urlopen(url2, timeout=5) as r2:
            w = json.loads(r2.read().decode())
        temp = w.get("current", {}).get("temperature_2m")
        return lat, lon, temp
    except Exception:
        return 41.76, -2.47, None


def generar_html(datos: dict, carpeta: str = "/tmp/design-output", brief: str = ""):
    """Genera HTML con paleta, mapa, temperatura, CSS y JSON copiables. Estilo shadcn/minimal."""
    ciudad = _extraer_ciudad(brief, datos)
    lat, lon, temp = _obtener_geo_y_clima(ciudad)
    bbox = f"{lon-0.04},{lat-0.03},{lon+0.04},{lat+0.03}"
    map_url = f"https://www.openstreetmap.org/export/embed.html?bbox={bbox}&layer=mapnik&marker={lat},{lon}"

    css_content = datos.get("css", "")
    json_content = json.dumps(datos.get("colores") or {}, indent=2, ensure_ascii=False)
    primario = "#3b82f6"
    if datos.get("colores") and "primario" in datos["colores"]:
        p = datos["colores"]["primario"]
        primario = p.get("500", p) if isinstance(p, dict) else p

    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Paleta {ciudad}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
  <style>
:root {{ --primary: {primario}; --border: #e5e7eb; --bg: #fafafa; --card: #fff; --muted: #71717a; }}
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ font-family: 'Inter', system-ui, sans-serif; background: var(--bg); color: #18181b; line-height: 1.5; min-height: 100vh; }}
.container {{ max-width: 900px; margin: 0 auto; padding: 2rem; }}
header {{ margin-bottom: 2rem; }}
h1 {{ font-size: 1.5rem; font-weight: 600; }}
header p {{ color: var(--muted); font-size: 0.875rem; margin-top: 0.25rem; }}
.card {{ background: var(--card); border: 1px solid var(--border); border-radius: 0.5rem; padding: 1.25rem; margin-bottom: 1rem; box-shadow: 0 1px 2px rgba(0,0,0,.04); }}
.card h2 {{ font-size: 0.875rem; font-weight: 500; margin-bottom: 0.75rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }}
.map-wrap {{ position: relative; border-radius: 0.5rem; overflow: hidden; height: 220px; background: #f4f4f5; }}
.map-wrap iframe {{ width: 100%; height: 100%; border: 0; }}
.temp-badge {{ display: inline-flex; align-items: center; gap: 0.5rem; padding: 0.5rem 0.75rem; background: #f4f4f5; border-radius: 0.375rem; font-size: 0.875rem; margin-top: 0.5rem; }}
.palette {{ display: flex; flex-wrap: wrap; gap: 0.5rem; }}
.swatch {{ width: 48px; height: 48px; border-radius: 0.375rem; border: 1px solid rgba(0,0,0,.06); cursor: pointer; transition: transform .15s; }}
.swatch:hover {{ transform: scale(1.05); }}
.code-block {{ position: relative; background: #18181b; color: #e4e4e7; border-radius: 0.375rem; padding: 1rem; font-family: ui-monospace, monospace; font-size: 0.75rem; overflow-x: auto; }}
.code-block pre {{ margin: 0; white-space: pre-wrap; word-break: break-all; }}
.copy-btn {{ position: absolute; top: 0.5rem; right: 0.5rem; padding: 0.25rem 0.5rem; font-size: 0.6875rem; background: #27272a; color: #a1a1aa; border: 0; border-radius: 0.25rem; cursor: pointer; }}
.copy-btn:hover {{ background: #3f3f46; color: #fff; }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <h1>Paleta {ciudad}</h1>
      <p>{datos.get("descripcion", "Sistema de colores inspirado en la ciudad")}</p>
    </header>

    <section class="card">
      <h2>Mapa · {ciudad}</h2>
      <div class="map-wrap">
        <iframe src="{map_url}" title="Mapa de {ciudad}"></iframe>
      </div>
      {f'<div class="temp-badge">🌡️ {temp}°C</div>' if temp is not None else ''}
    </section>

    <section class="card">
      <h2>Paleta</h2>
      <div class="palette" id="palette"></div>
    </section>

    <section class="card">
      <h2>CSS</h2>
      <div class="code-block">
        <button class="copy-btn" onclick="copy(this, 'css')">Copiar</button>
        <pre id="css"><code>{_escape_html(css_content)}</code></pre>
      </div>
    </section>

    <section class="card">
      <h2>JSON</h2>
      <div class="code-block">
        <button class="copy-btn" onclick="copy(this, 'json')">Copiar</button>
        <pre id="json"><code>{_escape_html(json_content)}</code></pre>
      </div>
    </section>
  </div>
  <script>
const colores = {json.dumps(datos.get("colores") or {})};
const palette = document.getElementById("palette");
for (const [nombre, escala] of Object.entries(colores)) {{
  const hex = typeof escala === "object" ? (escala["500"] || Object.values(escala)[0]) : escala;
  const div = document.createElement("div");
  div.className = "swatch";
  div.style.background = hex;
  div.title = nombre + ": " + hex;
  div.onclick = () => navigator.clipboard?.writeText(hex).then(() => div.style.transform = "scale(1.1)");
  palette.appendChild(div);
}}
function copy(btn, id) {{
  const text = document.getElementById(id).innerText;
  navigator.clipboard?.writeText(text).then(() => {{ btn.textContent = "✓"; setTimeout(() => btn.textContent = "Copiar", 1500); }});
}}
  </script>
</body>
</html>"""
    Path(carpeta).mkdir(parents=True, exist_ok=True)
    (Path(carpeta) / "preview.html").write_text(html, encoding="utf-8")
    return str(Path(carpeta) / "preview.html")


def _escape_html(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def main():
    brief = " ".join(sys.argv[1:]).strip() if len(sys.argv) > 1 else BRIEF_DEFAULT
    print("🎨 Design System Agent")
    print("📝", brief[:60] + "..." if len(brief) > 60 else brief)
    datos = generar(brief)
    carpeta = _carpeta_destino(brief, datos)
    guardar(datos, str(carpeta))
    html_path = generar_html(datos, str(carpeta), brief)
    print("✅", carpeta)
    print("🌐", html_path)


if __name__ == "__main__":
    main()
