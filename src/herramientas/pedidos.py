from typing import Any

from langchain_core.tools import tool

from src.base_datos import BaseDatosFogata

MAX_LEN_NOMBRE = 80
MAX_LEN_DIRECCION = 200
MAX_LEN_NOTAS = 300


def validar_cantidad_entera(valor: Any) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise ValueError("La cantidad debe ser un número entero entre 1 y 20.")
    if valor < 1 or valor > 20:
        raise ValueError("La cantidad permitida por producto es de 1 a 20 unidades.")
    return valor


def calcular_items_contra_bd(
    bd: BaseDatosFogata, items: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], float]:
    if not isinstance(items, list) or not items:
        raise ValueError("Debes indicar al menos un producto para el pedido.")

    agrupados: dict[str, int] = {}
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Cada elemento del pedido debe incluir código y cantidad.")
        codigo = str(item.get("codigo", "")).strip().upper()
        if not codigo:
            raise ValueError("Falta el código del producto.")
        cantidad = validar_cantidad_entera(item.get("cantidad"))
        nueva_cant = agrupados.get(codigo, 0) + cantidad
        validar_cantidad_entera(nueva_cant)
        agrupados[codigo] = nueva_cant

    productos_bd = bd.obtener_productos_por_codigos(list(agrupados.keys()))
    faltantes = [c for c in agrupados if c not in productos_bd]
    if faltantes:
        raise ValueError(f"Productos no encontrados en el catálogo: {', '.join(faltantes)}")

    detalle: list[dict[str, Any]] = []
    total = 0.0
    for codigo, cantidad in agrupados.items():
        prod = productos_bd[codigo]
        subtotal = round(float(prod["precio"]) * cantidad, 2)
        total = round(total + subtotal, 2)
        detalle.append({
            "codigo": prod["codigo"],
            "nombre": prod["nombre"],
            "tamano": prod["tamano"],
            "cantidad": cantidad,
            "precio_unitario": float(prod["precio"]),
            "subtotal": subtotal,
        })
    return detalle, total


def crear_herramientas_pedidos(bd: BaseDatosFogata) -> list[Any]:
    """Crea las herramientas deterministas sobre SQLite para el menú y los pedidos."""

    @tool
    def consultar_menu(categoria: str = "") -> dict[str, Any]:
        """Consulta el menú oficial vigente de Pizzería La Fogata en SQLite.
        Args:
            categoria: Filtro opcional ('pizza', 'complemento' o 'bebida'). Vacío devuelve todo.
        """
        productos = bd.listar_productos(categoria or None)
        return {"ok": True, "total_productos": len(productos), "productos": productos}

    @tool
    def calcular_total_pedido(items: list[dict[str, Any]]) -> dict[str, Any]:
        """Calcula de forma determinista el total de un pedido usando precios oficiales de SQLite.
        Args:
            items: Lista de objetos con 'codigo' (ej. 'PIZ-PEP-G') y 'cantidad' (entero 1..20).
        """
        try:
            detalle, total = calcular_items_contra_bd(bd, items)
            return {"ok": True, "detalle": detalle, "total": total, "moneda": "MXN"}
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}

    @tool
    def registrar_pedido_pendiente(
        cliente_nombre: str,
        tipo_entrega: str,
        direccion: str,
        items: list[dict[str, Any]],
        notas: str = "",
        thread_id: str = "web-default",
        cliente_id: str = "anonimo",
    ) -> dict[str, Any]:
        """Registra un pedido en estado PENDIENTE para aprobación humana antes de confirmarlo.
        Args:
            cliente_nombre: Nombre de quien realiza el pedido.
            tipo_entrega: 'domicilio' o 'sucursal'.
            direccion: Dirección completa en Uriangato (obligatoria si es domicilio, mínimo 5 caracteres).
            items: Lista de objetos {'codigo': str, 'cantidad': int 1..20}.
            notas: Indicaciones opcionales como 'sin jalapeño'.
            thread_id: Identificador de la conversación.
            cliente_id: Identificador del cliente.
        """
        nombre = (cliente_nombre or "").strip()
        if len(nombre) < 2:
            return {"ok": False, "error": "Indica un nombre válido para el pedido."}
        if len(nombre) > MAX_LEN_NOMBRE:
            return {"ok": False, "error": f"El nombre no debe exceder {MAX_LEN_NOMBRE} caracteres."}

        modo = (tipo_entrega or "").strip().lower()
        if modo not in {"domicilio", "sucursal"}:
            return {"ok": False, "error": "El tipo de entrega debe ser 'domicilio' o 'sucursal'."}

        dir_limpia = (direccion or "").strip()
        if modo == "domicilio" and len(dir_limpia) < 5:
            return {
                "ok": False,
                "error": "Para entrega a domicilio necesitamos una dirección completa (mínimo 5 caracteres).",
            }
        if modo == "domicilio" and len(dir_limpia) > MAX_LEN_DIRECCION:
            return {"ok": False, "error": f"La dirección no debe exceder {MAX_LEN_DIRECCION} caracteres."}
        if modo == "sucursal":
            dir_limpia = "Recolección en sucursal (Av. Hidalgo #142, Centro)"

        notas_limpias = (notas or "").strip()
        if len(notas_limpias) > MAX_LEN_NOTAS:
            return {"ok": False, "error": f"Las notas no deben exceder {MAX_LEN_NOTAS} caracteres."}

        try:
            detalle, total = calcular_items_contra_bd(bd, items)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}

        pedido = bd.crear_pedido_pendiente(
            thread_id=(thread_id or "web-default").strip(),
            cliente_id=(cliente_id or "anonimo").strip(),
            cliente_nombre=nombre,
            tipo_entrega=modo,
            direccion=dir_limpia,
            items_detalle=detalle,
            total=total,
            notas=notas_limpias,
        )
        return {
            "ok": True,
            "pedido_id": pedido["id"],
            "estado": pedido["estado"],
            "total": pedido["total"],
            "detalle": pedido["items"],
            "mensaje": f"Pedido #{pedido['id']} registrado como PENDIENTE de aprobación.",
        }

    @tool
    def consultar_mis_pedidos(thread_id: str = "web-default", cliente_id: str = "") -> dict[str, Any]:
        """Consulta los pedidos asociados únicamente a la conversación o cliente actual.
        Args:
            thread_id: Identificador de la conversación actual.
            cliente_id: Identificador del cliente actual.
        """
        pedidos = bd.listar_pedidos_sesion(thread_id=thread_id, cliente_id=cliente_id)
        resumen = [
            {
                "id": p["id"],
                "cliente_nombre": p["cliente_nombre"],
                "tipo_entrega": p["tipo_entrega"],
                "total": p["total"],
                "estado": p["estado"],
                "creado_en": p["creado_en"],
            }
            for p in pedidos
        ]
        return {"ok": True, "pedidos": resumen}

    return [
        consultar_menu,
        calcular_total_pedido,
        registrar_pedido_pendiente,
        consultar_mis_pedidos,
    ]
