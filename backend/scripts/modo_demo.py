"""
Gestor seguro para alternar backend/data y backend/uploads entre:
  - MODO DEMO (dataset sintético con evolución, sin datos reales)
  - MODO REAL (tus datos originales, resguardados en backend/data_real_backup)

Uso:
  python scripts/modo_demo.py --activar     # Resguarda datos reales y activa la demo
  python scripts/modo_demo.py --restaurar   # Restaura tus datos reales intactos
  python scripts/modo_demo.py --estado      # Muestra el modo actual y conteos
"""

import argparse
import os
import shutil
import sys

BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(BACKEND_ROOT, "data")
UPLOADS_DIR = os.path.join(BACKEND_ROOT, "uploads")

DATA_DEMO_DIR = os.path.join(BACKEND_ROOT, "data_demo")
UPLOADS_DEMO_DIR = os.path.join(BACKEND_ROOT, "uploads_demo")

DATA_REAL_BACKUP = os.path.join(BACKEND_ROOT, "data_real_backup")
UPLOADS_REAL_BACKUP = os.path.join(BACKEND_ROOT, "uploads_real_backup")

DEMO_MARKER = os.path.join(DATA_DIR, ".demo_active")


def _contar_json(path: str) -> int:
    if not os.path.isdir(path):
        return 0
    return sum(1 for f in os.listdir(path) if f.endswith(".json"))


def mostrar_estado() -> None:
    en_demo = os.path.exists(DEMO_MARKER)
    tiene_backup = os.path.isdir(DATA_REAL_BACKUP)
    pacs = _contar_json(os.path.join(DATA_DIR, "pacientes"))
    hists = _contar_json(os.path.join(DATA_DIR, "historias"))

    print("==========================================")
    print(f"Estado actual de backend/data: {'MODO DEMO (sintético)' if en_demo else 'MODO REAL'}")
    print(f"  - Pacientes activos: {pacs}")
    print(f"  - Historias activas: {hists}")
    print(f"  - Backup de datos reales presente: {'Sí' if tiene_backup else 'No'}")
    if tiene_backup:
        pacs_b = _contar_json(os.path.join(DATA_REAL_BACKUP, "pacientes"))
        hists_b = _contar_json(os.path.join(DATA_REAL_BACKUP, "historias"))
        print(f"    (Backup real: {pacs_b} pacientes, {hists_b} historias)")
    print("==========================================")


def activar_demo(regenerar: bool = False) -> None:
    if regenerar or not os.path.isdir(DATA_DEMO_DIR):
        from generar_demo import generar_dataset_demo
        generar_dataset_demo()

    en_demo = os.path.exists(DEMO_MARKER)

    if not en_demo:
        if os.path.isdir(DATA_REAL_BACKUP):
            print("[ERROR] Ya existe backend/data_real_backup pero backend/data no tiene marcador .demo_active.")
            print("        Por seguridad no se sobreescribe el backup. Revisá las carpetas manualmente.")
            sys.exit(1)

        if os.path.isdir(DATA_DIR):
            print(f"[INFO] Resguardando datos reales: {DATA_DIR} -> {DATA_REAL_BACKUP}")
            shutil.move(DATA_DIR, DATA_REAL_BACKUP)
        if os.path.isdir(UPLOADS_DIR):
            print(f"[INFO] Resguardando archivos reales: {UPLOADS_DIR} -> {UPLOADS_REAL_BACKUP}")
            shutil.move(UPLOADS_DIR, UPLOADS_REAL_BACKUP)
    else:
        print("[INFO] Ya estabas en MODO DEMO. Reiniciando dataset de demo limpio...")
        if os.path.isdir(DATA_DIR):
            shutil.rmtree(DATA_DIR)
        if os.path.isdir(UPLOADS_DIR):
            shutil.rmtree(UPLOADS_DIR)

    shutil.copytree(DATA_DEMO_DIR, DATA_DIR)
    if os.path.isdir(UPLOADS_DEMO_DIR):
        shutil.copytree(UPLOADS_DEMO_DIR, UPLOADS_DIR)
    else:
        os.makedirs(UPLOADS_DIR, exist_ok=True)

    with open(DEMO_MARKER, "w", encoding="utf-8") as f:
        f.write("NeuroSoft DEMO dataset active. Run 'python scripts/modo_demo.py --restaurar' to restore real data.\n")

    print("[OK] MODO DEMO activado correctamente. Tus datos reales están intactos en backend/data_real_backup.")
    mostrar_estado()


def restaurar_real() -> None:
    if not os.path.exists(DEMO_MARKER):
        print("[INFO] backend/data ya está en MODO REAL (no se encontró marcador .demo_active).")
        mostrar_estado()
        return

    if not os.path.isdir(DATA_REAL_BACKUP):
        print("[ERROR] No se encontró backend/data_real_backup. No se realizan cambios.")
        sys.exit(1)

    if os.path.isdir(DATA_DIR):
        shutil.rmtree(DATA_DIR)
    if os.path.isdir(UPLOADS_DIR):
        shutil.rmtree(UPLOADS_DIR)

    shutil.move(DATA_REAL_BACKUP, DATA_DIR)
    if os.path.isdir(UPLOADS_REAL_BACKUP):
        shutil.move(UPLOADS_REAL_BACKUP, UPLOADS_DIR)
    else:
        os.makedirs(UPLOADS_DIR, exist_ok=True)

    print("[OK] Datos reales restaurados correctamente en backend/data y backend/uploads.")
    mostrar_estado()


def main() -> None:
    parser = argparse.ArgumentParser(description="Alterna entre MODO DEMO y MODO REAL de forma segura.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--activar", action="store_true", help="Resguarda datos reales y activa dataset sintético de demo")
    group.add_argument("--restaurar", action="store_true", help="Restaura tus datos reales desde el backup")
    group.add_argument("--estado", action="store_true", help="Muestra si estás en modo demo o real")
    parser.add_argument("--regenerar", action="store_true", help="Regenera data_demo antes de activar")
    args = parser.parse_args()

    if args.estado:
        mostrar_estado()
    elif args.activar:
        activar_demo(regenerar=args.regenerar)
    elif args.restaurar:
        restaurar_real()


if __name__ == "__main__":
    main()
