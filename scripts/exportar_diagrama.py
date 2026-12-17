from pathlib import Path
import sys

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from src.config import cargar_settings
from src.grafo.agente import ServicioAgenteFogata


def main() -> None:
    settings = cargar_settings()
    servicio = ServicioAgenteFogata(settings)
    try:
        mermaid = servicio.obtener_diagrama_mermaid()
        print(mermaid)
        salida = settings.datos_dir / "diagrama_grafo.mmd"
        salida.write_text(mermaid, encoding="utf-8")
    finally:
        servicio.cerrar()


if __name__ == "__main__":
    main()
