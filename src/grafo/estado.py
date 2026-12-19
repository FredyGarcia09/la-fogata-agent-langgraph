from operator import add
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class EstadoAgente(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    thread_id: str
    cliente_id: str
    pasos: int
    max_pasos: int
    preferencias_cliente: list[str]
    pedido_pendiente_id: int | None
    estado_aprobacion: str
    requiere_aprobacion: bool
    herramientas_usadas: Annotated[list[str], add]
    detenido_por_limite: bool
    bloqueado_por_guardrail: bool
