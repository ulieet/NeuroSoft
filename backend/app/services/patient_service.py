from datetime import datetime
from typing import Any, Dict, List, Optional

from app.services import storage_service
from app.utils.normalize import normalize_obra_social

PACIENTES_DIR = "./data/pacientes"


def upsert_paciente_from_nlp(paciente_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Recibe datos del paciente extraídos por NLP y crea/actualiza el registro maestro."""
    dni = paciente_data.get("dni")
    if not dni:
        return None

    clean_dni = storage_service.clean_dni(dni)
    if not clean_dni:
        return None

    paciente_existente = storage_service.get_paciente(clean_dni, pacientes_dir=PACIENTES_DIR) or {}

    nuevo_paciente = {
        "id": clean_dni,
        "dni": dni,
        "nombre": paciente_data.get("nombre") or paciente_existente.get("nombre"),
        "fecha_nacimiento": paciente_data.get("fecha_nacimiento") or paciente_existente.get("fecha_nacimiento"),
        "obra_social": normalize_obra_social(paciente_data.get("obra_social")) or normalize_obra_social(paciente_existente.get("obra_social")),
        "nro_afiliado": paciente_data.get("nro_afiliado") or paciente_existente.get("nro_afiliado"),
        "ultima_actualizacion": datetime.now().isoformat(),
        "observaciones": paciente_existente.get("observaciones", ""),
    }

    try:
        return storage_service.save_paciente(nuevo_paciente, pacientes_dir=PACIENTES_DIR)
    except Exception as e:
        print(f"ERROR guardando paciente: {e}")
        return None


def get_all_pacientes() -> List[Dict[str, Any]]:
    return storage_service.list_pacientes(pacientes_dir=PACIENTES_DIR)


def get_paciente_by_id(id_paciente: str) -> Optional[Dict[str, Any]]:
    return storage_service.get_paciente(id_paciente, pacientes_dir=PACIENTES_DIR)


def delete_paciente_by_id(id_paciente: str) -> bool:
    return storage_service.delete_paciente(id_paciente, pacientes_dir=PACIENTES_DIR)


def crear_nuevo_paciente(data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    dni = str(data.get("dni", ""))
    clean_id = storage_service.clean_dni(dni)
    if not clean_id:
        return None

    nuevo_paciente = {
        "id": clean_id,
        "dni": dni,
        "nombre": data.get("nombre"),
        "fecha_nacimiento": data.get("fecha_nacimiento"),
        "obra_social": normalize_obra_social(data.get("obra_social")),
        "nro_afiliado": data.get("nro_afiliado"),
        "observaciones": data.get("observaciones", ""),
        "ultima_actualizacion": datetime.now().isoformat(),
    }

    try:
        return storage_service.save_paciente(nuevo_paciente, pacientes_dir=PACIENTES_DIR)
    except Exception as e:
        print(f"Error creando paciente: {e}")
        return None


def crear_paciente_manual(data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    dni = str(data.get("dni", "")).strip()
    clean_dni = storage_service.clean_dni(dni)
    if not clean_dni:
        return None

    nuevo_paciente = {
        "id": clean_dni,
        "dni": dni,
        "nombre": data.get("nombre"),
        "fecha_nacimiento": data.get("fecha_nacimiento"),
        "obra_social": normalize_obra_social(data.get("obra_social")),
        "nro_afiliado": data.get("nro_afiliado"),
        "observaciones": data.get("observaciones", ""),
        "ultima_actualizacion": datetime.now().isoformat(),
    }

    try:
        return storage_service.save_paciente(nuevo_paciente, pacientes_dir=PACIENTES_DIR)
    except Exception as e:
        print(f"Error al guardar paciente: {e}")
        return None


def update_paciente(id_paciente: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    paciente_actual = storage_service.get_paciente(id_paciente, pacientes_dir=PACIENTES_DIR)
    if not paciente_actual:
        return None

    try:
        if "obra_social" in data:
            data = dict(data)
            data["obra_social"] = normalize_obra_social(data.get("obra_social"))
        paciente_actual.update(data)
        paciente_actual["ultima_actualizacion"] = datetime.now().isoformat()
        return storage_service.save_paciente(paciente_actual, pacientes_dir=PACIENTES_DIR)
    except Exception as e:
        print(f"Error actualizando paciente: {e}")
        return None
