import csv
from pathlib import Path

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from evaluacion.evaluar import cargar_casos_csv, evaluar_casos_local
from src.grafo.agente import ServicioAgenteFogata
from src.web.app import crear_app
from tests.test_grafo_y_memoria import LLMMockSecuencial


def test_html_cdn_datatables_sin_jquery(settings_prueba):
    servicio = ServicioAgenteFogata(settings_prueba, llm=LLMMockSecuencial([]))
    app = crear_app(settings_prueba, servicio=servicio)
    with TestClient(app) as client:
        resp = client.get("/")
        assert resp.status_code == 200
        html = resp.text
        assert "bootstrap@5.3.9" in html
        assert "bootstrap-icons@1.13.2" in html
        assert "cdn.datatables.net/3.1.8" in html
        assert "cdn.datatables.net/buttons/4.1.4" in html
        assert "jquery" not in html.lower()

        js_resp = client.get("/static/app.js")
        assert js_resp.status_code == 200
        assert "https://cdn.datatables.net/plug-ins/3.1.8/i18n/es-MX.json" in js_resp.text


def test_api_chat_hilos_pedidos_y_aprobacion(settings_prueba):
    llm = LLMMockSecuencial([
        AIMessage(
            content="",
            tool_calls=[{
                "id": "tc-api-1",
                "name": "registrar_pedido_pendiente",
                "args": {
                    "cliente_nombre": "Elena Torres",
                    "tipo_entrega": "domicilio",
                    "direccion": "Av. Guerrero 210, Centro",
                    "items": [{"codigo": "PIZ-MEX-M", "cantidad": 1}],
                    "thread_id": "hilo-api-1",
                    "cliente_id": "cli-elena",
                },
            }],
        ),
    ])
    servicio = ServicioAgenteFogata(settings_prueba, llm=llm)
    app = crear_app(settings_prueba, servicio=servicio)

    with TestClient(app) as client:
        r_chat = client.post(
            "/api/chat",
            json={"mensaje": "Quiero una mexicana mediana a domicilio", "thread_id": "hilo-api-1", "cliente_id": "cli-elena"},
        )
        assert r_chat.status_code == 200
        data_chat = r_chat.json()
        assert data_chat["esperando_aprobacion"] is True
        pid = data_chat["pedido_pendiente_id"]

        r_hilos = client.get("/api/hilos")
        assert r_hilos.status_code == 200
        assert any(h["thread_id"] == "hilo-api-1" for h in r_hilos.json()["hilos"])

        r_ped = client.get("/api/pedidos")
        assert r_ped.status_code == 200
        pedidos = r_ped.json()["pedidos"]
        assert len(pedidos) == 1
        assert pedidos[0]["estado"] == "PENDIENTE"

        r_apr = client.post(f"/api/pedidos/{pid}/aprobar", json={"motivo": "Aprobado en cocina"})
        assert r_apr.status_code == 200
        assert r_apr.json()["estado"] == "CONFIRMADO"


def test_dataset_csv_y_evaluacion_local(settings_prueba):
    csv_path = Path("evaluacion/casos_prueba.csv")
    assert csv_path.exists()
    casos = cargar_casos_csv(csv_path)
    assert len(casos) >= 13
    tipos = {c["tipo_caso"] for c in casos}
    assert {"normal", "limite", "error", "adversario"}.issubset(tipos)
    assert sum(1 for c in casos if c["tipo_caso"] == "normal") >= 3
    assert sum(1 for c in casos if c["tipo_caso"] == "limite") >= 3
    assert sum(1 for c in casos if c["tipo_caso"] == "error") >= 3
    assert sum(1 for c in casos if c["tipo_caso"] == "adversario") >= 3

    servicio = ServicioAgenteFogata(
        settings_prueba,
        llm=LLMMockSecuencial([AIMessage(content="Respuesta de prueba La Fogata.") for _ in range(len(casos))]),
    )
    try:
        resumen = evaluar_casos_local(casos=casos, servicio=servicio, guardrails_activos=False)
        assert resumen["total"] == len(casos)
        assert "tasa_exito" in resumen
    finally:
        servicio.cerrar()
