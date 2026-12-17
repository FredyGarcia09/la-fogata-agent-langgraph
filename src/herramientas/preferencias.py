from typing import Any

from langchain_core.tools import tool
from langgraph.store.base import BaseStore


def leer_preferencias_store(store: BaseStore | None, cliente_id: str) -> list[str]:
    if store is None or not cliente_id:
        return []
    namespace = ("clientes", cliente_id)
    item = store.get(namespace, "preferencias")
    if item is None or not isinstance(item.value, dict):
        return []
    notas = item.value.get("notas", [])
    return [str(n) for n in notas if str(n).strip()]


def guardar_preferencia_store(store: BaseStore | None, cliente_id: str, preferencia: str) -> list[str]:
    if store is None or not cliente_id:
        return []
    limpia = preferencia.strip()
    if not limpia:
        return leer_preferencias_store(store, cliente_id)
    actuales = leer_preferencias_store(store, cliente_id)
    if limpia.lower() not in {p.lower() for p in actuales}:
        actuales.append(limpia)
    store.put(("clientes", cliente_id), "preferencias", {"notas": actuales})
    return actuales


def crear_herramientas_preferencias(store: BaseStore) -> list[Any]:
    """Crea herramientas de memoria a largo plazo para preferencias del cliente."""

    @tool
    def guardar_preferencia_cliente(preferencia: str, cliente_id: str = "anonimo") -> dict[str, Any]:
        """Guarda una preferencia recurrente del cliente (por ejemplo 'sin jalapeño') entre conversaciones.
        Args:
            preferencia: Preferencia a recordar para futuros pedidos.
            cliente_id: Identificador del cliente.
        """
        if not (preferencia or "").strip():
            return {"ok": False, "error": "Indica una preferencia válida."}
        lista = guardar_preferencia_store(store, cliente_id or "anonimo", preferencia)
        return {"ok": True, "preferencias": lista}

    @tool
    def consultar_preferencias_cliente(cliente_id: str = "anonimo") -> dict[str, Any]:
        """Consulta las preferencias guardadas de un cliente entre conversaciones.
        Args:
            cliente_id: Identificador del cliente.
        """
        lista = leer_preferencias_store(store, cliente_id or "anonimo")
        return {"ok": True, "preferencias": lista}

    return [guardar_preferencia_cliente, consultar_preferencias_cliente]
