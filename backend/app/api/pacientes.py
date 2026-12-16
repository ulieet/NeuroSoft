import os
from fastapi import APIRouter, HTTPException
from typing import Dict, Any
from app.services import nlp_service, patient_service, storage_service
from app.utils.validators import validate_and_normalize_date, validate_dni_value, validate_non_empty_text

router = APIRouter()

PATH_HISTORIAS = "./data/historias"
UPLOAD_DIR = "./uploads"

@router.get("/pacientes", summary="Listar todos los pacientes")
def listar_pacientes():
    pacientes = patient_service.get_all_pacientes()
    return {
        "total": len(pacientes),
        "items": pacientes
    }

@router.get("/pacientes/{id_paciente}", summary="Obtener detalle de paciente")
def obtener_paciente(id_paciente: str):
    paciente = patient_service.get_paciente_by_id(id_paciente)
    if not paciente:
        raise HTTPException(status_code=404, detail="Paciente no encontrado")
    return paciente

@router.delete("/pacientes/{id_paciente}", summary="Eliminar paciente e historias asociadas")
def eliminar_paciente(id_paciente: str):
    paciente = patient_service.get_paciente_by_id(id_paciente)
    if not paciente:
        raise HTTPException(status_code=404, detail="Paciente no encontrado")
    
    dni_objetivo = paciente.get("dni") or paciente.get("id")

    if dni_objetivo:
        try:
            cid = storage_service.clean_dni(dni_objetivo)
            archivos_a_borrar = []
            for h in storage_service.list_all_historias(data_dir=PATH_HISTORIAS):
                src = h.get("validada") or h.get("borrador") or {}
                pac = src.get("paciente") if isinstance(src, dict) else {}
                h_dni = storage_service.clean_dni((pac or {}).get("dni") or (pac or {}).get("id"))
                if h_dni and h_dni == cid:
                    borr = h.get("borrador") if isinstance(h.get("borrador"), dict) else {}
                    fuente = borr.get("fuente") if isinstance(borr.get("fuente"), dict) else {}
                    fname = fuente.get("nombre_archivo") or h.get("nombre_archivo")
                    if fname:
                        archivos_a_borrar.append(fname)

            storage_service.delete_historias_by_dni(dni_objetivo, data_dir=PATH_HISTORIAS)

            for fname in archivos_a_borrar:
                fpath = os.path.join(UPLOAD_DIR, fname)
                if os.path.isfile(fpath):
                    try:
                        os.remove(fpath)
                    except Exception as ex_f:
                        print(f"Error al eliminar archivo físico {fpath}: {ex_f}")
        except Exception as e:
            print(f"Error al limpiar historias en cascada: {e}")

    exito = patient_service.delete_paciente_by_id(id_paciente)
    if not exito:
        raise HTTPException(status_code=500, detail="Error al eliminar el registro del paciente")
    
    return {
        "mensaje": "Paciente e historias asociadas eliminados correctamente",
        "id": id_paciente,
        "dni": dni_objetivo
    }

@router.put("/pacientes/{id_paciente}", summary="Actualizar datos de paciente")
def actualizar_paciente(id_paciente: str, data: Dict[str, Any]):
    data_limpia = dict(data)
    if "nombre" in data_limpia:
        data_limpia["nombre"] = validate_non_empty_text(data_limpia.get("nombre"), "Nombre")
    if "fecha_nacimiento" in data_limpia:
        data_limpia["fecha_nacimiento"] = validate_and_normalize_date(
            data_limpia.get("fecha_nacimiento"),
            "Fecha de Nacimiento",
            required=False,
            allow_future=False,
        )

    paciente = patient_service.update_paciente(id_paciente, data_limpia)
    if not paciente:
        raise HTTPException(status_code=404, detail="Paciente no encontrado")

    # Si se confirmó el género del paciente, propagar a sus historias pendientes para destrabar "Falta género"
    sexo_confirmado = paciente.get("sexo")
    cid = storage_service.clean_dni(paciente.get("dni") or paciente.get("id"))
    if sexo_confirmado and cid:
        try:
            for h in storage_service.list_all_historias(data_dir=PATH_HISTORIAS):
                if h.get("estado") == "validada":
                    continue
                b = h.get("borrador") if isinstance(h.get("borrador"), dict) else None
                p = b.get("paciente") if b and isinstance(b.get("paciente"), dict) else None
                if not p:
                    continue
                h_dni = storage_service.clean_dni(p.get("dni") or p.get("id"))
                if h_dni != cid:
                    continue
                p["sexo"] = sexo_confirmado
                alertas = nlp_service.evaluate_quality_alerts(b)
                h["alertas_validacion"] = alertas
                if not alertas:
                    h["estado"] = "validada"
                    h["auto_validada"] = True
                storage_service.save_historia(h, data_dir=PATH_HISTORIAS)
        except Exception as ex:
            print(f"[WARN] Error propagando género a historias pendientes: {ex}")

    return paciente

