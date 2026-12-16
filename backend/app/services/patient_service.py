import re
import unicodedata
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.services import storage_service
from app.utils.gender import normalize_sexo, resolve_patient_gender
from app.utils.normalize import normalize_obra_social

PACIENTES_DIR = "./data/pacientes"


def _enrich_paciente_gender(paciente: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Completa sexo y sexo_origen ('confirmado' | 'presunto' | None) al leer un paciente."""
    if not isinstance(paciente, dict):
        return paciente
    sexo_actual = normalize_sexo(paciente.get("sexo"))
    origen_actual = paciente.get("sexo_origen")
    if sexo_actual and origen_actual in ("confirmado", "presunto"):
        paciente["sexo"] = sexo_actual
        return paciente
    sexo, origen = resolve_patient_gender(
        sexo_explicit=sexo_actual if origen_actual == "confirmado" else None,
        nombre_str=paciente.get("nombre"),
        existing_sexo=sexo_actual,
        existing_origen=origen_actual,
    )
    paciente["sexo"] = sexo
    paciente["sexo_origen"] = origen
    return paciente


def _norm_afiliado(val: Optional[str]) -> str:
    if not val:
        return ""
    # Quitar prefijos de obra social (ej. "IOMA: 9505179955/00") y dejar solo alfanuméricos
    s = re.sub(r"^[a-zA-Z\s\.]+:\s*", "", str(val).strip())
    return re.sub(r"[^a-zA-Z0-9]", "", s).upper()


def _norm_name_tokens(nombre: Optional[str]) -> frozenset:
    if not nombre:
        return frozenset()
    clean = "".join(
        c for c in unicodedata.normalize("NFD", str(nombre).lower())
        if unicodedata.category(c) != "Mn"
    )
    if "desconocido" in clean:
        return frozenset()
    toks = [t for t in re.sub(r"[^a-z\s]", " ", clean).split() if len(t) >= 2]
    return frozenset(toks)


def are_names_compatible(nombre_a: Optional[str], nombre_b: Optional[str]) -> bool:
    """Devuelve True si los nombres comparten al menos un token o alguno está vacío/desconocido."""
    toks_a = _norm_name_tokens(nombre_a)
    toks_b = _norm_name_tokens(nombre_b)
    if not toks_a or not toks_b:
        return True
    return bool(toks_a & toks_b)


def resolve_dni_from_master(paciente_data: Dict[str, Any]) -> Optional[str]:
    """
    Si una historia llega sin DNI, intenta vincularla de forma segura contra el maestro
    de pacientes por Nº de afiliado exacto (>=6 dígitos) o por coincidencia unívoca de
    tokens de nombre (ej. 'Ana Carolina Battista' == 'Battista, Ana Carolina').
    """
    if not isinstance(paciente_data, dict):
        return None
    existing_dni = storage_service.clean_dni(paciente_data.get("dni"))
    if existing_dni:
        return existing_dni

    pacientes = storage_service.list_pacientes(pacientes_dir=PACIENTES_DIR)
    if not pacientes:
        return None

    # 1. Coincidencia exacta por Nº de afiliado (>= 6 dígitos para evitar colisiones cortas)
    #    Validando compatibilidad de nombre/fecha de nacimiento para no mezclar familiares
    #    que comparten grupo familiar / número de afiliado o plantillas reutilizadas.
    toks_in = _norm_name_tokens(paciente_data.get("nombre"))
    fnac_in = str(paciente_data.get("fecha_nacimiento") or "").strip()[:10]
    af_in = _norm_afiliado(paciente_data.get("nro_afiliado"))
    if af_in and sum(ch.isdigit() for ch in af_in) >= 6:
        matches_af = []
        for p in pacientes:
            dni_p = storage_service.clean_dni(p.get("dni") or p.get("id"))
            if not dni_p or _norm_afiliado(p.get("nro_afiliado")) != af_in:
                continue
            toks_p = _norm_name_tokens(p.get("nombre"))
            if toks_in and toks_p and not (toks_in & toks_p):
                continue
            fnac_p = str(p.get("fecha_nacimiento") or "").strip()[:10]
            if fnac_in and fnac_p and fnac_in != fnac_p:
                continue
            matches_af.append(dni_p)
        if len(matches_af) == 1:
            return matches_af[0]

    # 2. Coincidencia unívoca por conjunto de tokens del nombre (>= 2 tokens)
    if len(toks_in) >= 2:
        matches_nom = []
        for p in pacientes:
            dni_p = storage_service.clean_dni(p.get("dni") or p.get("id"))
            if not dni_p:
                continue
            toks_p = _norm_name_tokens(p.get("nombre"))
            if toks_p == toks_in:
                fnac_p = str(p.get("fecha_nacimiento") or "").strip()[:10]
                if fnac_in and fnac_p and fnac_in != fnac_p:
                    continue
                matches_nom.append(dni_p)
        if len(matches_nom) == 1:
            return matches_nom[0]

    return None


def upsert_paciente_from_nlp(paciente_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Recibe datos del paciente extraídos por NLP y crea/actualiza el registro maestro."""
    dni = paciente_data.get("dni")
    if not dni:
        return None

    clean_dni = storage_service.clean_dni(dni)
    if not clean_dni:
        return None

    paciente_existente = storage_service.get_paciente(clean_dni, pacientes_dir=PACIENTES_DIR) or {}

    nom_in = str(paciente_data.get("nombre") or "").strip()
    nom_ex = str(paciente_existente.get("nombre") or "").strip()
    if nom_ex and "desconocido" not in nom_ex.lower() and nom_in and not are_names_compatible(nom_ex, nom_in):
        # Nunca sobrescribir el nombre del maestro con una persona distinta
        nombre_final = nom_ex
    elif nom_in and "desconocido" not in nom_in.lower():
        if nom_ex and "desconocido" not in nom_ex.lower() and len(_norm_name_tokens(nom_ex)) > len(_norm_name_tokens(nom_in)):
            nombre_final = nom_ex
        else:
            nombre_final = nom_in
    else:
        nombre_final = nom_ex or nom_in or None

    sexo_resuelto, sexo_origen = resolve_patient_gender(
        sexo_explicit=paciente_data.get("sexo"),
        nombre_str=nombre_final,
        existing_sexo=paciente_existente.get("sexo"),
        existing_origen=paciente_existente.get("sexo_origen"),
    )

    nuevo_paciente = {
        "id": clean_dni,
        "dni": dni,
        "nombre": nombre_final,
        "fecha_nacimiento": paciente_data.get("fecha_nacimiento") or paciente_existente.get("fecha_nacimiento"),
        "sexo": sexo_resuelto,
        "sexo_origen": sexo_origen,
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
    return [_enrich_paciente_gender(p) for p in storage_service.list_pacientes(pacientes_dir=PACIENTES_DIR)]


def get_paciente_by_id(id_paciente: str) -> Optional[Dict[str, Any]]:
    return _enrich_paciente_gender(storage_service.get_paciente(id_paciente, pacientes_dir=PACIENTES_DIR))


def delete_paciente_by_id(id_paciente: str) -> bool:
    return storage_service.delete_paciente(id_paciente, pacientes_dir=PACIENTES_DIR)


def crear_nuevo_paciente(data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    dni = str(data.get("dni", ""))
    clean_id = storage_service.clean_dni(dni)
    if not clean_id:
        return None

    sexo_resuelto, sexo_origen = resolve_patient_gender(
        sexo_explicit=data.get("sexo"),
        nombre_str=data.get("nombre"),
    )

    nuevo_paciente = {
        "id": clean_id,
        "dni": dni,
        "nombre": data.get("nombre"),
        "fecha_nacimiento": data.get("fecha_nacimiento"),
        "sexo": sexo_resuelto,
        "sexo_origen": sexo_origen,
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

    sexo_resuelto, sexo_origen = resolve_patient_gender(
        sexo_explicit=data.get("sexo"),
        nombre_str=data.get("nombre"),
    )

    nuevo_paciente = {
        "id": clean_dni,
        "dni": dni,
        "nombre": data.get("nombre"),
        "fecha_nacimiento": data.get("fecha_nacimiento"),
        "sexo": sexo_resuelto,
        "sexo_origen": sexo_origen,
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
        data_norm = dict(data)
        if "obra_social" in data_norm:
            data_norm["obra_social"] = normalize_obra_social(data_norm.get("obra_social"))
        if "sexo" in data_norm:
            sexo_norm = normalize_sexo(data_norm.get("sexo"))
            if sexo_norm:
                data_norm["sexo"] = sexo_norm
                data_norm["sexo_origen"] = "confirmado"
            else:
                data_norm["sexo"] = None
                data_norm["sexo_origen"] = None
        elif "nombre" in data_norm and paciente_actual.get("sexo_origen") != "confirmado":
            sexo_res, origen_res = resolve_patient_gender(
                sexo_explicit=None,
                nombre_str=data_norm.get("nombre"),
            )
            data_norm["sexo"] = sexo_res
            data_norm["sexo_origen"] = origen_res
        paciente_actual.update(data_norm)
        paciente_actual["ultima_actualizacion"] = datetime.now().isoformat()
        return storage_service.save_paciente(paciente_actual, pacientes_dir=PACIENTES_DIR)
    except Exception as e:
        print(f"Error actualizando paciente: {e}")
        return None
