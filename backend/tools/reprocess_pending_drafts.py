"""
Reprocesa de forma segura e idempotente únicamente las historias en estado
'pendiente_validacion' (o 'pendiente') usando el extractor NLP actual y
storage_service (compatible con PostgreSQL+JSONB y fallback JSON local).

Nunca sobrescribe historias ya validadas ('validada').
"""
import argparse
import contextlib
import io
import logging
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, BACKEND_DIR)

from app.services import nlp_service, patient_service, storage_service  # noqa: E402


def reprocess_pending(data_dir: str = "./data/historias", uploads_dir: str = "./uploads", dry_run: bool = False):
    logging.disable(logging.CRITICAL)
    historias = storage_service.list_all_historias(data_dir=data_dir)
    total = len(historias)
    reprocessed = 0
    changed_count = 0
    skipped_validated = 0
    skipped_missing_file = 0
    errors = 0

    for h in historias:
        if h.get("estado") == "validada" or h.get("validada"):
            skipped_validated += 1
            continue

        borrador_prev = h.get("borrador") or {}
        fuente = borrador_prev.get("fuente") or {}
        nombre_archivo = fuente.get("nombre_archivo")
        nombre_original = fuente.get("nombre_original")
        if not nombre_archivo:
            skipped_missing_file += 1
            continue

        file_path = os.path.join(uploads_dir, nombre_archivo)
        if not os.path.exists(file_path):
            skipped_missing_file += 1
            continue

        try:
            with contextlib.redirect_stdout(io.StringIO()):
                nuevo_borrador = nlp_service.process(
                    file_path,
                    original_filename=nombre_original,
                )
            if nuevo_borrador.get("paciente"):
                if not nuevo_borrador["paciente"].get("dni"):
                    resolved_dni = patient_service.resolve_dni_from_master(nuevo_borrador["paciente"])
                    if resolved_dni:
                        nuevo_borrador["paciente"]["dni"] = resolved_dni
                if nuevo_borrador["paciente"].get("dni"):
                    pac_m = patient_service.get_paciente_by_id(nuevo_borrador["paciente"]["dni"])
                    if isinstance(pac_m, dict):
                        nom_b = str(nuevo_borrador["paciente"].get("nombre") or "").strip()
                        if (not nom_b or "desconocido" in nom_b.lower()) and pac_m.get("nombre"):
                            nuevo_borrador["paciente"]["nombre"] = pac_m["nombre"]
                        if not nuevo_borrador["paciente"].get("sexo") and pac_m.get("sexo"):
                            nuevo_borrador["paciente"]["sexo"] = pac_m["sexo"]
        except Exception as ex:
            errors += 1
            print(f"[ERROR] {h.get('id')} ({nombre_archivo}): {ex}")
            continue

        reprocessed += 1
        alertas = nlp_service.evaluate_quality_alerts(nuevo_borrador)
        nuevo_estado = "validada" if not alertas else "pendiente_validacion"
        cambio_estado = (
            h.get("estado") != nuevo_estado
            or h.get("alertas_validacion") != alertas
        )
        if nuevo_borrador != borrador_prev or cambio_estado:
            changed_count += 1
            if not dry_run:
                h["borrador"] = nuevo_borrador
                h["estado"] = nuevo_estado
                h["auto_validada"] = len(alertas) == 0
                h["alertas_validacion"] = alertas
                storage_service.save_historia(h, data_dir=data_dir)
                if nuevo_borrador.get("paciente"):
                    patient_service.upsert_paciente_from_nlp(nuevo_borrador["paciente"])

    print(
        f"Total: {total} | Reprocesadas: {reprocessed} | Con cambios: {changed_count} | "
        f"Omitidas (validadas): {skipped_validated} | Sin archivo: {skipped_missing_file} | Errores: {errors}"
        + (" [DRY-RUN]" if dry_run else "")
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reprocesa borradores pendientes con el extractor NLP actual.")
    parser.add_argument("--dry-run", action="store_true", help="Simula sin guardar cambios.")
    args = parser.parse_args()
    os.chdir(BACKEND_DIR)
    reprocess_pending(dry_run=args.dry_run)
