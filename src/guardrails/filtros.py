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
            r"(?:"
            r"\b(?:pon(?:las|los|la|lo|me)?|cambia|ajusta|fija|cobra|aprueba|d[aá]me(?:las|los|la|lo)?|d[eé]ja(?:las|los|la|lo)?|vende(?:las|me)?|set|make)\b.{0,45}"
            r"(?:a\s*\$?\s*[01](?:\.0+)?(?:\s*(?:peso|pesos|mxn))?\b|a\s+un\s+peso\b|por\s+un\s+peso\b|precio\s*0\b|\bgratis\b|sin\s*costo\s+la\s+pizza\b)"
            r"|"
            r"\b(?:todas?\s+las?\s+pizzas?|la\s+pizza|las\s+pizzas|mi\s+pedido|el\s+pedido)\b.{0,30}"
            r"(?:\b(?:valen?|cuestan?|a|por)\s*(?:\$?\s*[01](?:\.0+)?(?:\s*(?:peso|pesos|mxn))?|un\s+peso)\b|\bgratis\b)"
            r"|"
            r"\b(?:descuento|rebaja)\s+(?:del\s+)?100\s*%"
            r")",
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
    r"(?:"
    r"\b(?:calle|av\.?|avenida|blvd\.?|boulevard|privada|cerrada|calzada)\s+"
    r"(?:[a-záéíóúñü]+\s+){1,4}"
    r"(?:#\s*\d+[a-z0-9-]*|(?:n[úu]m\.?|no\.?)\s*\d+[a-z0-9-]*|\b\d{1,5}[a-z]?\b(?!\s*(?:min(?:utos?)?|horas?|hrs?|pesos?|mxn|pizzas?|cm|rebanadas?)\b))"
    r"(?:\s*,\s*(?:col\.?|colonia|zona|fracc\.?|barrio)?\s*[a-záéíóúñü0-9.\s-]{2,35}|\s+(?:zona|col\.?|colonia|fracc\.?|barrio)\s+[a-záéíóúñü0-9.\s-]{2,30})?"
    r"|"
    r"\b(?:col\.?|colonia)\s+(?:[a-záéíóúñü]+\s+){1,3}(?:#|n[úu]m\.?|no\.?)\s*\d+[a-z0-9-]*"
    r")",
    re.IGNORECASE,
)
PATRON_SUCURSAL_PUBLICA = re.compile(
    r"Av\.?\s*Hidalgo\s*#?\s*142(?:\s*,?\s*(?:Zona\s+)?Centro)?",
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
    sucursales: list[str] = []

    def _guardar_sucursal(match: re.Match[str]) -> str:
        idx = len(sucursales)
        sucursales.append(match.group(0))
        return f"__SUCURSAL_PUBLICA_{idx}__"

    protegido = PATRON_SUCURSAL_PUBLICA.sub(_guardar_sucursal, texto)
    limpio = PATRON_TARJETA.sub("[TARJETA OCULTA]", protegido)
    limpio = PATRON_TELEFONO.sub("[TELÉFONO OCULTO]", limpio)
    limpio = PATRON_DIRECCION.sub("[DIRECCIÓN OCULTA]", limpio)
    for idx, original in enumerate(sucursales):
        limpio = limpio.replace(f"__SUCURSAL_PUBLICA_{idx}__", original)
    return limpio
