from fastapi import APIRouter, HTTPException, Body
import os
import shutil
import uuid
from typing import List, Dict, Any, Optional
from fastapi.responses import FileResponse
from app.services import nlp_service, patient_service, storage_service
from app.utils.validators import validate_and_normalize_date, validate_dni_value, validate_edss_value

DATA_DIR = "./data/historias"
UPLOAD_DIR = "./uploads"  

router = APIRouter()

def _load_historia(id_historia: str) -> Dict[str, Any]:
    historia = storage_service.get_historia(id_historia, data_dir=DATA_DIR)
    if not historia:
        raise HTTPException(status_code=404, detail="Historia no encontrada")
    return historia

def _save_historia(historia: Dict[str, Any]):
    storage_service.save_historia(historia, data_dir=DATA_DIR)

@router.post("/historias", summary="Crear nueva historia clínica manual")
def crear_historia(historia: Dict[str, Any] = Body(...)):
    if not isinstance(historia, dict) or not historia:
        raise HTTPException(status_code=400, detail="El cuerpo de la historia clínica no puede estar vacío.")

    borrador = historia.get("borrador") if isinstance(historia.get("borrador"), dict) else None
    fecha_raw = (
        (borrador.get("consulta") or {}).get("fecha")
        if borrador and isinstance(borrador.get("consulta"), dict)
        else historia.get("fecha")
    )
    if fecha_raw:
        fecha_norm = validate_and_normalize_date(fecha_raw, "Fecha de Consulta", required=False, allow_future=False)
        if borrador and isinstance(borrador.get("consulta"), dict):
            borrador["consulta"]["fecha"] = fecha_norm
        if "fecha" in historia:
            historia["fecha"] = fecha_norm

    edss_raw = (
        (borrador.get("enfermedad") or {}).get("edss")
        if borrador and isinstance(borrador.get("enfermedad"), dict)
        else historia.get("escalaEDSS")
    )
    if edss_raw is not None and str(edss_raw).strip() != "":
        edss_norm = validate_edss_value(edss_raw)
        if borrador and isinstance(borrador.get("enfermedad"), dict):
            borrador["enfermedad"]["edss"] = edss_norm
        if "escalaEDSS" in historia:
            historia["escalaEDSS"] = edss_norm

    if "id" not in historia or not historia["id"]:
        historia["id"] = str(uuid.uuid4())
    
    if "estado" not in historia:
        historia["estado"] = "pendiente_validacion"
        
    try:
        _save_historia(historia)
        return historia
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al guardar historia: {str(e)}")

def _compute_alertas_vigentes(data_ref: Dict[str, Any], pac_maestro: Optional[Dict[str, Any]] = None) -> List[str]:
    if not isinstance(data_ref, dict):
        return nlp_service.evaluate_quality_alerts(data_ref)
    if isinstance(pac_maestro, dict):
        pac_orig = data_ref.get("paciente") if isinstance(data_ref.get("paciente"), dict) else {}
        pac_merged = dict(pac_orig)
        changed = False
        if pac_maestro.get("sexo") and not pac_merged.get("sexo"):
            pac_merged["sexo"] = pac_maestro["sexo"]
            changed = True
        nom_orig = str(pac_merged.get("nombre") or "").strip()
        nom_m = str(pac_maestro.get("nombre") or "").strip()
        if (not nom_orig or "desconocido" in nom_orig.lower()) and nom_m and "desconocido" not in nom_m.lower():
            pac_merged["nombre"] = nom_m
            changed = True
        if changed:
            data_ref = {**data_ref, "paciente": pac_merged}
    return nlp_service.evaluate_quality_alerts(data_ref)


