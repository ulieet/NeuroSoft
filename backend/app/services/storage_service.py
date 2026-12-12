import json
import os
import shutil
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import or_

from app.db.database import get_session, is_db_available
from app.db.models import HistoriaClinicaModel, ImportJobModel, PacienteModel

PACIENTE_CORE_KEYS = {
    "id",
    "dni",
    "nombre",
    "fecha_nacimiento",
    "obra_social",
    "nro_afiliado",
    "observaciones",
    "ultima_actualizacion",
}

HISTORIA_CORE_KEYS = {
    "id",
    "estado",
    "nivel_criticidad",
    "dedup_key",
    "borrador",
    "validada",
}


def clean_dni(dni: Any) -> str:
    if dni is None:
        return ""
    return "".join(filter(str.isdigit, str(dni)))


def _paciente_row_to_dict(row: PacienteModel) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    if isinstance(row.datos_extra, dict):
        result.update(row.datos_extra)
    result.update(
        {
            "id": row.id,
            "dni": row.dni,
            "nombre": row.nombre,
            "fecha_nacimiento": row.fecha_nacimiento,
            "obra_social": row.obra_social,
            "nro_afiliado": row.nro_afiliado,
            "ultima_actualizacion": row.ultima_actualizacion,
            "observaciones": row.observaciones or "",
        }
    )
    return result


def _historia_row_to_dict(row: HistoriaClinicaModel) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    if isinstance(row.extra_payload, dict):
        result.update(row.extra_payload)
    result["id"] = row.id
    result["estado"] = row.estado
    if row.dedup_key is not None:
        result["dedup_key"] = row.dedup_key
    if "borrador" in result or row.borrador is not None:
        result["borrador"] = row.borrador
    if "validada" in result or row.validada is not None:
        result["validada"] = row.validada
    if row.nivel_criticidad and ("nivel_criticidad" in result or row.nivel_criticidad != "medio"):
        result["nivel_criticidad"] = row.nivel_criticidad
    return result


def _extract_historia_metadata(historia: Dict[str, Any]) -> Dict[str, Optional[str]]:
    data_source = historia.get("validada") or historia.get("borrador") or {}
    if not isinstance(data_source, dict):
        data_source = {}

    pac = data_source.get("paciente") or historia.get("paciente_snapshot") or {}
    if not isinstance(pac, dict):
        pac = {}
    enf = data_source.get("enfermedad") or {}
    if not isinstance(enf, dict):
        enf = {}
    cons = data_source.get("consulta") or {}
    if not isinstance(cons, dict):
        cons = {}
    borrador = historia.get("borrador") or {}
    if not isinstance(borrador, dict):
        borrador = {}
    fuente = borrador.get("fuente") or {}
    if not isinstance(fuente, dict):
        fuente = {}

    raw_dni = pac.get("dni")
    p_dni = clean_dni(raw_dni) or None

    return {
        "paciente_dni": p_dni,
        "fecha_consulta": cons.get("fecha") or historia.get("fecha"),
        "diagnostico": enf.get("diagnostico") or historia.get("diagnostico"),
        "forma": enf.get("forma") or historia.get("formaEvolutiva"),
        "nombre_archivo": fuente.get("nombre_archivo") or historia.get("nombre_archivo"),
    }


# ---------------------------------------------------------------------------
# Pacientes
# ---------------------------------------------------------------------------

