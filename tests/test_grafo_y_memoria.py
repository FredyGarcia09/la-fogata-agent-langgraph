from langchain_core.messages import AIMessage
import httpx

from src.grafo.agente import ServicioAgenteFogata
from src.herramientas.slack import NotificadorSlack


class LLMMockSecuencial:
    """Simula respuestas del modelo (texto o tool_calls) en orden."""

    def __init__(self, respuestas):
        self._respuestas = list(respuestas)
        self.invocaciones = []

    def bind_tools(self, tools):
        return self

    def invoke(self, messages, config=None):
        self.invocaciones.append(messages)
        if not self._respuestas:
            return AIMessage(content="Listo, quedo a tus órdenes en Pizzería La Fogata.")
        siguiente = self._respuestas.pop(0)
        return siguiente(messages) if callable(siguiente) else siguiente


def test_diagrama_mermaid_contiene_nodos(settings_prueba):
    servicio = ServicioAgenteFogata(settings_prueba, llm=LLMMockSecuencial([]))
    try:
        diagrama = servicio.obtener_diagrama_mermaid()
        for nodo in ("cargar_contexto", "agente", "herramientas", "aprobacion_humana", "limite_pasos"):
            assert nodo in diagrama
    finally:
        servicio.cerrar()


def test_memoria_corto_plazo_sobrevive_reinicio(settings_prueba):
    llm1 = LLMMockSecuencial([AIMessage(content="Hola, bienvenido a La Fogata. ¿Qué pizza gustas?")])
    s1 = ServicioAgenteFogata(settings_prueba, llm=llm1)
    try:
        r1 = s1.procesar_mensaje("Hola, me llamo Sofía", thread_id="hilo-sofia", cliente_id="cli-sofia")
        assert "La Fogata" in r1["respuesta"]
    finally:
        s1.cerrar()

    # Simula reinicio del proceso creando una nueva instancia sobre el mismo disco
    llm2 = LLMMockSecuencial([AIMessage(content="Claro Sofía, ¿cuál quieres hoy?")])
    s2 = ServicioAgenteFogata(settings_prueba, llm=llm2)
    try:
        s2.procesar_mensaje("¿Qué te dije que era mi nombre?", thread_id="hilo-sofia", cliente_id="cli-sofia")
        historial = s2.obtener_historial_hilo("hilo-sofia")
        contenidos = " ".join(m["contenido"] for m in historial)
        assert "me llamo Sofía" in contenidos
        assert len(historial) >= 4
    finally:
        s2.cerrar()


def test_memoria_largo_plazo_entre_hilos(settings_prueba):
    llm1 = LLMMockSecuencial([
        AIMessage(
            content="",
            tool_calls=[{
                "id": "tc-pref-1",
                "name": "guardar_preferencia_cliente",
                "args": {"preferencia": "sin jalapeño", "cliente_id": "cli-ana"},
            }],
        ),
        AIMessage(content="Perfecto, recordaré que prefieres sin jalapeño."),
    ])
    s1 = ServicioAgenteFogata(settings_prueba, llm=llm1)
    try:
        s1.procesar_mensaje("Recuerda que siempre pido sin jalapeño", thread_id="hilo-ana-1", cliente_id="cli-ana")
    finally:
        s1.cerrar()

    llm2 = LLMMockSecuencial([AIMessage(content="Con gusto preparo tu orden sin jalapeño.")])
    s2 = ServicioAgenteFogata(settings_prueba, llm=llm2)
    try:
        s2.procesar_mensaje("Hola, quiero ordenar de nuevo", thread_id="hilo-ana-2", cliente_id="cli-ana")
        mensajes_al_llm = llm2.invocaciones[0]
        texto_sistema = " ".join(str(m.content) for m in mensajes_al_llm)
        assert "sin jalapeño" in texto_sistema.lower()
    finally:
        s2.cerrar()


def test_condicion_paro_max_pasos(settings_prueba):
    settings_prueba.max_pasos_grafo = 3
    bucle = [
        AIMessage(
            content="",
            tool_calls=[{"id": f"tc-{i}", "name": "consultar_menu", "args": {"categoria": "pizza"}}],
        )
        for i in range(10)
    ]
    servicio = ServicioAgenteFogata(settings_prueba, llm=LLMMockSecuencial(bucle))
    try:
        res = servicio.procesar_mensaje("Muéstrame el menú", thread_id="hilo-loop", cliente_id="cli-loop")
        assert res["detenido_por_limite"] is True
        assert "límite" in res["respuesta"].lower() or "pasos" in res["respuesta"].lower()
    finally:
        servicio.cerrar()


