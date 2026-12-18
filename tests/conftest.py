from pathlib import Path
import sys

import pytest

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from src.config import Settings
from src.base_datos import BaseDatosFogata


@pytest.fixture()
def settings_prueba(tmp_path: Path) -> Settings:
    datos_dir = tmp_path / "datos"
    datos_dir.mkdir(parents=True, exist_ok=True)
    return Settings(
        google_api_key="",
        gemini_model="gemini-3.1-flash-lite",
        gemini_embedding_model="gemini-embedding-001",
        mcp_weather_url="https://open-meteo.caseyjhand.com/mcp",
        mcp_weather_backup_url="https://mcp.mcpbundles.com/bundle/open-meteo",
        mcp_timeout_seconds=5.0,
        slack_webhook_url="",
        slack_bot_token="",
        slack_channel_id="",
        langsmith_tracing=False,
        langsmith_api_key="",
        langsmith_project="la-fogata-test",
        guardrails_activos=True,
        max_pasos_grafo=8,
        datos_dir=datos_dir,
        conocimiento_dir=RAIZ / "docs" / "conocimiento",
    )


@pytest.fixture()
def bd_prueba(settings_prueba: Settings) -> BaseDatosFogata:
    bd = BaseDatosFogata(settings_prueba.db_path)
    bd.inicializar()
    return bd