@router.get("/historias", summary="Listar historias clínicas")
def listar_historias(dni: Optional[str] = None, include_data: bool = False):
    clean_dni_filter = "".join(filter(str.isdigit, str(dni))) if dni else ""
    pacientes_maestro = {
        storage_service.clean_dni(p.get("dni") or p.get("id")): p
        for p in patient_service.get_all_pacientes()
        if isinstance(p, dict) and storage_service.clean_dni(p.get("dni") or p.get("id"))
    }
    items: List[Dict[str, Any]] = []
    for h in storage_service.list_all_historias(data_dir=DATA_DIR):
        try:
            data_source = h.get("validada") or h.get("borrador") or {}
            enf = data_source.get("enfermedad", {})
            borrador_enf = (h.get("borrador") or {}).get("enfermedad", {})
            paciente = data_source.get("paciente", {})
            consulta = data_source.get("consulta", {})

            paciente_final = paciente if paciente else h.get("paciente_snapshot", {})
            if clean_dni_filter:
                dni_hist = "".join(
                    filter(str.isdigit, str(paciente_final.get("dni") or paciente_final.get("id") or ""))
                )
                if dni_hist != clean_dni_filter:
                    continue
            diagnostico_final = enf.get("diagnostico") if enf.get("diagnostico") else h.get("diagnostico")
            diferenciales = (
                enf.get("diagnosticos_diferenciales")
                or borrador_enf.get("diagnosticos_diferenciales")
                or h.get("diagnosticos_diferenciales")
                or []
            )
            presuntos_limpios = [
                d.strip()
                for d in diferenciales
                if nlp_service.is_valid_diagnostic_term(d)
            ]
            diagnostico_presunto = presuntos_limpios[0] if presuntos_limpios else None
            diferenciales = presuntos_limpios
            forma_final = enf.get("forma") if enf.get("forma") else h.get("formaEvolutiva")
            fecha_final = consulta.get("fecha") if consulta.get("fecha") else h.get("fecha")
            edss_final = enf.get("edss") if enf.get("edss") is not None else h.get("escalaEDSS")

            estado_actual = h.get("estado", "pendiente")
            dni_item = storage_service.clean_dni(paciente_final.get("dni") or paciente_final.get("id"))
            pac_m = pacientes_maestro.get(dni_item)
            if isinstance(pac_m, dict) and isinstance(paciente_final, dict):
                nom_p = str(paciente_final.get("nombre") or "").strip()
                nom_m = str(pac_m.get("nombre") or "").strip()
                if (not nom_p or "desconocido" in nom_p.lower()) and nom_m and "desconocido" not in nom_m.lower():
                    paciente_final = {**paciente_final, "nombre": nom_m}
            alertas_val = (
                []
                if estado_actual == "validada"
                else _compute_alertas_vigentes(data_source, pac_m)
            )
            item = {
                "id": h.get("id"),
                "estado": estado_actual,
                "auto_validada": bool(h.get("auto_validada", False)),
                "alertas_validacion": alertas_val,
                "nivel_criticidad": h.get("nivel_criticidad", "medio"),
                "paciente": paciente_final,
                "diagnostico": diagnostico_final,
                "diagnostico_presunto": diagnostico_presunto,
                "diagnosticos_diferenciales": diferenciales,
                "forma": forma_final,
                "fecha_consulta": fecha_final,
                "edss": edss_final,
            }
            if include_data:
                item["data"] = data_source
            items.append(item)
        except Exception:
            continue

    return {
        "total": len(items),
        "items": items
    }

