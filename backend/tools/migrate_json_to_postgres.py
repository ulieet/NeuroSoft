"""
Migra registros existentes en archivos JSON locales (./data/pacientes, ./data/historias, ./data/jobs)
hacia la base PostgreSQL (modelo híbrido relacional + JSONB) de forma idempotente.
"""
import json
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db.database import get_persistence_mode, init_db
from app.services import storage_service


def migrate(
    pacientes_dir: str = "./data/pacientes",
    historias_dir: str = "./data/historias",
    jobs_dir: str = "./data/jobs",
) -> None:
    if not init_db(force=True):
        print(
            "ERROR: No se pudo conectar a la base de datos SQL. "
            "Verificá DATABASE_URL y que PostgreSQL esté en ejecución."
        )
        sys.exit(1)

    print(f"Conectado en modo: {get_persistence_mode()}")

    pac_ok = 0
    if os.path.exists(pacientes_dir):
        for fname in sorted(os.listdir(pacientes_dir)):
            if not fname.endswith(".json"):
                continue
            try:
                with open(os.path.join(pacientes_dir, fname), "r", encoding="utf-8") as f:
                    p = json.load(f)
                storage_service.save_paciente(p, pacientes_dir=pacientes_dir)
                pac_ok += 1
            except Exception as exc:
                print(f"[WARN] Paciente {fname}: {exc}")

    hist_ok = 0
    hist_skip = 0
    if os.path.exists(historias_dir):
        for fname in sorted(os.listdir(historias_dir)):
            if not fname.endswith(".json"):
                continue
            try:
                with open(os.path.join(historias_dir, fname), "r", encoding="utf-8") as f:
                    h = json.load(f)
                dedup_key = h.get("dedup_key")
                if dedup_key and storage_service.exists_dedup_key(dedup_key, data_dir=historias_dir):
                    # Si ya existe ese ID, actualiza; si es otro ID con igual dedup_key, omite
                    existing = storage_service.get_historia(str(h.get("id")), data_dir=historias_dir)
                    if existing is None:
                        hist_skip += 1
                        continue
                storage_service.save_historia(h, data_dir=historias_dir)
                hist_ok += 1
            except Exception as exc:
                print(f"[WARN] Historia {fname}: {exc}")

    jobs_ok = 0
    if os.path.exists(jobs_dir):
        for fname in sorted(os.listdir(jobs_dir)):
            if not fname.endswith(".json"):
                continue
            try:
                with open(os.path.join(jobs_dir, fname), "r", encoding="utf-8") as f:
                    j = json.load(f)
                if j.get("job_id"):
                    storage_service.save_job_status(j, jobs_dir=jobs_dir)
                    jobs_ok += 1
            except Exception as exc:
                print(f"[WARN] Job {fname}: {exc}")

    print(
        f"Migración finalizada -> Pacientes: {pac_ok} | "
        f"Historias: {hist_ok} (omitidas por dedup: {hist_skip}) | Jobs: {jobs_ok}"
    )


if __name__ == "__main__":
    migrate()
