"""
Generador de dataset sintético de demostración para NeuroSoft / NeuroDatAR.
Crea datos 100% ficticios con evolución longitudinal (2021-2026) en:
  - backend/data_demo/pacientes/
  - backend/data_demo/historias/
  - backend/uploads_demo/      (archivos .docx sintéticos vinculados a cada historia)
  - backend/demo_docs/         (3 archivos .docx nuevos listos para importar en vivo)

NO modifica backend/data ni backend/uploads reales.
"""

import hashlib
import json
import os
import shutil
from datetime import datetime
from typing import Any, Dict, List

from docx import Document

BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DEMO_DIR = os.path.join(BACKEND_ROOT, "data_demo")
UPLOADS_DEMO_DIR = os.path.join(BACKEND_ROOT, "uploads_demo")
DEMO_DOCS_DIR = os.path.join(BACKEND_ROOT, "demo_docs")


def build_dedup_key(borrador: Dict[str, Any]) -> str:
    paciente = borrador.get("paciente", {}) or {}
    consulta = borrador.get("consulta", {}) or {}
    enf = borrador.get("enfermedad", {}) or {}

    dni = (paciente.get("dni") or "").strip()
    fecha_consulta = (consulta.get("fecha") or "").strip()
    dx = (enf.get("diagnostico") or "").strip().lower()

    texto = (borrador.get("texto_original") or "").strip().lower()
    h = hashlib.sha256(texto.encode("utf-8")).hexdigest()[:10] if texto else "vac"

    if dni and fecha_consulta:
        return f"DNI:{dni}|F:{fecha_consulta}|H:{h}"
    return f"F:{fecha_consulta}|DX:{dx}|H:{h}"


def _format_fecha_latam(iso_date: str) -> str:
    parts = iso_date.split("-")
    if len(parts) == 3:
        return f"{parts[2]}/{parts[1]}/{parts[0]}"
    return iso_date


def _crear_docx(filepath: str, titulo: str, lineas: List[str]) -> None:
    doc = Document()
    doc.add_heading(titulo, level=1)
    for linea in lineas:
        doc.add_paragraph(linea)
    doc.save(filepath)


def _construir_texto_historia(pac: Dict[str, Any], visita: Dict[str, Any]) -> str:
    trats_txt = ", ".join(
        f"{t['molecula']} {t.get('dosis', '')} ({t.get('frecuencia', '')}) - {t.get('estado', 'Activo')}".strip()
        for t in visita["tratamientos"]
    )
    rmn_txt = ""
    if visita.get("rmn"):
        partes_rmn = []
        for r in visita["rmn"]:
            partes_rmn.append(
                f"{r['tipo_estudio']} ({_format_fecha_latam(r['fecha'])}): {r['hallazgos']} "
                f"[Actividad: {r['actividad']}, Gd: {r['gd']}]"
            )
        rmn_txt = " | ".join(partes_rmn)

    lineas = [
        f"Fecha de consulta: {_format_fecha_latam(visita['fecha'])}",
        f"Paciente: {pac['nombre']}",
        f"DNI: {pac['dni']}",
        f"Fecha de nacimiento: {_format_fecha_latam(pac['fecha_nacimiento'])}",
        f"Sexo: {'Femenino' if pac['sexo'] == 'F' else 'Masculino'}",
        f"Obra Social: {pac['obra_social']} - Nro Afiliado: {pac['nro_afiliado']}",
        f"Médico tratante: {visita.get('medico', 'Dr. Alejandro Méndez (Demo)')}",
        "",
        f"Diagnóstico: {visita['diagnostico']} (CIE-10: {visita['codigo']}) - Forma evolutiva: {visita['forma']}",
        f"Fecha inicio de síntomas: {_format_fecha_latam(pac['fecha_inicio'])}",
        f"EDSS: {visita['edss']}",
        "",
        f"Síntomas principales / Evolución: {visita['evolucion']}",
        f"Examen físico neurológico: {visita['examen_fisico']}",
        f"Tratamiento actual: {trats_txt}",
        f"Estudios complementarios: {rmn_txt or 'Sin RMN nueva en esta consulta.'}",
        f"Comentario médico: {visita['comentario']}",
    ]
    return "\n".join(lineas)


