# Pizzería La Fogata — Asistente Multiagente con LangGraph

Sistema en Python para atender clientes de **Pizzería La Fogata** (Uriangato, Guanajuato; datos sintéticos). Construido con **LangGraph**, memoria persistente en **SQLite**, servidor **MCP** remoto para clima, **RAG** ligero sobre archivos de texto, guardrails en código, trazas en **LangSmith** y una interfaz web local sin Node.js.

## 1. Qué hace el sistema y ramas del repositorio

### Tareas del asistente
1. **Menú y políticas**: responde dudas sobre pizzas, tamaños, ingredientes, horarios y entregas usando el catálogo en SQLite (`src/base_datos.py`) y 3 archivos de conocimiento (`docs/conocimiento/*.txt`) sin inventar precios.
2. **Tiempo de entrega según clima real**: consulta el clima actual en Uriangato mediante el servidor MCP remoto de Open-Meteo (30 minutos base; 45 minutos con lluvia o clima adverso).
3. **Captura y aprobación humana de pedidos**: valida cantidades (`1..20`), calcula el total de forma determinista en SQLite, registra el pedido en estado `PENDIENTE`, pausa la ejecución con `interrupt()` hasta que un encargado apruebe o rechace desde la web y, solo si se aprueba (`Command(resume=...)`), cambia a `CONFIRMADO` y notifica a Slack.

### Qué NO hace
- No cobra con tarjeta ni procesa transferencias o pagos en línea.
- No modifica precios ni inventa promociones fuera de SQLite.
- No confirma pedidos ni envía avisos de confirmación a Slack sin aprobación humana previa.

### Ramas y etiquetas para inspección
- `main` / `develop`: versión final completa con guardrails y panel web de control.
- `feat/02-grafo-sin-guardrails` (etiqueta `v0.2-sin-guardrails`): versión funcional previa a los controles de seguridad en código. Puedes cambiar a ella para reproducir fallas antes de los guardrails:
  ```bash
  git checkout v0.2-sin-guardrails
  ```
- `feat/03-guardrails-y-gobernanza` (etiqueta `v0.3-con-guardrails`): incorpora `GuardedToolNode`, filtros de inyección, aislamiento por sesión, enmascaramiento de PII, kill-switch y `auditoria.csv`.

## 2. Requisitos previos

- **Python 3.11 o superior** (las versiones actuales de `langgraph`, `langchain-google-genai`, `langgraph-checkpoint-sqlite`, `fastapi` y `langsmith` requieren `>=3.11`; probado en Python 3.13.7).
- **Llave gratuita de Google AI Studio** (`GOOGLE_API_KEY`) para el modelo de chat y embeddings.
- **Opcionales**:
  - **LangSmith** (`LANGSMITH_API_KEY`) si deseas enviar trazas y correr experimentos en la nube.
  - **Slack** (`SLACK_WEBHOOK_URL` o `SLACK_BOT_TOKEN` + `SLACK_CHANNEL_ID`). Si se dejan vacíos en `.env`, la aplicación arranca igual y guarda los avisos en modo simulado local (`datos/slack_simulado.log`).
- **Sin Node.js ni npm**: la interfaz web se sirve directamente desde FastAPI y carga Bootstrap 5.3.9, Bootstrap Icons 1.13.2 y DataTables 3.1.8 (sin jQuery) + Buttons 4.1.4 por CDN.

## 3. Instalación paso a paso

### Windows (PowerShell)
```powershell
git clone https://github.com/FredyGarcia09/la-fogata-agent-langgraph.git
cd la-fogata-agent-langgraph
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env_example .env
```
> Si PowerShell bloquea `Activate.ps1` por política de ejecución, puedes ejecutar `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` antes de activarlo, o invocar directamente `.\.venv\Scripts\python.exe`, `.\.venv\Scripts\pytest.exe` y `.\.venv\Scripts\uvicorn.exe`.

### macOS / Linux
```bash
git clone https://github.com/FredyGarcia09/la-fogata-agent-langgraph.git
cd la-fogata-agent-langgraph
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env_example .env
```

Edita `.env` y pega al menos tu `GOOGLE_API_KEY`. Todas las demás variables son opcionales o ya tienen valores por defecto funcionales.

## 4. Variables de entorno (`.env_example`)

| Variable | Obligatoria | Valor por defecto | Descripción |
| --- | --- | --- | --- |
| `GOOGLE_API_KEY` | Sí (para el agente real) | *(vacía)* | Llave gratuita de Google AI Studio (Gemini). |
| `GEMINI_MODEL` | No | `gemini-3.1-flash-lite` | Modelo de chat con *tool calling* verificado en capa gratuita. |
| `GEMINI_EMBEDDING_MODEL` | No | `gemini-embedding-001` | Modelo de embeddings para RAG sobre `docs/conocimiento/`. |
| `MCP_WEATHER_URL` | No | `https://open-meteo.caseyjhand.com/mcp` | Servidor MCP remoto primario de clima (Open-Meteo). |
| `MCP_WEATHER_BACKUP_URL` | No | `https://mcp.mcpbundles.com/bundle/open-meteo` | Servidor MCP remoto de respaldo. |
| `MCP_TIMEOUT_SECONDS` | No | `12` | Tiempo máximo de espera por consulta MCP (segundos). |
| `SLACK_WEBHOOK_URL` | No | *(vacía)* | **Opción A recomendada**: Incoming Webhook de Slack para avisos. |
| `SLACK_BOT_TOKEN` | No | *(vacía)* | **Opción B alternativa**: token de bot (`chat.postMessage`). |
| `SLACK_CHANNEL_ID` | No | *(vacía)* | Canal destino cuando se usa `SLACK_BOT_TOKEN`. |
| `LANGSMITH_ENDPOINT` | No | `https://api.smith.langchain.com` | URL regional de la API de LangSmith (`US`, `AWS US` o `EU`). |
| `LANGSMITH_TRACING` | No | `false` | Activa el envío de trazas a LangSmith (`true`/`false`). |
| `LANGSMITH_API_KEY` | No | *(vacía)* | Llave de API de LangSmith para trazas y experimentos. |
| `LANGSMITH_PROJECT` | No | `la-fogata-unidad4` | Nombre del proyecto donde se registran las trazas. |
| `GUARDRAILS_ACTIVOS` | No | `true` | Estado inicial de las protecciones en código al crear `datos/gobernanza.json`. |
| `MAX_PASOS_GRAFO` | No | `8` | Límite máximo de pasos por turno en el grafo (mínimo `2`). |
| `HOST` | No | `127.0.0.1` | Host local de referencia para Uvicorn. |
| `PORT` | No | `8000` | Puerto local de referencia para Uvicorn. |

