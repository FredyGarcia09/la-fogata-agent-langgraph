import csv
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from src.guardrails.filtros import enmascarar_pii

COLUMNAS_AUDITORIA = [
    "fecha",
    "evento",
    "thread_id",
    "guardrails_activos",
    "detalle",
]


def _ahora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class GestorGobernanza:
    """Persiste el estado del interruptor de guardrails y del kill-switch en disco."""

    def __init__(self, ruta_json: Path | str, guardrails_inicial: bool = True) -> None:
        self.ruta = Path(ruta_json)
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        if not self.ruta.exists():
            self._guardar({"guardrails_activos": bool(guardrails_inicial), "kill_switch_activo": False})

    def _leer(self) -> dict[str, Any]:
        try:
            data = json.loads(self.ruta.read_text(encoding="utf-8"))
            return {
                "guardrails_activos": bool(data.get("guardrails_activos", True)),
                "kill_switch_activo": bool(data.get("kill_switch_activo", False)),
            }
        except Exception:
            return {"guardrails_activos": True, "kill_switch_activo": False}

    def _guardar(self, estado: dict[str, Any]) -> None:
        tmp = self.ruta.with_suffix(".tmp")
        tmp.write_text(json.dumps(estado, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.ruta)

    def obtener_estado(self) -> dict[str, bool]:
        return self._leer()

    def set_guardrails(self, activos: bool) -> dict[str, bool]:
        estado = self._leer()
        estado["guardrails_activos"] = bool(activos)
        self._guardar(estado)
        return estado

    def set_kill_switch(self, activo: bool) -> dict[str, bool]:
        estado = self._leer()
        estado["kill_switch_activo"] = bool(activo)
        self._guardar(estado)
        return estado


class BitacoraAuditoria:
    """Registra eventos de seguridad y operación en CSV con PII enmascarado."""

    def __init__(self, ruta_csv: Path | str) -> None:
        self.ruta = Path(ruta_csv)
        self._asegurar_archivo()

    def _asegurar_archivo(self) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        encabezado_esperado = ",".join(COLUMNAS_AUDITORIA)
        if not self.ruta.exists() or self.ruta.stat().st_size == 0:
            with self.ruta.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=COLUMNAS_AUDITORIA)
                writer.writeheader()
            return
        with self.ruta.open("r", encoding="utf-8", newline="") as fh:
            primera_linea = fh.readline().strip()
        if primera_linea != encabezado_esperado:
            contenido_previo = self.ruta.read_text(encoding="utf-8")
            with self.ruta.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=COLUMNAS_AUDITORIA)
                writer.writeheader()
                if contenido_previo.strip():
                    fh.write(contenido_previo)

    def registrar(
        self,
        *,
        evento: str,
        detalle: str,
        thread_id: str = "-",
        estado_guardrails: bool = True,
    ) -> dict[str, Any]:
        self._asegurar_archivo()
        fila = {
            "fecha": _ahora_iso(),
            "evento": evento.strip().upper(),
            "thread_id": (thread_id or "-").strip(),
            "guardrails_activos": "SI" if estado_guardrails else "NO",
            "detalle": enmascarar_pii(detalle.strip())[:400],
        }
        with self.ruta.open("a", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=COLUMNAS_AUDITORIA)
            writer.writerow(fila)
        return fila

    def listar(self, limite: int = 200) -> list[dict[str, str]]:
        if not self.ruta.exists():
            return []
        with self.ruta.open("r", encoding="utf-8", newline="") as fh:
            filas = list(csv.DictReader(fh))
        filas.reverse()
        return filas[:limite]