PACIENTES_DEMO: List[Dict[str, Any]] = [
    {
        "dni": "90112233",
        "nombre": "Gómez, María Laura",
        "fecha_nacimiento": "1992-04-18",
        "sexo": "F",
        "obra_social": "OSDE",
        "nro_afiliado": "61044821902",
        "fecha_inicio": "2021-09-10",
        "observaciones": "Paciente ficticia de demostración — EM RR con escalamiento exitoso a Ocrelizumab (NEDA-3).",
        "lcr": {"realizada": True, "bandas": "Positivas"},
        "visitas": [
            {
                "fecha": "2022-03-15",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.5,
                "estado": "validada",
                "criticidad": "medio",
                "sintomas": "Episodio previo de parestesias en miembro superior derecho con recuperación completa.",
                "evolucion": "Control inicial post diagnóstico. Sin recaídas en los últimos 4 meses. Inicia tratamiento modificador de la enfermedad.",
                "examen_fisico": "Pares craneales conservados. Fuerza 5/5 en 4 miembros. Reflejos vivos simétricos. Marcha estable. EDSS 1.5.",
                "comentario": "Se indica inicio de Interferón Beta-1a 44 mcg subcutáneo 3 veces por semana y suplementación con Vitamina D.",
                "tratamientos": [
                    {"droga": "Rebif", "molecula": "Interferón Beta-1a", "dosis": "44 mcg", "frecuencia": "3 veces/semana SC", "estado": "Activo", "tolerancia": True},
                    {"droga": "Vitamina D3", "molecula": "Vitamina D", "dosis": "100000 UI", "frecuencia": "Mensual", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro y Médula Cervical",
                        "fecha": "2022-02-20",
                        "hallazgos": "Múltiples lesiones hiperintensas periventriculares y yuxtacorticales típicas de desmielinización. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular", "Yuxtacortical"],
                    }
                ],
            },
            {
                "fecha": "2023-05-10",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 2.5,
                "estado": "validada",
                "criticidad": "alto",
                "sintomas": "Presentó brote de neuritis óptica izquierda con disminución de agudeza visual y dolor ocular.",
                "evolucion": "Presentó brote clínico en abril 2023 tratado con metilprednisolona EV 1g/día por 5 días con recuperación parcial. Falla terapéutica a interferón.",
                "examen_fisico": "Disminución leve de agudeza visual OI (8/10), DPAR leve. Fuerza conservada. EDSS 2.5.",
                "comentario": "Se decide suspensión de Interferón Beta-1a por falla terapéutica y escalamiento a Ocrelizumab de alta eficacia.",
                "tratamientos": [
                    {"droga": "Rebif", "molecula": "Interferón Beta-1a", "dosis": "44 mcg", "frecuencia": "3 veces/semana", "estado": "Suspendido", "tolerancia": True, "motivo_suspension": "Falla terapéutica (brote y actividad RMN)"},
                    {"droga": "Ocrevus", "molecula": "Ocrelizumab", "dosis": "600 mg", "frecuencia": "Semestral EV", "estado": "Activo", "tolerancia": True},
                    {"droga": "Vitamina D3", "molecula": "Vitamina D", "dosis": "100000 UI", "frecuencia": "Mensual", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro con Gadolinio",
                        "fecha": "2023-04-28",
                        "hallazgos": "Dos nuevas lesiones en T2/FLAIR periventriculares, una de ellas captante de contraste. Sin atrofia.",
                        "actividad": "Activa",
                        "gd": "Captante",
                        "regiones": ["Periventricular", "Nervio óptico"],
                    }
                ],
            },
            {
                "fecha": "2024-06-18",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.5,
                "estado": "validada",
                "criticidad": "bajo",
                "sintomas": "Asintomática. Recuperación completa de agudeza visual.",
                "evolucion": "Excelente evolución clínica bajo Ocrelizumab. Libre de recaídas durante el último año. Buena tolerancia a infusiones.",
                "examen_fisico": "Agudeza visual 10/10 bilateral. Fuerza y sensibilidad normales. EDSS 1.5.",
                "comentario": "Continúa con Ocrelizumab semestral. Sin efectos adversos.",
                "tratamientos": [
                    {"droga": "Ocrevus", "molecula": "Ocrelizumab", "dosis": "600 mg", "frecuencia": "Semestral EV", "estado": "Activo", "tolerancia": True},
                    {"droga": "Vitamina D3", "molecula": "Vitamina D", "dosis": "100000 UI", "frecuencia": "Mensual", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro con Gadolinio",
                        "fecha": "2024-05-25",
                        "hallazgos": "Estabilidad lesional respecto a estudio previo. Sin nuevas lesiones T2 ni realce con gadolinio. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
            {
                "fecha": "2025-11-12",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.5,
                "estado": "validada",
                "criticidad": "bajo",
                "sintomas": "Sin síntomas neurológicos nuevos.",
                "evolucion": "Paciente estable, libre de recaídas y sin progresión de discapacidad (NEDA-3). Excelente tolerancia.",
                "examen_fisico": "Examen neurológico sin cambios respecto a control anterior. EDSS 1.5.",
                "comentario": "Mantiene Ocrelizumab 600 mg cada 6 meses y laboratorio de control normal.",
                "tratamientos": [
                    {"droga": "Ocrevus", "molecula": "Ocrelizumab", "dosis": "600 mg", "frecuencia": "Semestral EV", "estado": "Activo", "tolerancia": True},
                    {"droga": "Vitamina D3", "molecula": "Vitamina D", "dosis": "100000 UI", "frecuencia": "Mensual", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro y Médula Cervical",
                        "fecha": "2025-10-20",
                        "hallazgos": "Sin nuevas lesiones desmielinizantes ni captación de gadolinio. Sin atrofia cerebral.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
        ],
    },
    {
        "dni": "90223344",
        "nombre": "Fernández, Carlos Alberto",
        "fecha_nacimiento": "1979-08-05",
        "sexo": "M",
        "obra_social": "IOMA",
        "nro_afiliado": "220987123400",
        "fecha_inicio": "2016-06-01",
        "observaciones": "Paciente ficticio — Transición a EM Secundaria Progresiva (SP) con progresión EDSS hasta 6.5.",
        "lcr": {"realizada": True, "bandas": "Positivas"},
        "visitas": [
            {
                "fecha": "2021-10-14",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 3.5,
                "estado": "validada",
                "criticidad": "medio",
                "sintomas": "Fatiga moderada y leve debilidad en miembro inferior derecho al caminar más de 500 metros.",
                "evolucion": "Sin recaídas recientes, pero refiere empeoramiento lento de la marcha en los últimos meses.",
                "examen_fisico": "Paraparesia leve a predominio derecho (4+/5), hiperreflexia rotuliana bilateral. EDSS 3.5.",
                "comentario": "Continúa Fingolimod 0.5 mg/día, se suma kinesiología motora.",
                "tratamientos": [
                    {"droga": "Gilenya", "molecula": "Fingolimod", "dosis": "0.5 mg", "frecuencia": "Diaria VO", "estado": "Activo", "tolerancia": True},
                    {"droga": "Kinesiología", "molecula": "Kinesiología", "dosis": "2 sesiones", "frecuencia": "Semanal", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro y Médula",
                        "fecha": "2021-09-20",
                        "hallazgos": "Alta carga lesional T2 periventricular y medular dorsal. Leve atrofia cortical.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular", "Médula dorsal"],
                    }
                ],
            },
            {
                "fecha": "2023-03-22",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "SP",
                "edss": 4.5,
                "estado": "validada",
                "criticidad": "alto",
                "sintomas": "Mayor espasticidad en miembros inferiores y reducción de distancia de marcha sin descanso.",
                "evolucion": "Progresión insidiosa independiente de brotes compatible con forma secundaria progresiva (EM SP).",
                "examen_fisico": "Marcha paraparética espástica, camina 300 metros sin apoyo. Clonus aquíleo bilateral. EDSS 4.5.",
                "comentario": "Se suspende Fingolimod por progresión sostenida y se rota a Siponimod. Se agrega Baclofeno para espasticidad.",
                "tratamientos": [
                    {"droga": "Gilenya", "molecula": "Fingolimod", "dosis": "0.5 mg", "frecuencia": "Diaria", "estado": "Suspendido", "tolerancia": True, "motivo_suspension": "Progresión a forma secundaria progresiva"},
                    {"droga": "Mayzent", "molecula": "Siponimod", "dosis": "2 mg", "frecuencia": "Diaria VO", "estado": "Activo", "tolerancia": True},
                    {"droga": "Baclofeno", "molecula": "Baclofeno", "dosis": "10 mg", "frecuencia": "Cada 12 horas", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro con Gadolinio",
                        "fecha": "2023-02-15",
                        "hallazgos": "Aumento discreto de lesión periventricular crónica con signos de atrofia cerebral moderada.",
                        "actividad": "Activa",
                        "gd": "No captante",
                        "regiones": ["Periventricular", "Infratentorial"],
                    }
                ],
            },
            {
                "fecha": "2024-09-19",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "SP",
                "edss": 6.0,
                "estado": "validada",
                "criticidad": "alto",
                "sintomas": "Requiere bastón unilateral para desplazamientos mayores a 100 metros.",
                "evolucion": "Progresión de discapacidad motora sin brotes agudos. Buena tolerancia a Siponimod.",
                "examen_fisico": "Paraparesia espástica 4/5 bilateral, marcha con apoyo unilateral constante. EDSS 6.0.",
                "comentario": "Continúa Siponimod 2 mg/día, Baclofeno y rehabilitación intensiva.",
                "tratamientos": [
                    {"droga": "Mayzent", "molecula": "Siponimod", "dosis": "2 mg", "frecuencia": "Diaria VO", "estado": "Activo", "tolerancia": True},
                    {"droga": "Baclofeno", "molecula": "Baclofeno", "dosis": "10 mg", "frecuencia": "Cada 8 horas", "estado": "Activo", "tolerancia": True},
                    {"droga": "Fampridina", "molecula": "Fampridina", "dosis": "10 mg", "frecuencia": "Cada 12 horas", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro",
                        "fecha": "2024-08-29",
                        "hallazgos": "Sin nuevas lesiones captantes. Persiste atrofia cortical difusa.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
            {
                "fecha": "2026-04-08",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "SP",
                "edss": 6.5,
                "estado": "validada",
                "criticidad": "critico",
                "sintomas": "Requiere apoyo bilateral (andador/muletas) para marcha domiciliaria y exterior.",
                "evolucion": "Nueva progresión funcional de EDSS 6.0 a 6.5 en los últimos 18 meses sin brotes sobreañadidos.",
                "examen_fisico": "Paraparesia espástica 3+/5, hiperreflexia, Babinski bilateral. Requiere apoyo bilateral constante. EDSS 6.5.",
                "comentario": "Se optimiza rehabilitación neurokinésica y tratamiento sintomático. Mantiene Siponimod.",
                "tratamientos": [
                    {"droga": "Mayzent", "molecula": "Siponimod", "dosis": "2 mg", "frecuencia": "Diaria VO", "estado": "Activo", "tolerancia": True},
                    {"droga": "Baclofeno", "molecula": "Baclofeno", "dosis": "20 mg", "frecuencia": "Cada 12 horas", "estado": "Activo", "tolerancia": True},
                    {"droga": "Kinesiología", "molecula": "Kinesiología", "dosis": "3 sesiones", "frecuencia": "Semanal", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro y Médula Cervical",
                        "fecha": "2026-03-10",
                        "hallazgos": "Sin lesiones captantes de gadolinio. Signos involutivos y atrofia cerebral progresiva.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular", "Médula cervical"],
                    }
                ],
            },
        ],
    },
    {
        "dni": "90334455",
        "nombre": "Martínez, Sofía Belén",
        "fecha_nacimiento": "1997-11-22",
        "sexo": "F",
        "obra_social": "Swiss Medical",
        "nro_afiliado": "80005129384",
        "fecha_inicio": "2022-11-05",
        "observaciones": "Paciente ficticia — EM RR joven, excelente respuesta a Dimetilfumarato (NEDA-3).",
        "lcr": {"realizada": True, "bandas": "Positivas"},
        "visitas": [
            {
                "fecha": "2023-02-14",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.0,
                "estado": "validada",
                "criticidad": "bajo",
                "sintomas": "Antecedente de hipoestesia en hemicara izquierda resuelta.",
                "evolucion": "Diagnóstico reciente por criterios de McDonald 2017. Libre de recaídas desde el debut.",
                "examen_fisico": "Examen neurológico prácticamente normal, leve hiperreflexia asimétrica. EDSS 1.0.",
                "comentario": "Inicia Dimetilfumarato 240 mg cada 12 horas con titulación progresiva.",
                "tratamientos": [
                    {"droga": "Tecfidera", "molecula": "Dimetilfumarato", "dosis": "240 mg", "frecuencia": "Cada 12 horas VO", "estado": "Activo", "tolerancia": True},
                    {"droga": "Vitamina D3", "molecula": "Vitamina D", "dosis": "100000 UI", "frecuencia": "Mensual", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro con Contraste",
                        "fecha": "2023-01-18",
                        "hallazgos": "Cuatro lesiones ovaladas periventriculares y una yuxtacortical. Sin realce ni atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular", "Yuxtacortical"],
                    }
                ],
            },
            {
                "fecha": "2024-04-25",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.0,
                "estado": "validada",
                "criticidad": "bajo",
                "sintomas": "Sin síntomas neurológicos. Leve flushing transitorio al inicio ya resuelto.",
                "evolucion": "Muy buena adherencia y tolerancia. Sin nuevos brotes. Hemograma con linfocitos en rango normal.",
                "examen_fisico": "Sin déficit motor ni sensitivo. EDSS 1.0.",
                "comentario": "Continúa Dimetilfumarato 240 mg c/12h.",
                "tratamientos": [
                    {"droga": "Tecfidera", "molecula": "Dimetilfumarato", "dosis": "240 mg", "frecuencia": "Cada 12 horas VO", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro",
                        "fecha": "2024-03-30",
                        "hallazgos": "Sin lesiones nuevas ni actividad inflamatoria. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
            {
                "fecha": "2026-02-19",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.0,
                "estado": "validada",
                "criticidad": "bajo",
                "sintomas": "Asintomática, actividad laboral y deportiva plena.",
                "evolucion": "Estabilidad clínica y radiológica sostenida por 3 años (NEDA-3). Sin recaídas.",
                "examen_fisico": "Examen neurológico conservado. EDSS 1.0.",
                "comentario": "Mantiene esquema terapéutico actual con excelente tolerancia.",
                "tratamientos": [
                    {"droga": "Tecfidera", "molecula": "Dimetilfumarato", "dosis": "240 mg", "frecuencia": "Cada 12 horas VO", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro con Gadolinio",
                        "fecha": "2026-01-24",
                        "hallazgos": "Sin cambios respecto a control 2024. Sin captación de gadolinio ni atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
        ],
    },
    {
        "dni": "90445566",
        "nombre": "Rodríguez, Julián Ignacio",
        "fecha_nacimiento": "1987-02-11",
        "sexo": "M",
        "obra_social": "Galeno",
        "nro_afiliado": "45019283741",
        "fecha_inicio": "2021-03-14",
        "observaciones": "Paciente ficticio — Intolerancia + brote bajo Teriflunomida, escalado a Natalizumab.",
        "lcr": {"realizada": True, "bandas": "Positivas"},
        "visitas": [
            {
                "fecha": "2022-05-09",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 2.0,
                "estado": "validada",
                "criticidad": "medio",
                "sintomas": "Parestesias leves en manos y fatiga vespertina.",
                "evolucion": "En tratamiento con Teriflunomida desde hace 8 meses. Sin recaídas clínicas.",
                "examen_fisico": "Hipoestesia distal leve en dedos de ambas manos. Fuerza 5/5. EDSS 2.0.",
                "comentario": "Continúa Teriflunomida 14 mg/día. Se solicita hepatograma de control.",
                "tratamientos": [
                    {"droga": "Aubagio", "molecula": "Teriflunomida", "dosis": "14 mg", "frecuencia": "Diaria VO", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro y Médula Cervical",
                        "fecha": "2022-04-12",
                        "hallazgos": "Lesiones periventriculares y una lesión cervical C3 sin realce. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular", "Médula cervical"],
                    }
                ],
            },
            {
                "fecha": "2023-11-28",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 3.0,
                "estado": "validada",
                "criticidad": "alto",
                "sintomas": "Presentó brote de mielitis cervical con signo de Lhermitte y debilidad en brazo izquierdo.",
                "evolucion": "Presentó recaída medular aguda y elevación de transaminasas con intolerancia digestiva a Teriflunomida.",
                "examen_fisico": "Paresia leve MSI (4+/5), signo de Lhermitte positivo, hipoestesia en banda C5-C6. EDSS 3.0.",
                "comentario": "Se suspende Teriflunomida por intolerancia y falla terapéutica. Serología virus JC negativa: inicia Natalizumab 300 mg mensual.",
                "tratamientos": [
                    {"droga": "Aubagio", "molecula": "Teriflunomida", "dosis": "14 mg", "frecuencia": "Diaria VO", "estado": "Suspendido", "tolerancia": False, "motivo_suspension": "Intolerancia y falla terapéutica"},
                    {"droga": "Tysabri", "molecula": "Natalizumab", "dosis": "300 mg", "frecuencia": "Cada 4 semanas EV", "estado": "Activo", "tolerancia": True},
                    {"droga": "Pregabalina", "molecula": "Pregabalina", "dosis": "75 mg", "frecuencia": "Nocturna", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Médula Cervical con Gadolinio",
                        "fecha": "2023-11-15",
                        "hallazgos": "Nueva lesión intramedular C5 con realce anular tras gadolinio. Sin atrofia.",
                        "actividad": "Activa",
                        "gd": "Captante",
                        "regiones": ["Médula cervical"],
                    }
                ],
            },
            {
                "fecha": "2025-02-20",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 2.0,
                "estado": "validada",
                "criticidad": "medio",
                "sintomas": "Mejoría notable de la fuerza y desaparición del signo de Lhermitte.",
                "evolucion": "Libre de recaídas tras 14 infusiones de Natalizumab. Control serológico JCV negativo.",
                "examen_fisico": "Fuerza 5/5 en 4 miembros. Discreta hipoestesia residual en mano izquierda. EDSS 2.0.",
                "comentario": "Mantiene Natalizumab con esquema extendido cada 6 semanas y monitoreo JCV semestral.",
                "tratamientos": [
                    {"droga": "Tysabri", "molecula": "Natalizumab", "dosis": "300 mg", "frecuencia": "Cada 6 semanas EV", "estado": "Activo", "tolerancia": True},
                    {"droga": "Pregabalina", "molecula": "Pregabalina", "dosis": "75 mg", "frecuencia": "Nocturna", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro y Médula Cervical",
                        "fecha": "2025-01-30",
                        "hallazgos": "Resolución del realce cervical. Sin nuevas lesiones T2 ni captación. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Médula cervical"],
                    }
                ],
            },
            {
                "fecha": "2026-06-11",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 2.0,
                "estado": "validada",
                "criticidad": "bajo",
                "sintomas": "Estable, sin síntomas nuevos.",
                "evolucion": "Sin brotes clínicos ni actividad en neuroimagen. Buena tolerancia a Natalizumab.",
                "examen_fisico": "Estable sin cambios. EDSS 2.0.",
                "comentario": "Continúa Natalizumab 300 mg c/6 semanas. Próximo control JCV en 6 meses.",
                "tratamientos": [
                    {"droga": "Tysabri", "molecula": "Natalizumab", "dosis": "300 mg", "frecuencia": "Cada 6 semanas EV", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro",
                        "fecha": "2026-05-18",
                        "hallazgos": "Estable, sin nuevas lesiones ni captación de contraste. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
        ],
    },
    {
        "dni": "90556677",
        "nombre": "Sánchez, Valeria Andrea",
        "fecha_nacimiento": "1995-07-03",
        "sexo": "F",
        "obra_social": "OSDE",
        "nro_afiliado": "61099384711",
        "fecha_inicio": "2022-04-20",
        "observaciones": "Paciente ficticia — Actividad reciente bajo Fingolimod (dispara alerta clínica en Dashboard).",
        "lcr": {"realizada": True, "bandas": "Positivas"},
        "visitas": [
            {
                "fecha": "2023-03-10",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.5,
                "estado": "validada",
                "criticidad": "medio",
                "sintomas": "Episodio previo de vértigo y diplopía leve resueltos.",
                "evolucion": "Inicio de Fingolimod 0.5 mg/día tras primera dosis monitoreada sin bradicardia sintomática.",
                "examen_fisico": "Oculomotilidad conservada, leve nistagmo agotable a la mirada extrema. EDSS 1.5.",
                "comentario": "Se refuerza consejería anticonceptiva por riesgo gestacional de Fingolimod.",
                "tratamientos": [
                    {"droga": "Gilenya", "molecula": "Fingolimod", "dosis": "0.5 mg", "frecuencia": "Diaria VO", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro",
                        "fecha": "2023-02-10",
                        "hallazgos": "Lesiones periventriculares e infratentorial en pedúnculo cerebeloso. Sin realce.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular", "Infratentorial"],
                    }
                ],
            },
            {
                "fecha": "2024-08-14",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.5,
                "estado": "validada",
                "criticidad": "bajo",
                "sintomas": "Asintomática.",
                "evolucion": "Libre de recaídas en el último año. Linfocitos 0.65 x10^9/L. OCT macular normal.",
                "examen_fisico": "Sin déficits nuevos. EDSS 1.5.",
                "comentario": "Continúa Fingolimod 0.5 mg/día.",
                "tratamientos": [
                    {"droga": "Gilenya", "molecula": "Fingolimod", "dosis": "0.5 mg", "frecuencia": "Diaria VO", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro",
                        "fecha": "2024-07-20",
                        "hallazgos": "Estabilidad lesional sin nuevas lesiones ni captación de gadolinio.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
            {
                "fecha": "2026-07-02",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 2.5,
                "estado": "validada",
                "criticidad": "alto",
                "sintomas": "Presentó nuevo brote sensitivo-motor en hemicuerpo derecho con inestabilidad leve.",
                "evolucion": "Presentó brote clínico reciente y actividad radiológica bajo Fingolimod. Progresión EDSS de 1.5 a 2.5.",
                "examen_fisico": "Hipoestesia en hemicuerpo derecho, discreta dismetría MSD, Romberg sensibilizado positivo. EDSS 2.5.",
                "comentario": "Se indica pulso de corticoides EV y se gestiona autorización para switch terapéutico a Ofatumumab.",
                "tratamientos": [
                    {"droga": "Gilenya", "molecula": "Fingolimod", "dosis": "0.5 mg", "frecuencia": "Diaria VO", "estado": "Activo", "tolerancia": True},
                    {"droga": "Vitamina D3", "molecula": "Vitamina D", "dosis": "100000 UI", "frecuencia": "Mensual", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro con Gadolinio",
                        "fecha": "2026-06-20",
                        "hallazgos": "Tres nuevas lesiones hiperintensas T2 supratentoriales, dos con realce nodular tras gadolinio.",
                        "actividad": "Activa",
                        "gd": "Captante",
                        "regiones": ["Periventricular", "Yuxtacortical"],
                    }
                ],
            },
        ],
    },
    {
        "dni": "90667788",
        "nombre": "López, Ricardo Daniel",
        "fecha_nacimiento": "1971-05-30",
        "sexo": "M",
        "obra_social": "PAMI",
        "nro_afiliado": "150449281702",
        "fecha_inicio": "2019-10-01",
        "observaciones": "Paciente ficticio — Forma Primaria Progresiva (EM PP) en tratamiento con Ocrelizumab.",
        "lcr": {"realizada": True, "bandas": "Positivas"},
        "visitas": [
            {
                "fecha": "2022-08-04",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "PP",
                "edss": 4.0,
                "estado": "validada",
                "criticidad": "medio",
                "sintomas": "Debilidad progresiva en miembros inferiores de 3 años de evolución sin episodios agudos.",
                "evolucion": "Diagnóstico confirmado de Esclerosis Múltiple Primaria Progresiva. Sin brotes.",
                "examen_fisico": "Paraparesia espástica leve-moderada, marcha autónoma hasta 500 m. EDSS 4.0.",
                "comentario": "Inicia Ocrelizumab 600 mg cada 6 meses y kinesiología motora.",
                "tratamientos": [
                    {"droga": "Ocrevus", "molecula": "Ocrelizumab", "dosis": "600 mg", "frecuencia": "Semestral EV", "estado": "Activo", "tolerancia": True},
                    {"droga": "Kinesiología", "molecula": "Kinesiología", "dosis": "2 sesiones", "frecuencia": "Semanal", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro y Médula Dorsal",
                        "fecha": "2022-07-10",
                        "hallazgos": "Múltiples lesiones crónicas medulares dorsales y periventriculares con signos de atrofia leve.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Médula dorsal", "Periventricular"],
                    }
                ],
            },
            {
                "fecha": "2024-03-14",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "PP",
                "edss": 4.5,
                "estado": "validada",
                "criticidad": "medio",
                "sintomas": "Rigidez matinal en piernas, logra caminar 300 m sin bastón.",
                "evolucion": "Progresión lenta bajo Ocrelizumab. Sin brotes. Buena tolerancia a infusiones.",
                "examen_fisico": "Espasticidad grado 2 de Ashworth en MMII. EDSS 4.5.",
                "comentario": "Se agrega Fampridina 10 mg cada 12 horas para optimizar velocidad de marcha.",
                "tratamientos": [
                    {"droga": "Ocrevus", "molecula": "Ocrelizumab", "dosis": "600 mg", "frecuencia": "Semestral EV", "estado": "Activo", "tolerancia": True},
                    {"droga": "Fampridina", "molecula": "Fampridina", "dosis": "10 mg", "frecuencia": "Cada 12 horas VO", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro",
                        "fecha": "2024-02-20",
                        "hallazgos": "Sin nuevas lesiones focales. Atrofia cortical leve sin progresión marcada.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
            {
                "fecha": "2026-01-29",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "PP",
                "edss": 5.0,
                "estado": "validada",
                "criticidad": "medio",
                "sintomas": "Marcha estable con Fampridina alrededor de 200 metros sin apoyo.",
                "evolucion": "Estabilización relativa del ritmo de progresión. Sin brotes ni lesiones captantes.",
                "examen_fisico": "Paraparesia espástica 4/5, reflejos vivos. EDSS 5.0.",
                "comentario": "Continúa Ocrelizumab semestral, Fampridina y Vitamina D.",
                "tratamientos": [
                    {"droga": "Ocrevus", "molecula": "Ocrelizumab", "dosis": "600 mg", "frecuencia": "Semestral EV", "estado": "Activo", "tolerancia": True},
                    {"droga": "Fampridina", "molecula": "Fampridina", "dosis": "10 mg", "frecuencia": "Cada 12 horas VO", "estado": "Activo", "tolerancia": True},
                    {"droga": "Vitamina D3", "molecula": "Vitamina D", "dosis": "100000 UI", "frecuencia": "Mensual", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro y Médula",
                        "fecha": "2025-12-18",
                        "hallazgos": "Sin lesiones captantes. Persiste atrofia cortical leve estable.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Médula dorsal", "Periventricular"],
                    }
                ],
            },
        ],
    },
    {
        "dni": "90778899",
        "nombre": "Díaz, Lucía Florencia",
        "fecha_nacimiento": "2000-01-27",
        "sexo": "F",
        "obra_social": "Medifé",
        "nro_afiliado": "33018472901",
        "fecha_inicio": "2024-01-12",
        "observaciones": "Paciente ficticia — Debut CIS convertido a EM RR, tratada con Cladribina (NEDA-3).",
        "lcr": {"realizada": True, "bandas": "Positivas"},
        "visitas": [
            {
                "fecha": "2024-02-22",
                "diagnostico": "Síndrome Clínico Aislado",
                "codigo": "G35",
                "forma": "CIS",
                "edss": 1.5,
                "estado": "validada",
                "criticidad": "medio",
                "sintomas": "Neuritis óptica derecha leve en enero 2024 con recuperación casi total tras corticoides.",
                "evolucion": "Primer episodio desmielinizante con BOC positivas en LCR.",
                "examen_fisico": "Agudeza visual OD 9/10, OI 10/10. Resto del examen normal. EDSS 1.5.",
                "comentario": "Se solicitan serologías pre-tratamiento para evaluar inicio de Cladribina.",
                "tratamientos": [
                    {"droga": "Vitamina D3", "molecula": "Vitamina D", "dosis": "100000 UI", "frecuencia": "Mensual", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro con Gadolinio",
                        "fecha": "2024-01-25",
                        "hallazgos": "Tres lesiones periventriculares y una lesión yuxtacortical. Sin atrofia.",
                        "actividad": "Activa",
                        "gd": "Captante",
                        "regiones": ["Periventricular", "Yuxtacortical"],
                    }
                ],
            },
            {
                "fecha": "2025-03-11",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.0,
                "estado": "validada",
                "criticidad": "bajo",
                "sintomas": "Asintomática tras completar ciclo Año 1 de Cladribina.",
                "evolucion": "Completó primer año de Cladribina con excelente tolerancia. Libre de recaídas.",
                "examen_fisico": "Agudeza visual 10/10 bilateral. Sin déficits motores ni sensitivos. EDSS 1.0.",
                "comentario": "Inicia ciclo Año 2 de Cladribina con linfocitos > 800/mm3.",
                "tratamientos": [
                    {"droga": "Mavenclad", "molecula": "Cladribina", "dosis": "10 mg", "frecuencia": "Ciclo anual VO", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro",
                        "fecha": "2025-02-14",
                        "hallazgos": "Sin nuevas lesiones ni realce con gadolinio. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
            {
                "fecha": "2026-05-07",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 0.5,
                "estado": "validada",
                "criticidad": "bajo",
                "sintomas": "Sin síntomas neurológicos. Vida cotidiana sin limitaciones.",
                "evolucion": "Libre de recaídas y sin actividad radiológica tras completar ambos ciclos de Cladribina (NEDA-3).",
                "examen_fisico": "Examen neurológico completamente normal salvo leve asimetría refleja. EDSS 0.5.",
                "comentario": "Seguimiento clínico y RMN anual en fase libre de drogas post reconstitución inmune.",
                "tratamientos": [
                    {"droga": "Mavenclad", "molecula": "Cladribina", "dosis": "10 mg", "frecuencia": "Post-ciclo Año 2", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro con Gadolinio",
                        "fecha": "2026-04-12",
                        "hallazgos": "Estabilidad completa, sin lesiones nuevas ni captación de contraste. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
        ],
    },
    {
        "dni": "90889900",
        "nombre": "Torres, Martín Ezequiel",
        "fecha_nacimiento": "1984-09-16",
        "sexo": "M",
        "obra_social": "Accord Salud",
        "nro_afiliado": "54081239910",
        "fecha_inicio": "2020-07-15",
        "observaciones": "Paciente ficticio — Múltiples switches de DMT (Glatiramer → Dimetilfumarato → Rituximab).",
        "lcr": {"realizada": True, "bandas": "Negativas"},
        "visitas": [
            {
                "fecha": "2022-04-06",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 2.0,
                "estado": "validada",
                "criticidad": "medio",
                "sintomas": "Lipoatrofia y reacciones locales dolorosas en sitios de inyección.",
                "evolucion": "Sin brotes en el último año, pero marcada intolerancia local al Acetato de Glatiramer.",
                "examen_fisico": "Leve hiperreflexia en MMII, sensibilidad vibratoria disminuida distal. EDSS 2.0.",
                "comentario": "Se rota de Acetato de Glatiramer a Dimetilfumarato por intolerancia cutánea.",
                "tratamientos": [
                    {"droga": "Copaxone", "molecula": "Acetato de Glatiramer", "dosis": "40 mg", "frecuencia": "3 veces/semana SC", "estado": "Suspendido", "tolerancia": False, "motivo_suspension": "Intolerancia local en sitios de aplicación"},
                    {"droga": "Tecfidera", "molecula": "Dimetilfumarato", "dosis": "240 mg", "frecuencia": "Cada 12 horas VO", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro",
                        "fecha": "2022-03-10",
                        "hallazgos": "Lesiones supratentoriales estables sin realce. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
            {
                "fecha": "2024-02-15",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 2.5,
                "estado": "validada",
                "criticidad": "alto",
                "sintomas": "Hormigueo persistente en ambos pies y fatiga incrementada.",
                "evolucion": "Actividad radiológica silenciosa en RMN de control bajo Dimetilfumarato.",
                "examen_fisico": "Hipoestesia en calcetín bilateral, marcha estable. EDSS 2.5.",
                "comentario": "Se escala a Rituximab 1000 mg EV cada 6 meses por actividad radiológica. Se agrega Pregabalina.",
                "tratamientos": [
                    {"droga": "Tecfidera", "molecula": "Dimetilfumarato", "dosis": "240 mg", "frecuencia": "Cada 12 horas", "estado": "Suspendido", "tolerancia": True, "motivo_suspension": "Actividad en RMN"},
                    {"droga": "Mabthera", "molecula": "Rituximab", "dosis": "1000 mg", "frecuencia": "Semestral EV", "estado": "Activo", "tolerancia": True},
                    {"droga": "Pregabalina", "molecula": "Pregabalina", "dosis": "75 mg", "frecuencia": "Cada 12 horas", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro con Gadolinio",
                        "fecha": "2024-01-28",
                        "hallazgos": "Dos nuevas lesiones T2 periventriculares, una captante de contraste. Sin atrofia.",
                        "actividad": "Activa",
                        "gd": "Captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
            {
                "fecha": "2026-03-19",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 2.0,
                "estado": "validada",
                "criticidad": "bajo",
                "sintomas": "Mejoría del dolor neuropático distal.",
                "evolucion": "Libre de recaídas desde el cambio a Rituximab. Buena tolerancia.",
                "examen_fisico": "Estabilidad neurológica con leve mejoría sensitiva. EDSS 2.0.",
                "comentario": "Continúa Rituximab semestral y Pregabalina nocturna.",
                "tratamientos": [
                    {"droga": "Mabthera", "molecula": "Rituximab", "dosis": "1000 mg", "frecuencia": "Semestral EV", "estado": "Activo", "tolerancia": True},
                    {"droga": "Pregabalina", "molecula": "Pregabalina", "dosis": "75 mg", "frecuencia": "Nocturna", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro",
                        "fecha": "2026-02-22",
                        "hallazgos": "Sin nuevas lesiones T2 ni captación de gadolinio. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
        ],
    },
    {
        "dni": "90911223",
        "nombre": "Pereyra, Carolina Inés",
        "fecha_nacimiento": "1989-12-08",
        "sexo": "F",
        "obra_social": "OSDE",
        "nro_afiliado": "61077213305",
        "fecha_inicio": "2021-05-01",
        "observaciones": "Paciente ficticia — EM RR estable en Teriflunomida, incluye historia pendiente de validación.",
        "lcr": {"realizada": True, "bandas": "Positivas"},
        "visitas": [
            {
                "fecha": "2022-11-17",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.5,
                "estado": "validada",
                "criticidad": "bajo",
                "sintomas": "Sin síntomas activos.",
                "evolucion": "Estable bajo Teriflunomida 14 mg/día. Libre de recaídas.",
                "examen_fisico": "Leve hiperreflexia simétrica, fuerza y coordinación normales. EDSS 1.5.",
                "comentario": "Mantiene Teriflunomida 14 mg/día.",
                "tratamientos": [
                    {"droga": "Aubagio", "molecula": "Teriflunomida", "dosis": "14 mg", "frecuencia": "Diaria VO", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro",
                        "fecha": "2022-10-20",
                        "hallazgos": "Lesiones periventriculares crónicas estables. Sin realce ni atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
            {
                "fecha": "2024-09-05",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.5,
                "estado": "validada",
                "criticidad": "bajo",
                "sintomas": "Asintomática.",
                "evolucion": "Dos años sin brotes ni progresión clínica. Buena tolerancia.",
                "examen_fisico": "Examen sin cambios. EDSS 1.5.",
                "comentario": "Continúa Teriflunomida 14 mg/día y Vitamina D.",
                "tratamientos": [
                    {"droga": "Aubagio", "molecula": "Teriflunomida", "dosis": "14 mg", "frecuencia": "Diaria VO", "estado": "Activo", "tolerancia": True},
                    {"droga": "Vitamina D3", "molecula": "Vitamina D", "dosis": "100000 UI", "frecuencia": "Mensual", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro",
                        "fecha": "2024-08-15",
                        "hallazgos": "Sin cambios respecto a 2022. Sin actividad ni atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
            {
                "fecha": "2026-08-24",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.5,
                "estado": "pendiente_validacion",
                "alertas_validacion": ["Revisar fecha de próxima RMN"],
                "criticidad": "bajo",
                "sintomas": "Asintomática, control anual de rutina.",
                "evolucion": "Estable, libre de recaídas. Laboratorio hepático normal.",
                "examen_fisico": "Sin cambios respecto a control previo. EDSS 1.5.",
                "comentario": "Borrador pendiente de validación médica para demostrar revisión en demo.",
                "tratamientos": [
                    {"droga": "Aubagio", "molecula": "Teriflunomida", "dosis": "14 mg", "frecuencia": "Diaria VO", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro con Gadolinio",
                        "fecha": "2026-08-01",
                        "hallazgos": "Sin nuevas lesiones ni realce con gadolinio. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
        ],
    },
    {
        "dni": "90922334",
        "nombre": "Acosta, Agustina Paz",
        "fecha_nacimiento": "1993-06-19",
        "sexo": "F",
        "obra_social": "Swiss Medical",
        "nro_afiliado": "80009182736",
        "fecha_inicio": "2023-08-10",
        "observaciones": "Paciente ficticia — EM RR en tratamiento de alta eficacia con Ofatumumab.",
        "lcr": {"realizada": True, "bandas": "Positivas"},
        "visitas": [
            {
                "fecha": "2024-01-18",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 2.0,
                "estado": "validada",
                "criticidad": "medio",
                "sintomas": "Antecedente de paresia braquial derecha leve en 2023 con recuperación completa.",
                "evolucion": "Inicia estrategia de alta eficacia temprana con Ofatumumab 20 mg mensual subcutáneo.",
                "examen_fisico": "Fuerza 5/5, discreta hiperreflexia derecha. EDSS 2.0.",
                "comentario": "Primera aplicación bien tolerada. Sin reacciones sistémicas significativas.",
                "tratamientos": [
                    {"droga": "Kesimpta", "molecula": "Ofatumumab", "dosis": "20 mg", "frecuencia": "Mensual SC", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro y Médula Cervical",
                        "fecha": "2023-12-20",
                        "hallazgos": "Seis lesiones periventriculares y una cervical C2 sin realce actual. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular", "Médula cervical"],
                    }
                ],
            },
            {
                "fecha": "2025-04-03",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.5,
                "estado": "validada",
                "criticidad": "bajo",
                "sintomas": "Asintomática, excelente adherencia a autoaplicación mensual.",
                "evolucion": "Libre de recaídas. Sin nuevas lesiones en RMN de control.",
                "examen_fisico": "Examen neurológico estable con recuperación funcional completa. EDSS 1.5.",
                "comentario": "Continúa Ofatumumab 20 mg SC mensual.",
                "tratamientos": [
                    {"droga": "Kesimpta", "molecula": "Ofatumumab", "dosis": "20 mg", "frecuencia": "Mensual SC", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro",
                        "fecha": "2025-03-10",
                        "hallazgos": "Sin nuevas lesiones ni realce tras gadolinio. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
            {
                "fecha": "2026-09-15",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.5,
                "estado": "pendiente_validacion",
                "alertas_validacion": ["Confirmar dosaje de inmunoglobulinas"],
                "criticidad": "bajo",
                "sintomas": "Asintomática.",
                "evolucion": "Estable, libre de recaídas y con NEDA-3 sostenido bajo Ofatumumab.",
                "examen_fisico": "Normal salvo mínima hiperreflexia derecha. EDSS 1.5.",
                "comentario": "Control semestral pendiente de validación final.",
                "tratamientos": [
                    {"droga": "Kesimpta", "molecula": "Ofatumumab", "dosis": "20 mg", "frecuencia": "Mensual SC", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro con Gadolinio",
                        "fecha": "2026-08-25",
                        "hallazgos": "Estable, sin nuevas lesiones ni actividad inflamatoria. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
        ],
    },
    {
        "dni": "90933445",
        "nombre": "Vega, Natalia Soledad",
        "fecha_nacimiento": "1986-03-25",
        "sexo": "F",
        "obra_social": "IOMA",
        "nro_afiliado": "220554319800",
        "fecha_inicio": "2020-11-20",
        "observaciones": "Paciente ficticia — EM RR estable en Interferón Beta-1a (control de cohorte moderada).",
        "lcr": {"realizada": False, "bandas": None},
        "visitas": [
            {
                "fecha": "2022-06-15",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.5,
                "estado": "validada",
                "criticidad": "bajo",
                "sintomas": "Fatiga leve ocasional.",
                "evolucion": "Libre de recaídas desde inicio de Interferón Beta-1a. Buena tolerancia.",
                "examen_fisico": "Sin déficits focales. EDSS 1.5.",
                "comentario": "Mantiene Interferón Beta-1a y pautas de higiene del sueño.",
                "tratamientos": [
                    {"droga": "Rebif", "molecula": "Interferón Beta-1a", "dosis": "44 mcg", "frecuencia": "3 veces/semana SC", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro",
                        "fecha": "2022-05-20",
                        "hallazgos": "Lesiones periventriculares estables sin realce. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
            {
                "fecha": "2024-07-10",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.5,
                "estado": "validada",
                "criticidad": "bajo",
                "sintomas": "Asintomática.",
                "evolucion": "Sin brotes ni progresión clínica.",
                "examen_fisico": "Examen conservado. EDSS 1.5.",
                "comentario": "Continúa esquema habitual.",
                "tratamientos": [
                    {"droga": "Rebif", "molecula": "Interferón Beta-1a", "dosis": "44 mcg", "frecuencia": "3 veces/semana SC", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro",
                        "fecha": "2024-06-14",
                        "hallazgos": "Sin nuevas lesiones ni realce con gadolinio. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
            {
                "fecha": "2026-06-25",
                "diagnostico": "Esclerosis Múltiple",
                "codigo": "G35",
                "forma": "RR",
                "edss": 1.5,
                "estado": "validada",
                "criticidad": "bajo",
                "sintomas": "Asintomática.",
                "evolucion": "Estabilidad clínica y radiológica sostenida (NEDA-3). Libre de recaídas.",
                "examen_fisico": "Sin cambios. EDSS 1.5.",
                "comentario": "Mantiene Interferón Beta-1a 44 mcg SC.",
                "tratamientos": [
                    {"droga": "Rebif", "molecula": "Interferón Beta-1a", "dosis": "44 mcg", "frecuencia": "3 veces/semana SC", "estado": "Activo", "tolerancia": True},
                ],
                "rmn": [
                    {
                        "tipo_estudio": "RMN Cerebro",
                        "fecha": "2026-05-30",
                        "hallazgos": "Estable, sin nuevas lesiones ni realce. Sin atrofia.",
                        "actividad": "Inactiva",
                        "gd": "No captante",
                        "regiones": ["Periventricular"],
                    }
                ],
            },
        ],
    },
]


def generar_demo_docs_para_importar() -> None:
    """Genera 3 archivos .docx ficticios listos para subir en vivo durante la presentación."""
    os.makedirs(DEMO_DOCS_DIR, exist_ok=True)

    # 1. Nueva consulta de seguimiento para una paciente ya cargada en el dataset demo (María Laura Gómez)
    doc1 = os.path.join(DEMO_DOCS_DIR, "HC_Demo_01_Control_Estable.docx")
    _crear_docx(
        doc1,
        "Historia Clínica Neurológica — Control Ambulatorio",
        [
            "Fecha de consulta: 18/11/2026",
            "Paciente: Gómez, María Laura",
            "DNI: 90112233",
            "Fecha de nacimiento: 18/04/1992",
            "Obra Social: OSDE",
            "Nro Afiliado: 61044821902",
            "Médico: Dr. Alejandro Méndez",
            "",
            "Diagnóstico: Esclerosis Múltiple (CIE-10: G35)",
            "Forma evolutiva: Remitente Recurrente (RR)",
            "Fecha de inicio: 10/09/2021",
            "EDSS: 1.5",
            "",
            "Síntomas principales: Paciente asintomática en control de rutina. Sin fatiga limitante ni alteraciones visuales.",
            "Evolución: Libre de recaídas durante el último año bajo tratamiento con Ocrelizumab. Excelente tolerancia.",
            "Examen físico: Vigil, orientada. Pares craneales conservados. Fuerza 5/5 en 4 miembros. Marcha normal. EDSS 1.5.",
            "Estudios complementarios: RMN de cerebro con gadolinio (02/11/2026): Sin nuevas lesiones en T2/FLAIR ni realce con gadolinio. Sin atrofia.",
            "Tratamiento: Ocrelizumab 600 mg EV cada 6 meses (Activo). Vitamina D 100000 UI mensual (Activo).",
            "Comentario: Mantiene criterios de NEDA-3. Se renueva receta para próxima infusión semestral.",
        ],
    )

    # 2. Paciente NUEVO con brote y escalamiento a alta eficacia
    doc2 = os.path.join(DEMO_DOCS_DIR, "HC_Demo_02_Paciente_Nuevo_Brote.docx")
    _crear_docx(
        doc2,
        "Historia Clínica Neurológica — Evaluación de Brote",
        [
            "Fecha de consulta: 25/11/2026",
            "Paciente: Navarro, Tomás Andrés",
            "DNI: 90887766",
            "Fecha de nacimiento: 14/06/1990",
            "Obra Social: Swiss Medical",
            "Nro Afiliado: 80007744112",
            "Médico: Dra. Paula Quiroga",
            "",
            "Diagnóstico: Esclerosis Múltiple (G35)",
            "Forma evolutiva: RR",
            "Fecha de inicio: 05/03/2023",
            "EDSS: 2.5",
            "",
            "Síntomas principales: Presentó brote de neuritis óptica derecha con visión borrosa y dolor con los movimientos oculares.",
            "Antecedentes: Diagnóstico de EM RR en 2023 con bandas oligoclonales positivas en LCR.",
            "Evolución: Presentó recaída clínica reciente pese a tratamiento con Dimetilfumarato 240 mg c/12h.",
            "Examen físico: Agudeza visual OD 6/10, OI 10/10. Fuerza 5/5, hiperreflexia leve bilateral. EDSS 2.5.",
            "Estudios complementarios: Punción lumbar realizada con bandas oligoclonales positivas. RMN de cerebro con gadolinio (20/11/2026): Dos nuevas lesiones periventriculares captantes de gadolinio, actividad radiológica activa.",
            "Tratamiento: Dimetilfumarato 240 mg c/12h (Suspendido por falla terapéutica). Ocrelizumab 600 mg EV semestral (Activo).",
            "Comentario: Se inicia esquema de corticoides endovenosos y trámite de escalamiento a Ocrelizumab.",
        ],
    )

    # 3. Paciente NUEVO forma secundaria progresiva
    doc3 = os.path.join(DEMO_DOCS_DIR, "HC_Demo_03_Control_Progresiva.docx")
    _crear_docx(
        doc3,
        "Historia Clínica Neurológica — Seguimiento",
        [
            "Fecha de consulta: 02/12/2026",
            "Paciente: Romero, Elena Beatriz",
            "DNI: 90998877",
            "Fecha de nacimiento: 09/10/1976",
            "Obra Social: Galeno",
            "Nro Afiliado: 45066332211",
            "Médico: Dr. Alejandro Méndez",
            "",
            "Diagnóstico: Esclerosis Múltiple (CIE-10: G35)",
            "Forma evolutiva: Secundaria Progresiva (SP)",
            "Fecha de inicio: 12/04/2014",
            "EDSS: 4.5",
            "",
            "Síntomas principales: Rigidez en miembros inferiores y fatiga al caminar más de 300 metros.",
            "Evolución: Progresión motora lenta sin nuevos brotes en los últimos 24 meses. Buena tolerancia a Siponimod.",
            "Examen físico: Paraparesia espástica leve 4+/5, reflejos vivos, marcha autónoma limitada a 300 metros. EDSS 4.5.",
            "Estudios complementarios: RMN de cerebro (15/11/2026): Alta carga lesional periventricular estable, sin realce con gadolinio, leve atrofia cortical.",
            "Tratamiento: Siponimod 2 mg diarios VO (Activo). Baclofeno 10 mg c/12h (Activo). Vitamina D 100000 UI mensual (Activo).",
            "Comentario: Continúa rehabilitación kinésica dos veces por semana y control clínico en 4 meses.",
        ],
    )


def generar_dataset_demo() -> None:
    if os.path.exists(DATA_DEMO_DIR):
        shutil.rmtree(DATA_DEMO_DIR)
    if os.path.exists(UPLOADS_DEMO_DIR):
        shutil.rmtree(UPLOADS_DEMO_DIR)

    pac_dir = os.path.join(DATA_DEMO_DIR, "pacientes")
    hist_dir = os.path.join(DATA_DEMO_DIR, "historias")
    jobs_dir = os.path.join(DATA_DEMO_DIR, "jobs")
    perfiles_dir = os.path.join(DATA_DEMO_DIR, "perfiles_medicos")

    for d in (pac_dir, hist_dir, jobs_dir, perfiles_dir, UPLOADS_DEMO_DIR):
        os.makedirs(d, exist_ok=True)

    # Preservar perfiles médicos reales si existen (solo son reglas de parseo, no contienen pacientes)
    real_perfiles = os.path.join(BACKEND_ROOT, "data", "perfiles_medicos")
    if os.path.isdir(real_perfiles):
        for fname in os.listdir(real_perfiles):
            src = os.path.join(real_perfiles, fname)
            if os.path.isfile(src):
                shutil.copy2(src, os.path.join(perfiles_dir, fname))

    total_pacientes = 0
    total_historias = 0

    for pac in PACIENTES_DEMO:
        dni = pac["dni"]
        paciente_doc = {
            "id": dni,
            "dni": dni,
            "nombre": pac["nombre"],
            "fecha_nacimiento": pac["fecha_nacimiento"],
            "sexo": pac["sexo"],
            "sexo_origen": "confirmado",
            "obra_social": pac["obra_social"],
            "nro_afiliado": pac["nro_afiliado"],
            "ultima_actualizacion": datetime.now().isoformat(),
            "observaciones": pac.get("observaciones", ""),
        }
        with open(os.path.join(pac_dir, f"{dni}.json"), "w", encoding="utf-8") as f:
            json.dump(paciente_doc, f, ensure_ascii=False, indent=2)
        total_pacientes += 1

        for idx, visita in enumerate(pac["visitas"], start=1):
            fecha_compact = visita["fecha"].replace("-", "")
            hist_id = f"{fecha_compact}_demo_{dni[-4:]}_{idx:02d}"
            docx_filename = f"historia_{hist_id}.docx"
            docx_path = os.path.join(UPLOADS_DEMO_DIR, docx_filename)

            texto_original = _construir_texto_historia(pac, visita)
            _crear_docx(
                docx_path,
                f"Historia Clínica — {_format_fecha_latam(visita['fecha'])}",
                texto_original.splitlines(),
            )

            borrador = {
                "estado": "Procesado",
                "fuente": {
                    "archivo": docx_path,
                    "nombre_archivo": docx_filename,
                    "nombre_original": docx_filename,
                    "tipo": "docx",
                    "paginas": 1,
                },
                "paciente": {
                    "nombre": pac["nombre"],
                    "dni": dni,
                    "fecha_nacimiento": pac["fecha_nacimiento"],
                    "sexo": pac["sexo"],
                    "obra_social": pac["obra_social"],
                    "nro_afiliado": pac["nro_afiliado"],
                    "telefono": "",
                },
                "consulta": {
                    "fecha": visita["fecha"],
                    "medico": visita.get("medico", "Dr. Alejandro Méndez (Demo)"),
                },
                "enfermedad": {
                    "diagnostico": visita["diagnostico"],
                    "codigo": visita["codigo"],
                    "diagnosticos_diferenciales": [],
                    "forma": visita["forma"],
                    "fecha_inicio": pac["fecha_inicio"],
                    "edss": visita["edss"],
                },
                "complementarios": {
                    "rmn": visita.get("rmn", []),
                    "puncion_lumbar": pac.get("lcr", {"realizada": False, "bandas": None}),
                    "potenciales_evocados": [],
                    "laboratorios": [],
                    "otros_estudios": [],
                },
                "tratamientos": visita["tratamientos"],
                "secciones_texto": {
                    "sintomas_principales": visita["sintomas"],
                    "antecedentes": f"Inicio de síntomas en {pac['fecha_inicio'][:4]}.",
                    "antecedentes_familiares": "",
                    "examen_fisico": visita["examen_fisico"],
                    "agrupacion_sindromica": "",
                    "comentario": visita["comentario"],
                    "estudios": " ".join(r.get("hallazgos", "") for r in visita.get("rmn", [])),
                    "evolucion": visita["evolucion"],
                },
                "texto_original": texto_original,
                "confidencia": {"forma": "Alta"},
            }

            estado = visita.get("estado", "validada")
            registro = {
                "id": hist_id,
                "estado": estado,
                "auto_validada": False,
                "alertas_validacion": visita.get("alertas_validacion", []),
                "nivel_criticidad": visita.get("criticidad", "medio"),
                "dedup_key": build_dedup_key(borrador),
                "borrador": borrador,
                "validada": borrador if estado == "validada" else None,
            }

            with open(os.path.join(hist_dir, f"{hist_id}.json"), "w", encoding="utf-8") as f:
                json.dump(registro, f, ensure_ascii=False, indent=2)
            total_historias += 1

    generar_demo_docs_para_importar()

    print(f"[OK] Dataset sintético de demo generado en: {DATA_DEMO_DIR}")
    print(f"     - Pacientes ficticios: {total_pacientes}")
    print(f"     - Historias con evolución: {total_historias}")
    print(f"     - Documentos .docx vinculados (Abrir Original): {UPLOADS_DEMO_DIR}")
    print(f"     - Documentos .docx listos para importar en vivo: {DEMO_DOCS_DIR}")


if __name__ == "__main__":
    generar_dataset_demo()
