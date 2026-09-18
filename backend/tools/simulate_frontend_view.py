import os
import sys
from datetime import datetime
from typing import Dict, Any

# Agregar backend al path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import app.services.nlp_service as nlp_service

def simulate_frontend_view(file_path: str) -> str:
    """
    Emula la renderización visual exacta de app/historias/detalle/page.tsx
    a partir del borrador emitido por el backend NLP.
    """
    res = nlp_service.process(file_path)
    b = res
    p = b.get("paciente", {})
    c = b.get("consulta", {})
    e = b.get("enfermedad", {})
    sec = b.get("secciones_texto", {})
    comp = b.get("complementarios", {})
    trats = b.get("tratamientos", [])
    
    # Calcular edad actual respecto a nacimiento
    edad = "No reportado"
    fn = p.get("fecha_nacimiento")
    if fn:
        try:
            fn_dt = datetime.strptime(fn, "%Y-%m-%d")
            now = datetime.now()
            edad = f"{now.year - fn_dt.year - ((now.month, now.day) < (fn_dt.month, fn_dt.day))} años"
        except Exception:
            pass

    # Calcular edad al inicio de síntomas
    edad_ini = "No reportado"
    fi = e.get("fecha_inicio")
    if fi and fn:
        try:
            fi_dt = datetime.strptime(fi, "%Y-%m-%d")
            fn_dt = datetime.strptime(fn, "%Y-%m-%d")
            diff = fi_dt.year - fn_dt.year - ((fi_dt.month, fi_dt.day) < (fn_dt.month, fn_dt.day))
            edad_ini = f"{diff} años"
        except Exception:
            pass

    # Formatear fecha de consulta
    fc = c.get("fecha")
    if fc:
        try:
            fc_fmt = datetime.strptime(fc, "%Y-%m-%d").strftime("%d/%m/%Y")
        except Exception:
            fc_fmt = fc
    else:
        fc_fmt = "—"

    fn_disp = "—"
    if fn:
        try:
            fn_disp = datetime.strptime(fn, "%Y-%m-%d").strftime("%d/%m/%Y")
        except Exception:
            fn_disp = fn

    lines = []
    lines.append("=" * 70)
    lines.append("      PROYECCIÓN EXACTA DEL FRONTEND (app/historias/detalle/page.tsx)")
    lines.append("=" * 70)
    lines.append("Resumen de Historia Clínica")
    lines.append(f"Paciente: {p.get('nombre', '—')}")
    lines.append(f"Fecha de Consulta: {fc_fmt}")
    lines.append("")
    lines.append("--- DATOS DEL PACIENTE ---")
    lines.append(f"Nombre: {p.get('nombre', '—')}")
    lines.append(f"DNI: {p.get('dni', '—')}")
    lines.append(f"Nacimiento: {fn_disp}")
    lines.append(f"Edad: {edad}")
    lines.append(f"Obra Social: {p.get('obra_social', '—')}")
    lines.append(f"Nro. Afiliado: {p.get('nro_afiliado', '—')}")
    lines.append("")
    lines.append("--- CUADRO CLÍNICO ---")
    lines.append("Síntomas / Enfermedad Actual:")
    lines.append(sec.get("sintomas_principales") or "—")
    lines.append("")
    
    # En el front: solo se renderiza si no es vacío
    if sec.get("antecedentes"):
        lines.append("Antecedentes Personales:")
        lines.append(sec.get("antecedentes"))
        lines.append("")
    if sec.get("antecedentes_familiares"):
        lines.append("Antecedentes Familiares:")
        lines.append(sec.get("antecedentes_familiares"))
        lines.append("")
    if sec.get("agrupacion_sindromica"):
        lines.append("Agrupación Sindrómica:")
        lines.append(sec.get("agrupacion_sindromica"))
        lines.append("")
        
    lines.append("Examen Físico:")
    lines.append(sec.get("examen_fisico") or "—")
    lines.append("")
    lines.append("--- DIAGNÓSTICO ---")
    lines.append(f"Diagnóstico Principal: {e.get('diagnostico', '—')}")
    lines.append(f"Código (CIE-10): {e.get('codigo', '—')}")
    lines.append(f"Forma Evolutiva: {e.get('forma', '—')}")
    lines.append("Categoría: Neurología")
    lines.append("")
    lines.append("--- PLAN TERAPÉUTICO ---")
    lines.append("Medicación Solicitada:")
    lines.append(f"{'Droga':<25} | {'Dosis/Frecuencia':<20} | {'Estado'}")
    lines.append("-" * 60)
    for t in trats:
        droga = t.get("molecula") or t.get("droga") or "Sin nombre"
        d = t.get("dosis") or ""
        f = t.get("frecuencia") or ""
        df = f"{d} - {f}" if (d and f) else (d or f or "—")
        st = t.get("estado", "Activo")
        lines.append(f"{droga:<25} | {df:<20} | {st}")
    lines.append("")
    lines.append("Comentario Médico:")
    lines.append(sec.get("comentario") or "—")
    lines.append("")
    lines.append("--- ÍNDICES CLAVE ---")
    lines.append(f"Grado Discapacidad (EDSS): {e.get('edss') if e.get('edss') is not None else 'No reportado'}")
    lines.append(f"Edad Inicio Síntomas: {edad_ini}")
    lines.append("")
    lines.append("--- ESTUDIOS COMPLEMENTARIOS ---")
    pl = comp.get("puncion_lumbar", {})
    lines.append(f"Punción Lumbar: {'Sí' if pl.get('realizada') else 'No'}")
    if pl.get("bandas"):
        lines.append(f"  Bandas Oligoclonales (LCR): {pl.get('bandas')}")
        
    lines.append("Resonancia Magnética:")
    for r in comp.get("rmn", []):
        r_f = r.get("fecha")
        if r_f:
            try:
                r_f = datetime.strptime(r_f, "%Y-%m-%d").strftime("%d/%m/%Y")
            except Exception:
                pass
        lines.append(f"  * {r.get('tipo_estudio', 'RMN')} ({r_f}) - Actividad: {r.get('actividad', '—')}")
        if r.get("regiones"):
            lines.append(f"    Regiones: {', '.join(r.get('regiones'))}")
            
    lines.append("Laboratorios:")
    for l in comp.get("laboratorios", []):
        lines.append(f"  * {l.get('estudio')} ({l.get('fecha', '—')})")
        
    lines.append("=" * 70)
    return "\n".join(lines)

if __name__ == "__main__":
    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        path = "../Historias de prueba/HistoriasVarias/Cambre, Gabriela -Solicitud Inmunomas.doc"
    print(simulate_frontend_view(path))