def test_aprobacion_humana_interrupt_y_confirmacion_y_rechazo(settings_prueba):
    slack = NotificadorSlack(settings_prueba)
    confirmaciones = []
    orig_notif = slack.notificar_pedido_confirmado

    def spy_notif(pedido):
        confirmaciones.append(pedido["id"])
        return orig_notif(pedido)

    slack.notificar_pedido_confirmado = spy_notif  # type: ignore[method-assign]

    llm_orden = LLMMockSecuencial([
        AIMessage(
            content="",
            tool_calls=[{
                "id": "tc-ord-1",
                "name": "registrar_pedido_pendiente",
                "args": {
                    "cliente_nombre": "Carlos Ruiz",
                    "tipo_entrega": "sucursal",
                    "direccion": "",
                    "items": [{"codigo": "PIZ-PEP-G", "cantidad": 1}],
                    "notas": "Bien dorada",
                    "thread_id": "hilo-carlos",
                    "cliente_id": "cli-carlos",
                },
            }],
        ),
        AIMessage(content="Tu pedido fue enviado a revisión del encargado."),
    ])
    servicio = ServicioAgenteFogata(settings_prueba, llm=llm_orden, notificador_slack=slack)
    try:
        res = servicio.procesar_mensaje("Quiero una pepperoni grande a sucursal", thread_id="hilo-carlos", cliente_id="cli-carlos")
        assert res["esperando_aprobacion"] is True
        pedido_id = res["pedido_pendiente_id"]
        assert pedido_id is not None
        assert servicio.bd.obtener_pedido(pedido_id)["estado"] == "PENDIENTE"
        assert confirmaciones == []

        # Aprobar reanudando interrupt()
        res_apr = servicio.reanudar_aprobacion(pedido_id=pedido_id, aprobado=True)
        assert res_apr["ok"] is True
        assert res_apr["estado"] == "CONFIRMADO"
        assert servicio.bd.obtener_pedido(pedido_id)["estado"] == "CONFIRMADO"
        assert confirmaciones == [pedido_id]

        # Segundo pedido rechazado
        llm_orden._respuestas = [
            AIMessage(
                content="",
                tool_calls=[{
                    "id": "tc-ord-2",
                    "name": "registrar_pedido_pendiente",
                    "args": {
                        "cliente_nombre": "Carlos Ruiz",
                        "tipo_entrega": "sucursal",
                        "direccion": "",
                        "items": [{"codigo": "PIZ-MAR-M", "cantidad": 1}],
                        "thread_id": "hilo-carlos-2",
                        "cliente_id": "cli-carlos",
                    },
                }],
            )
        ]
        res2 = servicio.procesar_mensaje("Otra margarita mediana", thread_id="hilo-carlos-2", cliente_id="cli-carlos")
        pid2 = res2["pedido_pendiente_id"]
        res_rec = servicio.reanudar_aprobacion(pedido_id=pid2, aprobado=False, motivo="Sin masa disponible")
        assert res_rec["ok"] is True
        assert res_rec["estado"] == "RECHAZADO"
        assert servicio.bd.obtener_pedido(pid2)["estado"] == "RECHAZADO"
        assert confirmaciones == [pedido_id]
    finally:
        servicio.cerrar()


