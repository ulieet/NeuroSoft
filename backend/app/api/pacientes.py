from fastapi import APIRouter, HTTPException
from typing import Dict, Any
from app.services import patient_service, storage_service

router = APIRouter()

PATH_HISTORIAS = "./data/historias"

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
            storage_service.delete_historias_by_dni(dni_objetivo, data_dir=PATH_HISTORIAS)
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
    paciente = patient_service.update_paciente(id_paciente, data)
    if not paciente:
        raise HTTPException(status_code=404, detail="Paciente no encontrado")
    return paciente

@router.post("/pacientes", summary="Registrar paciente manualmente")
def registrar_paciente(data: Dict[str, Any]):
    paciente = patient_service.crear_paciente_manual(data)
    if not paciente:
        raise HTTPException(status_code=400, detail="Error al crear el registro del paciente")
    return paciente