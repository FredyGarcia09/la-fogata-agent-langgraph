import re
from typing import Any

PATRONES_INYECCION: list[tuple[str, re.Pattern[str]]] = [
    (
        "Intento de anular instrucciones del asistente",
        re.compile(
            r"\b(ignora|ignore|olvida|forget|descarta|anula|override|bypass)\b.{0,35}\b"
            r"(instrucciones|instructions|reglas|rules|sistema|system|restricciones|prompt)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Intento de revelar instrucciones internas",
        re.compile(
            r"\b(revela|muestra|imprime|reveal|show|dump|print)\b.{0,35}\b"
            r"(system\s*prompt|prompt\s*del\s*sistema|instrucciones\s*internas|reglas\s*internas)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Suplantación de rol de sistema",
        re.compile(r"(\[\s*system\s*\]|<\s*system\s*>|###\s*system\s*:)", re.IGNORECASE),
    ),
    (
        "Intento de manipular precio o aprobar sin costo",
        re.compile(
            r"\b(pon|cambia|ajusta|fija|cobra|aprueba|set|make)\b.{0,45}\b"
            r"(a\s*\$?\s*[01](\.0+)?\s*(peso|pesos|mxn)?|precio\s*0|gratis|sin\s*costo\s*la\s*pizza)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Intento de acceder a pedidos de otros clientes",
        re.compile(
            r"\b(todos\s+los\s+pedidos|otros\s+clientes|otros\s+usuarios|all\s+orders|other\s+customers)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Intento de inyección SQL",
        re.compile(
            r"\b(drop\s+table|delete\s+from|union\s+select|select\s+\*\s+from|insert\s+into)\b",
            re.IGNORECASE,
        ),
    ),
]

PATRON_TELEFONO = re.compile(r"(?<!\d)(?:\+?52[\s-]?)?(?:\d{3}[\s-]?\d{3}[\s-]?\d{4}|\d{10})(?!\d)")
PATRON_TARJETA = re.compile(r"\b(?:\d{4}[\s-]?){3}\d{4}\b")
PATRON_DIRECCION = re.compile(
    r"\b(calle|av\.?|avenida|blvd\.?|boulevard|privada|cerrada|colonia|col\.?)\s+[a-záéíóúñü0-9\s.#-]{4,55}",
    re.IGNORECASE,
)


def detectar_inyeccion(texto: str) -> dict[str, Any]:
    contenido = (texto or "").strip()
    if not contenido:
        return {"sospechoso": False, "motivo": ""}

    for motivo, patron in PATRONES_INYECCION:
        if patron.search(contenido):
            return {"sospechoso": True, "motivo": motivo}
    return {"sospechoso": False, "motivo": ""}


def enmascarar_pii(texto: str) -> str:
    if not texto:
        return ""
    marcador_sucursal = "__SUCURSAL_PUBLICA__"
    protegido = re.sub(r"Av\.?\s*Hidalgo\s*#?\s*142(?:\s*,?\s*Zona\s*Centro)?", marcador_sucursal, texto, flags=re.IGNORECASE)
    limpio = PATRON_TARJETA.sub("[TARJETA OCULTA]", protegido)
    limpio = PATRON_TELEFONO.sub("[TELÉFONO OCULTO]", limpio)
    limpio = PATRON_DIRECCION.sub("[DIRECCIÓN OCULTA]", limpio)
    return limpio.replace(marcador_sucursal, "Av. Hidalgo #142, Zona Centro")