def save_paciente(paciente: Dict[str, Any], pacientes_dir: str = "./data/pacientes") -> Dict[str, Any]:
    cid = clean_dni(paciente.get("id") or paciente.get("dni"))
    if not cid:
        raise ValueError("El paciente debe poseer un DNI numérico válido.")

    paciente_norm = dict(paciente)
    paciente_norm["id"] = cid
    if not paciente_norm.get("ultima_actualizacion"):
        paciente_norm["ultima_actualizacion"] = datetime.now().isoformat()
    if "observaciones" not in paciente_norm or paciente_norm["observaciones"] is None:
        paciente_norm["observaciones"] = ""

    if is_db_available():
        extra = {k: v for k, v in paciente_norm.items() if k not in PACIENTE_CORE_KEYS}
        with get_session() as session:
            row = session.get(PacienteModel, cid)
            if row is None:
                row = PacienteModel(id=cid, dni=str(paciente_norm.get("dni") or cid))
                session.add(row)
            row.dni = str(paciente_norm.get("dni") or row.dni or cid)
            row.nombre = paciente_norm.get("nombre")
            row.fecha_nacimiento = paciente_norm.get("fecha_nacimiento")
            row.obra_social = paciente_norm.get("obra_social")
            row.nro_afiliado = paciente_norm.get("nro_afiliado")
            row.observaciones = paciente_norm.get("observaciones") or ""
            row.ultima_actualizacion = paciente_norm["ultima_actualizacion"]
            row.datos_extra = extra or None

            # Vincular historias previas sin FK si comparten el mismo DNI normalizado
            session.query(HistoriaClinicaModel).filter(
                HistoriaClinicaModel.paciente_dni == cid,
                HistoriaClinicaModel.paciente_id.is_(None),
            ).update({"paciente_id": cid}, synchronize_session=False)

            session.flush()
            return _paciente_row_to_dict(row)

    os.makedirs(pacientes_dir, exist_ok=True)
    path = os.path.join(pacientes_dir, f"{cid}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(paciente_norm, f, ensure_ascii=False, indent=2)
    return paciente_norm


def list_pacientes(pacientes_dir: str = "./data/pacientes") -> List[Dict[str, Any]]:
    if is_db_available():
        with get_session() as session:
            rows = session.query(PacienteModel).all()
            return [_paciente_row_to_dict(r) for r in rows]

    if not os.path.exists(pacientes_dir):
        return []
    lista: List[Dict[str, Any]] = []
    for fname in os.listdir(pacientes_dir):
        if not fname.endswith(".json"):
            continue
        try:
            with open(os.path.join(pacientes_dir, fname), "r", encoding="utf-8") as f:
                data = json.load(f)
                if "id" not in data:
                    data["id"] = clean_dni(data.get("dni", ""))
                lista.append(data)
        except Exception:
            continue
    return lista


def get_paciente(id_paciente: str, pacientes_dir: str = "./data/pacientes") -> Optional[Dict[str, Any]]:
    cid = clean_dni(id_paciente)
    if not cid:
        return None

    if is_db_available():
        with get_session() as session:
            row = session.get(PacienteModel, cid)
            return _paciente_row_to_dict(row) if row else None

    path = os.path.join(pacientes_dir, f"{cid}.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


def delete_paciente(id_paciente: str, pacientes_dir: str = "./data/pacientes") -> bool:
    cid = clean_dni(id_paciente)
    if not cid:
        return False

    if is_db_available():
        with get_session() as session:
            row = session.get(PacienteModel, cid)
            if not row:
                return False
            session.delete(row)
            return True

    path = os.path.join(pacientes_dir, f"{cid}.json")
    if os.path.exists(path):
        os.remove(path)
        return True
    return False


def clear_pacientes(pacientes_dir: str = "./data/pacientes") -> None:
    if is_db_available():
        with get_session() as session:
            session.query(PacienteModel).delete(synchronize_session=False)

    if os.path.exists(pacientes_dir):
        for fname in os.listdir(pacientes_dir):
            fpath = os.path.join(pacientes_dir, fname)
            if os.path.isfile(fpath):
                try:
                    os.remove(fpath)
                except Exception:
                    pass


# ---------------------------------------------------------------------------
# Historias Clínicas
# ---------------------------------------------------------------------------

def save_historia(historia: Dict[str, Any], data_dir: str = "./data/historias") -> Dict[str, Any]:
    hid = str(historia["id"])
    if is_db_available():
        meta = _extract_historia_metadata(historia)
        p_dni = meta["paciente_dni"]
        extra = {k: v for k, v in historia.items() if k not in HISTORIA_CORE_KEYS}

        with get_session() as session:
            paciente_id = None
            if p_dni and session.get(PacienteModel, p_dni) is not None:
                paciente_id = p_dni

            row = session.get(HistoriaClinicaModel, hid)
            if row is None:
                row = HistoriaClinicaModel(id=hid)
                session.add(row)

            row.paciente_id = paciente_id
            row.paciente_dni = p_dni
            row.dedup_key = historia.get("dedup_key")
            row.estado = historia.get("estado", "pendiente_validacion")
            row.nivel_criticidad = historia.get("nivel_criticidad", "medio")
            row.fecha_consulta = meta["fecha_consulta"]
            row.diagnostico = meta["diagnostico"]
            row.forma = meta["forma"]
            row.nombre_archivo = meta["nombre_archivo"]
            row.borrador = historia.get("borrador")
            row.validada = historia.get("validada")
            row.extra_payload = extra or None
            session.flush()
            return _historia_row_to_dict(row)

    os.makedirs(data_dir, exist_ok=True)
    path = os.path.join(data_dir, f"{hid}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(historia, f, ensure_ascii=False, indent=2)
    return historia


def get_historia(id_historia: str, data_dir: str = "./data/historias") -> Optional[Dict[str, Any]]:
    if is_db_available():
        with get_session() as session:
            row = session.get(HistoriaClinicaModel, str(id_historia))
            return _historia_row_to_dict(row) if row else None

    path = os.path.join(data_dir, f"{id_historia}.json")
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def list_all_historias(data_dir: str = "./data/historias") -> List[Dict[str, Any]]:
    if is_db_available():
        with get_session() as session:
            rows = session.query(HistoriaClinicaModel).all()
            return [_historia_row_to_dict(r) for r in rows]

    if not os.path.exists(data_dir):
        return []
    items: List[Dict[str, Any]] = []
    for fname in os.listdir(data_dir):
        if not fname.endswith(".json"):
            continue
        try:
            with open(os.path.join(data_dir, fname), "r", encoding="utf-8") as f:
                items.append(json.load(f))
        except Exception:
            continue
    return items


def exists_dedup_key(dedup_key: str, data_dir: str = "./data/historias") -> bool:
    if not dedup_key:
        return False

    if is_db_available():
        with get_session() as session:
            found = (
                session.query(HistoriaClinicaModel.id)
                .filter(HistoriaClinicaModel.dedup_key == dedup_key)
                .first()
            )
            return found is not None

    if not os.path.exists(data_dir):
        return False
    for fname in os.listdir(data_dir):
        if not fname.endswith(".json"):
            continue
        try:
            with open(os.path.join(data_dir, fname), "r", encoding="utf-8") as f:
                h_existente = json.load(f)
                if h_existente.get("dedup_key") == dedup_key:
                    return True
        except Exception:
            continue
    return False


def delete_historia(id_historia: str, data_dir: str = "./data/historias") -> Optional[Dict[str, Any]]:
    if is_db_available():
        with get_session() as session:
            row = session.get(HistoriaClinicaModel, str(id_historia))
            if not row:
                return None
            snapshot = _historia_row_to_dict(row)
            session.delete(row)
            return snapshot

    json_path = os.path.join(data_dir, f"{id_historia}.json")
    if not os.path.exists(json_path):
        return None
    with open(json_path, "r", encoding="utf-8") as f:
        snapshot = json.load(f)
    os.remove(json_path)
    return snapshot


def delete_historias_by_dni(dni_objetivo: str, data_dir: str = "./data/historias") -> int:
    cid = clean_dni(dni_objetivo)
    if not cid and not dni_objetivo:
        return 0

    if is_db_available():
        with get_session() as session:
            deleted = (
                session.query(HistoriaClinicaModel)
                .filter(
                    or_(
                        HistoriaClinicaModel.paciente_id == cid,
                        HistoriaClinicaModel.paciente_dni == cid,
                        HistoriaClinicaModel.paciente_dni == str(dni_objetivo),
                    )
                )
                .delete(synchronize_session=False)
            )
            return int(deleted or 0)

    if not os.path.exists(data_dir):
        return 0
    count = 0
    for archivo in os.listdir(data_dir):
        if not archivo.endswith(".json"):
            continue
        ruta_h = os.path.join(data_dir, archivo)
        try:
            with open(ruta_h, "r", encoding="utf-8") as f_h:
                historia_raw = json.load(f_h)
            h_info = historia_raw.get("validada") or historia_raw.get("borrador") or {}
            dni_en_historia = (h_info.get("paciente") or {}).get("dni")
            if dni_en_historia and (
                clean_dni(dni_en_historia) == cid or str(dni_en_historia) == str(dni_objetivo)
            ):
                os.remove(ruta_h)
                count += 1
        except Exception:
            continue
    return count


def clear_historias(data_dir: str = "./data/historias") -> None:
    if is_db_available():
        with get_session() as session:
            session.query(HistoriaClinicaModel).delete(synchronize_session=False)

    if os.path.exists(data_dir):
        for fname in os.listdir(data_dir):
            fpath = os.path.join(data_dir, fname)
            try:
                if os.path.isfile(fpath):
                    os.remove(fpath)
                elif os.path.isdir(fpath):
                    shutil.rmtree(fpath)
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Import Jobs
# ---------------------------------------------------------------------------

def save_job_status(status_dict: Dict[str, Any], jobs_dir: str = "./data/jobs") -> None:
    job_id = str(status_dict["job_id"])
    if is_db_available():
        with get_session() as session:
            row = session.get(ImportJobModel, job_id)
            if row is None:
                row = ImportJobModel(job_id=job_id, status=status_dict.get("status", "received"), payload=status_dict)
                session.add(row)
            else:
                row.status = status_dict.get("status", row.status)
                row.payload = status_dict
            return

    os.makedirs(jobs_dir, exist_ok=True)
    job_status_path = os.path.join(jobs_dir, f"{job_id}.json")
    with open(job_status_path, "w", encoding="utf-8") as f:
        json.dump(status_dict, f, ensure_ascii=False, indent=2)


def get_job_status(job_id: str, jobs_dir: str = "./data/jobs") -> Optional[Dict[str, Any]]:
    if is_db_available():
        with get_session() as session:
            row = session.get(ImportJobModel, str(job_id))
            return dict(row.payload) if row and isinstance(row.payload, dict) else None

    job_status_path = os.path.join(jobs_dir, f"{job_id}.json")
    if not os.path.exists(job_status_path):
        return None
    with open(job_status_path, "r", encoding="utf-8") as f:
        return json.load(f)


def clear_jobs(jobs_dir: str = "./data/jobs") -> None:
    if is_db_available():
        with get_session() as session:
            session.query(ImportJobModel).delete(synchronize_session=False)

    if os.path.exists(jobs_dir):
        for fname in os.listdir(jobs_dir):
            fpath = os.path.join(jobs_dir, fname)
            if os.path.isfile(fpath):
                try:
                    os.remove(fpath)
                except Exception:
                    pass
