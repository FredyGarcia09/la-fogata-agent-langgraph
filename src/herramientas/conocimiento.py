from typing import Any

from langchain_core.tools import tool

from src.rag import IndiceConocimiento


def crear_herramienta_conocimiento(indice: IndiceConocimiento) -> Any:
    """Crea la herramienta de búsqueda sobre políticas, horarios y preguntas frecuentes."""

    @tool
    def consultar_politicas_faq(pregunta: str) -> dict[str, Any]:
        """Consulta tamaños de pizza, horarios, políticas de entrega y preguntas frecuentes.
        No usar para precios oficiales (los precios siempre salen de consultar_menu).
        Args:
            pregunta: Duda del cliente sobre políticas, horarios o preparación.
        """
        texto = (pregunta or "").strip()
        if not texto:
            return {"ok": False, "error": "Indica la pregunta a consultar."}

        fragmentos = indice.buscar(texto, top_k=3)
        return {
            "ok": True,
            "resultados": fragmentos,
        }

    return consultar_politicas_faq