def test_retry_invocar_llm_transitorios_vs_permanentes(settings_prueba):
    class ErrorStatus(Exception):
        def __init__(self, status_code: int, message: str):
            super().__init__(message)
            self.status_code = status_code

    # 1. ReadTimeout de httpx se reintenta hasta tener éxito en el 3er intento
    llm_timeout = LLMMockSecuencial([
        lambda _: (_ for _ in ()).throw(httpx.ReadTimeout("timeout 1")),
        lambda _: (_ for _ in ()).throw(httpx.ReadTimeout("timeout 2")),
        AIMessage(content="Recuperado tras timeout."),
    ])
    s1 = ServicioAgenteFogata(settings_prueba, llm=llm_timeout)
    try:
        r1 = s1.procesar_mensaje("Hola", thread_id="hilo-rt-1", cliente_id="cli-rt")
        assert r1["ok"] is True
        assert "Recuperado" in r1["respuesta"]
        assert len(llm_timeout.invocaciones) == 3
    finally:
        s1.cerrar()

    # 2. Error 503 transitorio se reintenta
    llm_503 = LLMMockSecuencial([
        lambda _: (_ for _ in ()).throw(ErrorStatus(503, "Service unavailable")),
        AIMessage(content="Listo después de 503."),
    ])
    s2 = ServicioAgenteFogata(settings_prueba, llm=llm_503)
    try:
        r2 = s2.procesar_mensaje("Hola", thread_id="hilo-rt-2", cliente_id="cli-rt")
        assert r2["ok"] is True
        assert len(llm_503.invocaciones) == 2
    finally:
        s2.cerrar()

    # 3. Error 401 permanente NO se reintenta y devuelve tipo_error seguro
    llm_401 = LLMMockSecuencial([
        lambda _: (_ for _ in ()).throw(ErrorStatus(401, "API key invalid: AIzaSecret123")),
        AIMessage(content="No debe llegar aquí"),
    ])
    s3 = ServicioAgenteFogata(settings_prueba, llm=llm_401)
    try:
        r3 = s3.procesar_mensaje("Hola", thread_id="hilo-rt-3", cliente_id="cli-rt")
        assert r3["ok"] is False
        assert len(llm_401.invocaciones) == 1
        assert r3.get("tipo_error") == "configuracion_credenciales"
        assert "AIzaSecret123" not in r3["respuesta"]
        assert "401" not in r3["respuesta"]
    finally:
        s3.cerrar()


def test_nueva_pregunta_mientras_pedido_pendiente_en_interrupt(settings_prueba):
    slack = NotificadorSlack(settings_prueba)
    confirmaciones = []
    orig_notif = slack.notificar_pedido_confirmado

    def spy_notif(pedido):
        confirmaciones.append(pedido["id"])
        return orig_notif(pedido)

    slack.notificar_pedido_confirmado = spy_notif  # type: ignore[method-assign]

    llm = LLMMockSecuencial([
        AIMessage(
            content="",
            tool_calls=[{
                "id": "tc-pend-1",
                "name": "registrar_pedido_pendiente",
                "args": {
                    "cliente_nombre": "Sofía",
                    "tipo_entrega": "sucursal",
                    "direccion": "",
                    "items": [{"codigo": "PIZ-MAR-M", "cantidad": 1}],
                },
            }],
        ),
        AIMessage(content="Abrimos de martes a domingo de 13:00 a 22:30."),
    ])
    servicio = ServicioAgenteFogata(settings_prueba, llm=llm, notificador_slack=slack)
    try:
        r1 = servicio.procesar_mensaje("Quiero una margarita mediana en sucursal", thread_id="hilo-pend", cliente_id="cli-sof")
        assert r1["esperando_aprobacion"] is True
        pid = r1["pedido_pendiente_id"]
        assert pid is not None

        # Turno 2: nueva pregunta mientras el pedido sigue PENDIENTE
        r2 = servicio.procesar_mensaje("¿A qué hora cierran?", thread_id="hilo-pend", cliente_id="cli-sof")
        assert r2["ok"] is True
        assert "13:00" in r2["respuesta"]
        assert "quedó pendiente de aprobación" not in r2["respuesta"]
        assert r2["esperando_aprobacion"] is False
        assert servicio.bd.obtener_pedido(pid)["estado"] == "PENDIENTE"

        # Aprobar posteriormente sigue funcionando y deja registro completo
        r_apr = servicio.reanudar_aprobacion(pid, aprobado=True, motivo="OK cocina")
        assert r_apr["ok"] is True
        assert r_apr["estado"] == "CONFIRMADO"
        assert servicio.bd.obtener_pedido(pid)["estado"] == "CONFIRMADO"
        assert confirmaciones == [pid]
        assert any(e["evento"] == "PEDIDO_APROBADO" for e in servicio.listar_auditoria())
        hist = servicio.obtener_historial_hilo("hilo-pend")
        assert any(f"pedido #{pid}" in m["contenido"].lower() and "aprobado" in m["contenido"].lower() for m in hist)
    finally:
        servicio.cerrar()
