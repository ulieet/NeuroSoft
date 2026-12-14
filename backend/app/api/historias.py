from fastapi import APIRouter, HTTPException, Body
import os
import shutil
import uuid
from typing import List, Dict, Any, Optional
from fastapi.responses import FileResponse
from app.services import profile_service, storage_service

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
    if "id" not in historia or not historia["id"]:
        historia["id"] = str(uuid.uuid4())
    
    if "estado" not in historia:
        historia["estado"] = "pendiente"
        
    try:
        _save_historia(historia)
        return historia
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al guardar historia: {str(e)}")

@router.get("/historias", summary="Listar historias clínicas")
def listar_historias(dni: Optional[str] = None, include_data: bool = False):
    clean_dni_filter = "".join(filter(str.isdigit, str(dni))) if dni else ""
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
                if isinstance(d, str) and d.strip() and not d.strip().endswith(":")
            ]
            diagnostico_presunto = (
                presuntos_limpios[0]
                if presuntos_limpios
                else (
                    diferenciales[0].strip()
                    if diferenciales and isinstance(diferenciales[0], str) and diferenciales[0].strip()
                    else None
                )
            )
            forma_final = enf.get("forma") if enf.get("forma") else h.get("formaEvolutiva")
            fecha_final = consulta.get("fecha") if consulta.get("fecha") else h.get("fecha")
            edss_final = enf.get("edss") if enf.get("edss") is not None else h.get("escalaEDSS")

            item = {
                "id": h.get("id"),
                "estado": h.get("estado", "pendiente"),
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

    return {
        "id": h["id"],
        "estado": h.get("estado", "pendiente"),
        "nivel_criticidad": h.get("nivel_criticidad", "medio"),
        "borrador": h.get("borrador"),
        "validada": h.get("validada")
    }

@router.get("/historias/{id_historia}", summary="Obtener historia completa")
def obtener_historia_completa(id_historia: str):
    h = _load_historia(id_historia)
    return h

@router.patch("/historias/{id_historia}/validacion", summary="Validar historia individual")
def validar_historia(id_historia: str, historia_validada: Dict[str, Any]):
    h = _load_historia(id_historia)
    borrador = h.get("borrador", {})
    
    # Registrar silenciosamente el feedback (diff entre borrador original y lo validado)
    try:
        medico_id = historia_validada.get("medico_id")
        profile_service.record_validation_feedback(id_historia, borrador, historia_validada, medico_id)
    except Exception as ex:
        print(f"[WARN] Error al registrar feedback de validación: {ex}")

    h["validada"] = historia_validada
    h["estado"] = historia_validada.get("estado", "validada") 
    h["nivel_criticidad"] = historia_validada.get("nivel_criticidad", "medio")
    _save_historia(h)
    return {"id": h["id"], "estado": h["estado"], "validada": h["validada"]}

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