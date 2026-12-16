import os
import sys
import glob
import time
import argparse
from datetime import datetime
from typing import Dict, Any, List

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Agregar backend al path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import app.services.nlp_service as nlp_service

def evaluate_document(file_path: str) -> Dict[str, Any]:
    t0 = time.time()
    basename = os.path.basename(file_path)
    try:
        data = nlp_service.process(file_path)
        elapsed_ms = (time.time() - t0) * 1000
    except Exception as ex:
        elapsed_ms = (time.time() - t0) * 1000
        return {
            "file": basename,
            "path": file_path,
            "status": "FAIL",
            "score": 0,
            "error": str(ex),
            "elapsed_ms": elapsed_ms,
            "dni": None,
            "fecha_consulta": None,
            "diagnostico": None,
            "cie10": None,
            "tratamientos": [],
            "num_rmn": 0,
            "edss": None,
            "debut": None,
            "issues": [f"Error de procesamiento: {ex}"]
        }

    p = data.get("paciente", {})
    c = data.get("consulta", {})
    e = data.get("enfermedad", {})
    sec = data.get("secciones_texto", {})
    comp = data.get("complementarios", {})
    trats = data.get("tratamientos", [])

    dni = p.get("dni")
    fc = c.get("fecha")
    dx = e.get("diagnostico")
    cie10 = e.get("codigo")
    edss = e.get("edss")
    debut = e.get("fecha_inicio")
    rmns = comp.get("rmn", [])

    issues = []
    points = 0
    max_points = 6

    # 1. DNI
    if dni and len(str(dni)) >= 7:
        points += 1
    else:
        issues.append("DNI faltante o inválido")

    # 2. Fecha de consulta
    if fc:
        try:
            fc_dt = datetime.strptime(fc, "%Y-%m-%d")
            if 1990 <= fc_dt.year <= 2030:
                points += 1
            else:
                issues.append(f"Fecha consulta fuera de rango: {fc}")
        except Exception:
            issues.append(f"Fecha consulta formato inválido: {fc}")
    else:
        issues.append("Fecha de consulta faltante")

    # 3. Diagnóstico / CIE-10
    if dx and (cie10 in ["G35", "G36.0", "G36"] or any(k in dx.lower() for k in ["esclerosis", "desmielinizante", "cis", "neuromielitis", "devic"])):
        points += 1
    else:
        issues.append("Diagnóstico principal no reconocido")

    # 4. Tratamientos (DMT o sintomático)
    if trats and len(trats) > 0:
        has_valid_state = any(t.get("estado") in ["Activo", "Suspendido"] for t in trats)
        if has_valid_state:
            points += 1
        else:
            issues.append("Tratamiento sin estado definido")
    else:
        # Algunos documentos puramente diagnósticos pueden no tener tratamiento
        issues.append("Sin tratamientos detectados")

    # 5. Neuroimagen (RMN)
    # Verificar si el documento menciona RMN en su texto
    texto_raw = sec.get("sintomas_principales", "") + " " + sec.get("estudios_complementarios", "") + " " + sec.get("comentario", "")
    if len(rmns) > 0:
        points += 1
    elif "rmn" in texto_raw.lower() or "resonancia" in texto_raw.lower():
        issues.append("Texto menciona RMN pero no se extrajeron estudios")
    else:
        # Documento sin RMN esperada: otorgar punto neutro
        points += 1

    # 6. Debut clínico o EDSS (Métricas neurológicas de evolución)
    if debut or edss is not None:
        points += 1
    else:
        issues.append("Sin EDSS ni fecha de debut clínico")

    score_pct = (points / max_points) * 100
    if score_pct >= 83:  # 5 o 6 puntos de 6
        status = "PASS"
    elif score_pct >= 50: # 3 o 4 puntos de 6
        status = "WARN"
    else:
        status = "FAIL"

    return {
        "file": basename,
        "path": file_path,
        "status": status,
        "score": score_pct,
        "elapsed_ms": elapsed_ms,
        "dni": dni,
        "fecha_consulta": fc,
        "diagnostico": dx,
        "cie10": cie10,
        "tratamientos": trats,
        "num_rmn": len(rmns),
        "edss": edss,
        "debut": debut,
        "issues": issues
    }