@router.get("/historias/{id_historia}/borrador", summary="Obtener borrador")
def obtener_borrador(id_historia: str):
    h = _load_historia(id_historia)
    
   
    if "borrador" not in h and "validada" not in h:
        borrador_simulado = {
            "paciente": h.get("paciente_snapshot", {}),
            "enfermedad": {
                "diagnostico": h.get("diagnostico"),
                "codigo": h.get("codigoDiagnostico"),
                "forma": h.get("formaEvolutiva"),
                "fecha_inicio": h.get("fechaInicioEnfermedad"),
                "edss": h.get("escalaEDSS")
            },
            "consulta": {
                "fecha": h.get("fecha"),
                "medico": h.get("medico")
            },
            "secciones_texto": {
                "sintomas_principales": h.get("sintomasPrincipales"),
                "antecedentes": h.get("antecedentes"),
                "agrupacion_sindromica": h.get("agrupacionSindromica"),
                "examen_fisico": h.get("examenFisico"),
                "evolucion": h.get("evolucion"),
                "comentario": h.get("tratamiento")
            },
            "tratamientos": h.get("medicamentos", []),
            "complementarios": {
                "puncion_lumbar": {"realizada": h.get("estudiosComplementarios", {}).get("puncionLumbar", False)},
                "rmn": h.get("estudiosComplementarios", {}).get("texto") # Pasamos el texto directo
            },
            "nivel_criticidad": h.get("nivelCriticidad", "medio")
        }
        return {
            "id": h["id"],
            "estado": h.get("estado", "pendiente"),
            "nivel_criticidad": h.get("nivelCriticidad", "medio"),
            "borrador": borrador_simulado,
            "validada": None
        }

    estado_actual = h.get("estado", "pendiente")
    data_ref = h.get("validada") or h.get("borrador") or {}
    pac_ref = data_ref.get("paciente") if isinstance(data_ref, dict) and isinstance(data_ref.get("paciente"), dict) else {}
    dni_ref = storage_service.clean_dni(pac_ref.get("dni") or pac_ref.get("id"))
    pac_maestro = patient_service.get_paciente_by_id(dni_ref) if dni_ref else None
    alertas_val = (
        []
        if estado_actual == "validada"
        else _compute_alertas_vigentes(data_ref, pac_maestro)
    )
    def _limpiar_bloque_difs(bloque: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not isinstance(bloque, dict):
            return bloque
        enf_b = bloque.get("enfermedad")
        if not isinstance(enf_b, dict) or not isinstance(enf_b.get("diagnosticos_diferenciales"), list):
            return bloque
        difs_limpios = [
            d.strip()
            for d in enf_b["diagnosticos_diferenciales"]
            if nlp_service.is_valid_diagnostic_term(d)
        ]
        if difs_limpios == enf_b["diagnosticos_diferenciales"]:
            return bloque
        return {**bloque, "enfermedad": {**enf_b, "diagnosticos_diferenciales": difs_limpios}}

    return {
        "id": h["id"],
        "estado": estado_actual,
        "auto_validada": bool(h.get("auto_validada", False)),
        "alertas_validacion": alertas_val,
        "nivel_criticidad": h.get("nivel_criticidad", "medio"),
        "borrador": _limpiar_bloque_difs(h.get("borrador")),
        "validada": _limpiar_bloque_difs(h.get("validada")),
    }

@router.get("/historias/{id_historia}", summary="Obtener historia completa")
def obtener_historia_completa(id_historia: str):
    h = _load_historia(id_historia)
    return h

@router.patch("/historias/{id_historia}/validacion", summary="Validar historia individual")
def validar_historia(id_historia: str, historia_validada: Dict[str, Any]):
    h = _load_historia(id_historia)
    borrador = h.get("borrador", {})

    forzar_vinculacion = bool(historia_validada.pop("forzar_vinculacion_dni", False))
    pac_val = historia_validada.get("paciente") if isinstance(historia_validada, dict) else None
    if isinstance(pac_val, dict) and pac_val.get("dni") is not None and str(pac_val.get("dni")).strip() != "":
        cid_val = validate_dni_value(pac_val.get("dni"), required=False) or ""
    else:
        cid_val = ""

    enf_val = historia_validada.get("enfermedad") if isinstance(historia_validada, dict) else None
    if isinstance(enf_val, dict):
        if enf_val.get("edss") is not None and str(enf_val.get("edss")).strip() != "":
            enf_val["edss"] = validate_edss_value(enf_val.get("edss"))
        if enf_val.get("fecha_inicio"):
            enf_val["fecha_inicio"] = validate_and_normalize_date(
                enf_val.get("fecha_inicio"),
                "Fecha Inicio Síntomas",
                required=False,
                allow_future=False,
                allow_partial=True,
            )

    cons_val = historia_validada.get("consulta") if isinstance(historia_validada, dict) else None
    if isinstance(cons_val, dict) and cons_val.get("fecha"):
        cons_val["fecha"] = validate_and_normalize_date(
            cons_val.get("fecha"),
            "Fecha de Consulta",
            required=False,
            allow_future=False,
        )

    if cid_val:
        pac_existente = patient_service.get_paciente_by_id(cid_val)
        if pac_existente:
            nombre_ex = pac_existente.get("nombre") or ""
            nombre_in = (pac_val.get("nombre") or "") if isinstance(pac_val, dict) else ""
            if not forzar_vinculacion and not patient_service.are_names_compatible(nombre_ex, nombre_in):
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"El DNI {cid_val} ya pertenece a otro paciente ({nombre_ex or 'Sin nombre'}). "
                        "Verificá el DNI o confirmá explícitamente la vinculación."
                    ),
                )
            # Si se confirmó vinculación a un paciente existente con otro nombre, alinear nombre al maestro
            if forzar_vinculacion and nombre_ex and isinstance(pac_val, dict):
                pac_val["nombre"] = nombre_ex

    h["validada"] = historia_validada
    h["estado"] = historia_validada.get("estado", "validada")
    h["auto_validada"] = False
    h["alertas_validacion"] = [] if h["estado"] == "validada" else nlp_service.evaluate_quality_alerts(historia_validada)
    h["nivel_criticidad"] = historia_validada.get("nivel_criticidad", "medio")
    _save_historia(h)

    # Si se completó un DNI (o género) al validar, actualizar maestro y vincular en bloque otras historias pendientes
    vinculadas_en_bloque = 0
    if isinstance(pac_val, dict) and cid_val:
        try:
            pac_maestro = patient_service.upsert_paciente_from_nlp(pac_val)
            cid_val = storage_service.clean_dni(pac_val.get("dni"))
            sexo_maestro = pac_maestro.get("sexo") if isinstance(pac_maestro, dict) else None
            for otra in storage_service.list_all_historias(data_dir=DATA_DIR):
                if otra.get("id") == h.get("id") or otra.get("estado") == "validada":
                    continue
                b_otra = otra.get("borrador") if isinstance(otra.get("borrador"), dict) else None
                p_otra = b_otra.get("paciente") if b_otra and isinstance(b_otra.get("paciente"), dict) else None
                if not p_otra:
                    continue
                modificada = False
                if not storage_service.clean_dni(p_otra.get("dni")):
                    resolved = patient_service.resolve_dni_from_master(p_otra)
                    if resolved:
                        p_otra["dni"] = resolved
                        modificada = True
                if sexo_maestro and storage_service.clean_dni(p_otra.get("dni")) == cid_val and not p_otra.get("sexo"):
                    p_otra["sexo"] = sexo_maestro
                    modificada = True
                if modificada:
                    alertas_otra = nlp_service.evaluate_quality_alerts(b_otra)
                    otra["alertas_validacion"] = alertas_otra
                    if not alertas_otra:
                        otra["estado"] = "validada"
                        otra["auto_validada"] = True
                    storage_service.save_historia(otra, data_dir=DATA_DIR)
                    vinculadas_en_bloque += 1
        except Exception as ex:
            print(f"[WARN] Error en vinculación en bloque tras validación: {ex}")

    return {
        "id": h["id"],
        "estado": h["estado"],
        "validada": h["validada"],
        "vinculadas_en_bloque": vinculadas_en_bloque,
    }

