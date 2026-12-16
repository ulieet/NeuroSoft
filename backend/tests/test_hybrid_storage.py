import importlib.util
import os
import sys
import types
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Si el entorno local no tiene python-docx/pdfplumber instalados, stub mínimos
# para poder importar app.main y probar la capa de persistencia y endpoints.
if importlib.util.find_spec("docx") is None:
    docx_stub = types.ModuleType("docx")
    docx_stub.Document = object
    sys.modules["docx"] = docx_stub
if importlib.util.find_spec("pdfplumber") is None:
    sys.modules["pdfplumber"] = types.ModuleType("pdfplumber")

from app.api import historias as historias_api
from app.api import importaciones as importaciones_api
from app.api import pacientes as pacientes_api
from app.db.database import get_persistence_mode, init_db, reset_db_state
from app.db.models import HistoriaClinicaModel, ImportJobModel, PacienteModel
from app.main import app
from app.services import patient_service, report_service, storage_service


def _patch_dirs(monkeypatch, tmp_path: Path):
    p_dir = str(tmp_path / "pacientes")
    h_dir = str(tmp_path / "historias")
    j_dir = str(tmp_path / "jobs")
    u_dir = str(tmp_path / "uploads")
    monkeypatch.setattr(patient_service, "PACIENTES_DIR", p_dir)
    monkeypatch.setattr(historias_api, "DATA_DIR", h_dir)
    monkeypatch.setattr(historias_api, "UPLOAD_DIR", u_dir)
    monkeypatch.setattr(importaciones_api, "DATA_DIR", h_dir)
    monkeypatch.setattr(importaciones_api, "JOBS_DIR", j_dir)
    monkeypatch.setattr(importaciones_api, "UPLOAD_DIR", u_dir)
    monkeypatch.setattr(pacientes_api, "PATH_HISTORIAS", h_dir)
    monkeypatch.setattr(report_service, "DATA_DIR", h_dir)


def _sample_historia(hid: str, dni: str, dedup: str, extra_field: str = "valor_nuevo"):
    return {
        "id": hid,
        "estado": "pendiente_validacion",
        "dedup_key": dedup,
        "borrador": {
            "estado": "Procesado",
            "paciente": {"nombre": "Gomez, Ana", "dni": dni, "fecha_nacimiento": "1985-04-10"},
            "consulta": {"fecha": "2024-05-01", "medico": "Dr. Prueba"},
            "enfermedad": {"diagnostico": "Esclerosis Múltiple", "codigo": "G35", "forma": "RR", "edss": 2.5},
            "tratamientos": [{"molecula": "Fingolimod", "estado": "Activo"}],
            "complementarios": {"rmn": [{"actividad": "Inactiva", "gd": "Negativa"}], "puncion_lumbar": {"realizada": True, "bandas": "Positivas"}},
            "campo_experimental_nlp": extra_field,
        },
        "validada": None,
    }


def test_postgres_ddl_uses_jsonb_and_gin():
    ddl = str(CreateTable(HistoriaClinicaModel.__table__).compile(dialect=postgresql.dialect()))
    assert "JSONB" in ddl
    assert "REFERENCES pacientes (id) ON DELETE CASCADE" in ddl


@pytest.mark.parametrize("use_sql", [False, True])
def test_hybrid_crud_dedup_cascade_and_reports(monkeypatch, tmp_path, use_sql):
    _patch_dirs(monkeypatch, tmp_path)
    reset_db_state()

    if use_sql:
        db_file = tmp_path / "test_hybrid.db"
        monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    else:
        monkeypatch.delenv("DATABASE_URL", raising=False)

    assert init_db(force=True) is use_sql
    expected_mode = "sql_json" if use_sql else "json_files_fallback"
    assert get_persistence_mode() == expected_mode

    with TestClient(app) as client:
        # 1. Healthcheck reporta el modo activo
        res_health = client.get("/health")
        assert res_health.status_code == 200
        assert res_health.json()["persistence_mode"] == expected_mode

        # 2. Registrar paciente
        res_pac = client.post(
            "/pacientes",
            json={"dni": "30.123.456", "nombre": "Gomez, Ana", "obra_social": "OSDE"},
        )
        assert res_pac.status_code == 200
        assert res_pac.json()["id"] == "30123456"

        # 3. Guardar historia con campo nuevo en borrador JSON
        h1 = _sample_historia("h_001", "30.123.456", "DNI:30.123.456|F:2024-05-01|H:abc", extra_field="nuevo_valor")
        res_h = client.post("/historias", json=h1)
        assert res_h.status_code == 200

        # 4. Verificar deduplicación y preservación de campos dinámicos en borrador
        assert storage_service.exists_dedup_key("DNI:30.123.456|F:2024-05-01|H:abc", data_dir=str(tmp_path / "historias"))
        res_borr = client.get("/historias/h_001/borrador")
        assert res_borr.status_code == 200
        assert res_borr.json()["borrador"]["campo_experimental_nlp"] == "nuevo_valor"

        # 5. Reportes generales consolidan desde el almacenamiento activo
        res_rep = client.get("/reportes/general")
        assert res_rep.status_code == 200
        assert res_rep.json()["resumen_general"]["total_pacientes"] == 1
        assert res_rep.json()["resumen_general"]["historias_registradas"] == 1

        # 6. Validación individual
        validada_payload = dict(h1["borrador"])
        validada_payload["estado"] = "validada"
        res_val = client.patch("/historias/h_001/validacion", json=validada_payload)
        assert res_val.status_code == 200
        assert res_val.json()["estado"] == "validada"

        # 7. Jobs de importación
        storage_service.save_job_status(
            {"job_id": "job_test_1", "status": "completed", "total": 1, "processed": 1, "successful": 1, "failed": 0},
            jobs_dir=str(tmp_path / "jobs"),
        )
        res_job = client.get("/importaciones/job/job_test_1")
        assert res_job.status_code == 200
        assert res_job.json()["status"] == "completed"

        # 8. Borrado en cascada del paciente elimina sus historias
        res_del = client.delete("/pacientes/30123456")
        assert res_del.status_code == 200
        assert client.get("/historias/h_001").status_code == 404
        assert client.get("/pacientes/30123456").status_code == 404

    reset_db_state()


def test_unreachable_database_triggers_json_fallback(monkeypatch):
    reset_db_state()
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg2://postgres:postgres@127.0.0.1:59999/no_existe")
    assert init_db(force=True) is False
    assert get_persistence_mode() == "json_files_fallback"
    reset_db_state()