def audit_cohort(file_pattern: str):
    matched_files = glob.glob(file_pattern)
    if not matched_files:
        print(f"❌ No se encontraron archivos para el patrón: {file_pattern}")
        return

    # Ordenar alfabéticamente
    matched_files.sort()

    print("=" * 110)
    print(f"   AUDITORÍA MATRICIAL DE LOTE (BATCH AUDITOR) - NEUROSOFT")
    print(f"   Patrón: {file_pattern} ({len(matched_files)} archivos)")
    print("=" * 110)

    results = []
    total_time_ms = 0

    for idx, fpath in enumerate(matched_files, 1):
        r = evaluate_document(fpath)
        results.append(r)
        total_time_ms += r["elapsed_ms"]

    # Imprimir tabla de resumen
    header = f"{'#':<3} | {'Archivo':<42} | {'Fecha':<10} | {'DNI':<9} | {'Dx':<18} | {'DMTs':<20} | {'RMN':<3} | {'EDSS':<4} | {'Estado'}"
    print(header)
    print("-" * 110)

    for idx, r in enumerate(results, 1):
        fname = r["file"]
        if len(fname) > 42:
            fname = fname[:39] + "..."
        
        fc = r["fecha_consulta"] or "—"
        dni = str(r["dni"]) if r["dni"] else "—"
        dx = (r["diagnostico"] or "—")[:18]
        
        # Formatear DMTs
        trats = r["tratamientos"]
        if trats:
            trat_str = ", ".join([f"{t.get('molecula', t.get('droga', '?'))} ({t.get('estado', '?')[0]})" for t in trats[:2]])
            if len(trats) > 2:
                trat_str += f" +{len(trats)-2}"
        else:
            trat_str = "—"
        if len(trat_str) > 20:
            trat_str = trat_str[:17] + "..."

        rmn_str = str(r["num_rmn"])
        edss_str = str(r["edss"]) if r["edss"] is not None else "—"
        
        icon = "✅ PASS" if r["status"] == "PASS" else ("⚠️ WARN" if r["status"] == "WARN" else "❌ FAIL")
        row = f"{idx:<3} | {fname:<42} | {fc:<10} | {dni:<9} | {dx:<18} | {trat_str:<20} | {rmn_str:<3} | {edss_str:<4} | {icon}"
        print(row)

    print("-" * 110)

    # Métricas agregadas
    total_docs = len(results)
    passed = sum(1 for r in results if r["status"] == "PASS")
    warned = sum(1 for r in results if r["status"] == "WARN")
    failed = sum(1 for r in results if r["status"] == "FAIL")

    valid_dnis = sum(1 for r in results if r["dni"] and len(str(r["dni"])) >= 7)
    valid_fechas = sum(1 for r in results if r["fecha_consulta"])
    valid_dx = sum(1 for r in results if r["cie10"] in ["G35", "G36.0", "G36"] or (r["diagnostico"] and any(k in r["diagnostico"].lower() for k in ["escler", "neuromielitis", "devic"])))
    with_trats = sum(1 for r in results if len(r["tratamientos"]) > 0)
    with_rmn = sum(1 for r in results if r["num_rmn"] > 0)

    avg_time = total_time_ms / total_docs if total_docs else 0

    print(f"\n📊 MÉTRICAS AGREGADAS DEL LOTE:")
    print(f"  * Total Documentos: {total_docs}")
    print(f"  * Tiempo Total: {total_time_ms:.1f} ms (Promedio: {avg_time:.1f} ms/doc)")
    print(f"  * Estado General: {passed} Aprobados (PASS), {warned} Advertencias (WARN), {failed} Críticos (FAIL)")
    print(f"  * Tasa de Aprobación (>83% completitud): {(passed / total_docs)*100:.1f}%")
    print(f"  * DNI Válido: {valid_dnis}/{total_docs} ({(valid_dnis / total_docs)*100:.1f}%)")
    print(f"  * Fecha Consulta Detectada: {valid_fechas}/{total_docs} ({(valid_fechas / total_docs)*100:.1f}%)")
    print(f"  * Diagnóstico G35 Detectado: {valid_dx}/{total_docs} ({(valid_dx / total_docs)*100:.1f}%)")
    print(f"  * Tratamientos Detectados: {with_trats}/{total_docs} ({(with_trats / total_docs)*100:.1f}%)")
    print(f"  * RMNs Detectadas: {with_rmn}/{total_docs} ({(with_rmn / total_docs)*100:.1f}%)")

    # Diagnóstico detallado de archivos con issues
    issues_docs = [r for r in results if r["status"] in ["WARN", "FAIL"] or len(r["issues"]) > 0]
    if issues_docs:
        print("\n🔍 DETALLE DE OBSERVACIONES Y ANOMALÍAS POR ARCHIVO:")
        for r in issues_docs:
            print(f"  [{r['file']}] ({r['status']} - Score: {r['score']:.0f}%):")
            for iss in r["issues"]:
                print(f"    - {iss}")
    print("=" * 110)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Auditoría Matricial de Lote para NeuroSoft")
    parser.add_argument("--path", type=str, default="../Historias de prueba/HistoriasVarias/*Cambre*.doc*",
                        help="Patrón glob de archivos a auditar")
    args = parser.parse_args()
    audit_cohort(args.path)