@router.delete("/historias/{id_historia}", summary="Eliminar una historia clínica permanentemente")
def eliminar_historia(id_historia: str):
    try:
        historia = storage_service.delete_historia(id_historia, data_dir=DATA_DIR)
        if not historia:
            raise HTTPException(status_code=404, detail="Historia no encontrada")

        # Intentar borrar archivo adjunto si existe
        try:
            borrador = historia.get("borrador", {})
            if borrador:
                fuente = borrador.get("fuente", {})
                nombre_archivo = fuente.get("nombre_archivo")
                if nombre_archivo:
                    file_path = os.path.join(UPLOAD_DIR, nombre_archivo)
                    if os.path.exists(file_path):
                        os.remove(file_path)
        except Exception:
            pass

        return {"mensaje": "Historia eliminada correctamente", "id": id_historia}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al eliminar la historia: {str(e)}")

@router.delete("/historias", summary="Eliminar todas las historias clínicas y reiniciar el sistema")
def eliminar_todas_las_historias():
    PACIENTES_DIR = "./data/pacientes"
    JOBS_DIR = "./data/jobs"

    storage_service.clear_historias(data_dir=DATA_DIR)
    storage_service.clear_pacientes(pacientes_dir=PACIENTES_DIR)
    storage_service.clear_jobs(jobs_dir=JOBS_DIR)

    if os.path.exists(UPLOAD_DIR):
        for fname in os.listdir(UPLOAD_DIR):
            fpath = os.path.join(UPLOAD_DIR, fname)
            try:
                if os.path.isfile(fpath):
                    os.remove(fpath)
                elif os.path.isdir(fpath):
                    shutil.rmtree(fpath)
            except Exception as e:
                print(f"Error eliminando {fpath}: {e}")

    return {"mensaje": "Todas las historias clínicas, pacientes y subidas fueron eliminadas correctamente."}

@router.post("/historias/validacion-masiva", summary="Aprobar todos los pendientes")
def validar_todas_las_historias():
    historias = storage_service.list_all_historias(data_dir=DATA_DIR)
    if not historias:
        return {"procesadas": 0, "mensaje": "No hay historias pendientes"}

    count = 0
    for h in historias:
        if h.get("estado") != "validada":
            borrador = h.get("borrador")
            if not borrador:
                h["validada"] = h.copy()
            else:
                h["validada"] = borrador

            h["estado"] = "validada"
            if "nivel_criticidad" not in h:
                h["nivel_criticidad"] = "medio"

            _save_historia(h)
            count += 1

    return {"procesadas": count, "mensaje": "Validación masiva completada"}

@router.get("/historias/{id_historia}/archivo", summary="Descargar documento original")
def descargar_archivo_original(id_historia: str):
    try:
        historia = _load_historia(id_historia)
    except HTTPException:
        raise HTTPException(status_code=404, detail="Historia no encontrada")

    borrador = historia.get("borrador", {})
    fuente = borrador.get("fuente", {})
    nombre_archivo = fuente.get("nombre_archivo") or historia.get("nombre_archivo")

    if not nombre_archivo:
        raise HTTPException(status_code=404, detail="Esta historia no tiene un archivo original asociado")

    file_path = os.path.join(UPLOAD_DIR, nombre_archivo)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail=f"El archivo '{nombre_archivo}' no se encuentra en el servidor")

    return FileResponse(
        path=file_path,
        filename=nombre_archivo,
        media_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    )