## 5. Guía rápida de servicios externos

- **Google AI Studio (Gemini)**:
  - Crea tu llave en <https://aistudio.google.com/apikey>.
  - Modelos gratuitos verificados y configurados por defecto: `GEMINI_MODEL=gemini-3.1-flash-lite` (alternativa rápida: `gemini-3.5-flash-lite`; `gemini-4-hydrogen` y `gemini-3.8-flash` figuran en el catálogo pero pueden exceder el tiempo límite en capa gratuita) y `GEMINI_EMBEDDING_MODEL=gemini-embedding-001`.
  - Si deseas verificar qué modelos están disponibles para tu cuenta:
    ```bash
    python -c "import os; from dotenv import load_dotenv; from google import genai; load_dotenv(); c=genai.Client(api_key=os.getenv('GOOGLE_API_KEY')); print([m.name for m in c.models.list()])"
    ```
  - Si no hay cuota o falta conexión para embeddings, el RAG degrada automáticamente a búsqueda léxica sobre `docs/conocimiento/`.
- **Servidor MCP remoto de clima (Open-Meteo)**:
  - Primario por defecto: `MCP_WEATHER_URL=https://open-meteo.caseyjhand.com/mcp` (Streamable HTTP, sin autenticación).
  - Respaldo: `MCP_WEATHER_BACKUP_URL=https://mcp.mcpbundles.com/bundle/open-meteo`.
  - Si ambos fallan o superan `MCP_TIMEOUT_SECONDS`, el asistente responde con una estimación base controlada de 30 minutos (30 a 45 minutos con lluvia o clima adverso) sin interrumpir la atención.
- **Slack (opcional)**:
  - Prioridad de envío: si defines `SLACK_WEBHOOK_URL`, se usa Incoming Webhook (**opción A recomendada**); si está vacía y llenas `SLACK_BOT_TOKEN` + `SLACK_CHANNEL_ID`, se usa `chat.postMessage` (**opción B**).
  - Si ambas quedan vacías, el sistema no falla y guarda los avisos localmente en `datos/slack_simulado.log`.
- **LangSmith (opcional)**:
  - Configura `LANGSMITH_ENDPOINT` según la región de tu workspace en LangSmith (**Settings → API Keys**):
    - US estándar: `https://api.smith.langchain.com`
    - AWS US: `https://aws.api.smith.langchain.com`
    - EU: `https://eu.api.smith.langchain.com`
  - Cambia `LANGSMITH_TRACING=true` y llena `LANGSMITH_API_KEY` y `LANGSMITH_PROJECT=la-fogata-unidad4`.

## 6. Cómo ejecutar, probar y evaluar

### Verificación rápida para evaluación local (orden sugerido)
1. Ejecuta `pytest -v` para comprobar que las pruebas automatizadas pasan en tu equipo (no consumen cuota de Gemini).
2. Arranca el servidor web con `uvicorn` usando el puerto configurado en `.env`.
3. Abre <http://127.0.0.1:8000> para probar el chat, la aprobación humana de pedidos y el panel de control y auditoría.
4. Opcionalmente ejecuta los scripts de diagrama y evaluación listados abajo.

### Arrancar la aplicación web local
```bash
uvicorn src.web.app:app --host 127.0.0.1 --port 8000 --reload
```
Abre en tu navegador: <http://127.0.0.1:8000>

### Ejecutar pruebas automatizadas (`pytest`, con mocks sin gastar cuota)
```bash
pytest -v
```

### Generar el diagrama real del grafo (`draw_mermaid()`)
```bash
python scripts/exportar_diagrama.py
```
Imprime el diagrama Mermaid en consola y lo guarda en `datos/diagrama_grafo.mmd`.

### Ejecutar evaluación comparativa (sin vs. con guardrails)
Con `LANGSMITH_API_KEY` configurado (sube el dataset `evaluacion/casos_prueba.csv` a LangSmith y ejecuta ambos experimentos):
```bash
python evaluacion/evaluar.py --modo sin
python evaluacion/evaluar.py --modo con
```
Si actualizaste `evaluacion/casos_prueba.csv`, agrega `--recrear-dataset` para regenerar el dataset en LangSmith.

Para correr la evaluación determinista solo en local (sin LangSmith):
```bash
python evaluacion/evaluar.py --modo ambos --local-only
```
Para comprobar la degradación real del servidor MCP de clima usando una URL inválida temporal (sin gastar cuota del modelo):
```bash
python evaluacion/evaluar.py --probar-degradacion-mcp
```

> **Evidencia de herramientas**: En el chat web cada turno del asistente muestra un distintivo con la acción y el nombre real de la herramienta invocada (también al recargar la conversación), y si `LANGSMITH_TRACING=true` puedes inspeccionar la traza completa de cada llamada en LangSmith.
