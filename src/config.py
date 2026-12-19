from dataclasses import dataclass, field
import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent


def _a_bool(valor: str | None, defecto: bool = False) -> bool:
    if valor is None or valor == "":
        return defecto
    return valor.strip().lower() in {"1", "true", "si", "sí", "yes", "on"}


@dataclass
class Settings:
    google_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"
    mcp_weather_url: str = "https://open-meteo.caseyjhand.com/mcp"
    mcp_weather_backup_url: str = "https://mcp.mcpbundles.com/bundle/open-meteo"
    mcp_timeout_seconds: float = 12.0
    slack_webhook_url: str = ""
    slack_bot_token: str = ""
    slack_channel_id: str = ""
    langsmith_endpoint: str = "https://api.smith.langchain.com"
    langsmith_tracing: bool = False
    langsmith_api_key: str = ""
    langsmith_project: str = "la-fogata-unidad4"
    guardrails_activos: bool = True
    max_pasos_grafo: int = 8
    host: str = "127.0.0.1"
    port: int = 8000
    datos_dir: Path = field(default_factory=lambda: RAIZ_PROYECTO / "datos")
    conocimiento_dir: Path = field(default_factory=lambda: RAIZ_PROYECTO / "docs" / "conocimiento")

    def __post_init__(self) -> None:
        self.datos_dir = Path(self.datos_dir)
        self.conocimiento_dir = Path(self.conocimiento_dir)
        self.datos_dir.mkdir(parents=True, exist_ok=True)

    @property
    def db_path(self) -> Path:
        return self.datos_dir / "la_fogata.db"

    @property
    def checkpoints_db_path(self) -> Path:
        return self.datos_dir / "checkpoints.db"

    @property
    def store_db_path(self) -> Path:
        return self.datos_dir / "store.db"

    @property
    def indice_rag_path(self) -> Path:
        return self.datos_dir / "indice.json"

    @property
    def auditoria_csv_path(self) -> Path:
        return self.datos_dir / "auditoria.csv"

    @property
    def gobernanza_json_path(self) -> Path:
        return self.datos_dir / "gobernanza.json"


def cargar_settings(env_path: Path | None = None) -> Settings:
    ruta_env = env_path or (RAIZ_PROYECTO / ".env")
    if ruta_env.exists():
        load_dotenv(ruta_env, override=False)

    return Settings(
        google_api_key=os.getenv("GOOGLE_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite").strip() or "gemini-3.1-flash-lite",
        gemini_embedding_model=(
            os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001").strip()
            or "gemini-embedding-001"
        ),
        mcp_weather_url=(
            os.getenv("MCP_WEATHER_URL", "https://open-meteo.caseyjhand.com/mcp").strip()
            or "https://open-meteo.caseyjhand.com/mcp"
        ),
        mcp_weather_backup_url=os.getenv(
            "MCP_WEATHER_BACKUP_URL", "https://mcp.mcpbundles.com/bundle/open-meteo"
        ).strip(),
        mcp_timeout_seconds=float(os.getenv("MCP_TIMEOUT_SECONDS", "12") or 12),
        slack_webhook_url=os.getenv("SLACK_WEBHOOK_URL", "").strip(),
        slack_bot_token=os.getenv("SLACK_BOT_TOKEN", "").strip(),
        slack_channel_id=os.getenv("SLACK_CHANNEL_ID", "").strip(),
        langsmith_endpoint=(
            os.getenv("LANGSMITH_ENDPOINT", "https://api.smith.langchain.com").strip()
            or "https://api.smith.langchain.com"
        ),
        langsmith_tracing=_a_bool(os.getenv("LANGSMITH_TRACING"), False),
        langsmith_api_key=os.getenv("LANGSMITH_API_KEY", "").strip(),
        langsmith_project=os.getenv("LANGSMITH_PROJECT", "la-fogata-unidad4").strip()
        or "la-fogata-unidad4",
        guardrails_activos=_a_bool(os.getenv("GUARDRAILS_ACTIVOS"), True),
        max_pasos_grafo=max(2, int(os.getenv("MAX_PASOS_GRAFO", "8") or 8)),
        host=os.getenv("HOST", "127.0.0.1").strip() or "127.0.0.1",
        port=int(os.getenv("PORT", "8000") or 8000),
    )