@router.post("/pacientes", summary="Registrar paciente manualmente")
def registrar_paciente(data: Dict[str, Any]):
    clean_id = validate_dni_value(data.get("dni"), required=True)
    nombre_limpio = validate_non_empty_text(data.get("nombre"), "Nombre")
    fecha_nac_norm = validate_and_normalize_date(
        data.get("fecha_nacimiento"),
        "Fecha de Nacimiento",
        required=False,
        allow_future=False,
    )

    existente = patient_service.get_paciente_by_id(clean_id)
    if existente:
        nombre_ex = existente.get("nombre") or "Sin nombre"
        raise HTTPException(
            status_code=409,
            detail=f"Ya existe un paciente registrado con el DNI {clean_id} ({nombre_ex}).",
        )

    payload_limpio = {
        **data,
        "dni": clean_id,
        "nombre": nombre_limpio,
        "fecha_nacimiento": fecha_nac_norm,
    }
    paciente = patient_service.crear_paciente_manual(payload_limpio)
    if not paciente:
        raise HTTPException(status_code=400, detail="Error al crear el registro del paciente")
    return paciente


@router.post("/pacientes/{id_origen}/fusionar/{id_destino}", summary="Fusionar paciente duplicado en uno existente")
def fusionar_pacientes(id_origen: str, id_destino: str):
    cid_origen = storage_service.clean_dni(id_origen)
    cid_destino = storage_service.clean_dni(id_destino)
    if not cid_origen or not cid_destino or cid_origen == cid_destino:
        raise HTTPException(status_code=400, detail="IDs de origen y destino inválidos para fusionar")

    pac_origen = patient_service.get_paciente_by_id(cid_origen)
    pac_destino = patient_service.get_paciente_by_id(cid_destino)
    if not pac_origen or not pac_destino:
        raise HTTPException(status_code=404, detail="Paciente de origen o destino no encontrado")

    # 1. Reasignar todas las historias del paciente origen al paciente destino
    historias_movidas = 0
    for h in storage_service.list_all_historias(data_dir=PATH_HISTORIAS):
        modificada = False
        for key in ("borrador", "validada"):
            bloque = h.get(key)
            if not isinstance(bloque, dict):
                continue
            pac = bloque.get("paciente")
            if not isinstance(pac, dict):
                continue
            h_dni = storage_service.clean_dni(pac.get("dni") or pac.get("id"))
            if h_dni == cid_origen:
                pac["dni"] = pac_destino.get("dni") or cid_destino
                if pac_destino.get("nombre"):
                    pac["nombre"] = pac_destino["nombre"]
                if pac_destino.get("sexo") and not pac.get("sexo"):
                    pac["sexo"] = pac_destino["sexo"]
                modificada = True
        if modificada:
            storage_service.save_historia(h, data_dir=PATH_HISTORIAS)
            historias_movidas += 1

    # 2. Completar campos vacíos del destino con los del origen (sin pisar datos ya cargados)
    campos_merge: Dict[str, Any] = {}
    for campo in ("fecha_nacimiento", "obra_social", "nro_afiliado", "observaciones"):
        if not pac_destino.get(campo) and pac_origen.get(campo):
            campos_merge[campo] = pac_origen[campo]
    if pac_destino.get("sexo_origen") != "confirmado" and pac_origen.get("sexo_origen") == "confirmado" and pac_origen.get("sexo"):
        campos_merge["sexo"] = pac_origen["sexo"]
    if campos_merge:
        pac_destino = patient_service.update_paciente(cid_destino, campos_merge) or pac_destino

    # 3. Eliminar únicamente el registro maestro duplicado de origen (sus historias ya fueron reasignadas)
    patient_service.delete_paciente_by_id(cid_origen)

    return {
        "mensaje": "Pacientes unificados correctamente",
        "destino": pac_destino,
        "historias_movidas": historias_movidas,
    }