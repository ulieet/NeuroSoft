import re
from typing import Dict, Any, Optional, Tuple
from app.utils.normalize import normalize_obra_social

_HEADER_FIELD_CUT_RE = re.compile(
    r"(?:\s{2,}|\s+)(?:-?\s*edad|talla|peso|sexo|tel[eé]fono|tel\.?|cel(?:ular)?|dni|d\.n\.i\.?|documento|obra\s+social|o\.s\.|afiliado|n[ro°º\.]*\s*(?:de\s*)?afiliado|fecha|f\.?\s*nac|nacimiento|direcci[oó]n|domicilio|hc|h\.c\.|historia\s+cl[ií]nica|nacionalidad|estado\s+civil)\b",
    re.IGNORECASE,
)

_NON_NAME_TOKENS_RE = re.compile(
    r"\b(?:a[ñn]os|riesgo|terapia|tratamiento|antecedentes?|diagn[oó]sticos?|esclerosis|colegas|auditores?|auditor[ií]a|m[eé]dic[oa]s?|depto|departamento|t[eé]cnic[oa]s?|cient[ií]fic[oa]s?|farmacia|neurolog[ií]a|gerencia|comit[eé]|ministerio|especialista|jerarquizad[oa]|reca[ií]das?|brotes?|v[ií]a|dosis|recetas?|presidente|directora?|gerente|auditor(?:a|es)?|jefe|hospital|servicio|secci[oó]n|bibliograf[ií]a|inicia|refiere|presenta|responde|suspender|continuar|solicito|urgente|informe|resumen|historia|cl[ií]nica|motivo|consulta|enfermedad|actual|evoluci[oó]n|examen|estudios|comentario|observaciones|plan|medicaci[oó]n|copaxone|interfer[oó]n|fingolimod|obra\s+social|afiliado|sres|estimad[oa]s?|se[ñn]ores|buenos\s+aires|la\s+plata|dr|dra)\b",
    re.IGNORECASE,
)


def sanitize_patient_name(raw_nom: Optional[str]) -> Optional[str]:
    """
    Limpia y valida estructuralmente un candidato a nombre de paciente.
    Rechaza prosa clínica, encabezados institucionales y cargos administrativos.
    """
    if not raw_nom or not isinstance(raw_nom, str):
        return None

    clean = _HEADER_FIELD_CUT_RE.split(raw_nom.strip())[0].strip()
    clean = re.sub(
        r"^(?:y\s+)?(?:apellidos?|nombres?)(?:\s*/\s*s|\(s\))?\s*[:\.]?\s*",
        "",
        clean,
        flags=re.IGNORECASE,
    ).strip()
    clean = re.sub(r"\s+", " ", clean)
    clean = re.sub(r"\s+,", ",", clean)
    clean = re.sub(r",\s*", ", ", clean)
    clean = re.sub(r"^[\s\.,\-_:;()]+|[\s\.,\-_:;()]+$", "", clean).strip()

    if len(clean) < 3 or len(clean) > 65:
        return None
    if re.search(r"\d", clean):
        return None
    if clean[0].islower():
        return None
    if any(ch in clean for ch in (":", ";", "?", "!", "/", "\\", '"', "“", "”")):
        return None
    if "(" in clean or ")" in clean:
        return None

    tokens = [t.strip(".,-") for t in clean.split() if t.strip(".,-")]
    if len(tokens) < 2 or len(tokens) > 7:
        return None
    if _NON_NAME_TOKENS_RE.search(clean):
        return None

    return clean

def normalize_raw_document(raw_text: str) -> Tuple[str, Dict[str, Any]]:
    """
    Capa 0.5: Normalizador y Reconstructor Documental.
    1. Repara saltos de línea físicos provenientes de antiword/pdfplumber.
    2. Identifica y extrae la cabecera administrativa (primeras líneas).
    3. Retorna (texto_clinico_puro, datos_cabecera).
    """
    if not raw_text:
        return "", {"dni": None, "nombre": None, "telefono": None, "obra_social": None, "nro_afiliado": None}

    # 1. Normalizar saltos de línea y espacios de control
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    # Reparar cortes de línea accidentales de antiword (ej. RMN de C\nCervical, PESS de mm\nSuperiores)
    text = re.sub(r"([-\u2013]?\s*RMN\s+de\s+C\.?)\s*\n\s*", r"\1. ", text, flags=re.IGNORECASE)
    text = re.sub(r"([-\u2013]?\s*PESS\s+de\s+mm\.?)\s*\n\s*", r"\1. ", text, flags=re.IGNORECASE)
    text = re.sub(r"(\bGd\.?)\s*\n\s*", r"\1 ", text, flags=re.IGNORECASE)
    # Reparar cortes de línea en resultados analíticos y unidades de laboratorio
    text = re.sub(r"(\b\d+[\.,]?\d*\s*(?:mg/dl|grs?[./]*dl|g/dl|mm|miliseg|mui|ui)\.?)\s*\n\s*(?=[a-z+↑↓(])", r"\1 ", text, flags=re.IGNORECASE)
    
    # 2. Reparar líneas cortadas por antiword
    lines = text.split("\n")
    reconstructed_lines = []
    
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        reconstructed_lines.append(stripped)
        
    unified_text = "\n".join(reconstructed_lines)

    # 3. Extraer datos administrativos de la cabecera (primeras 15 líneas o hasta la primera sección clínica)
    cabecera_data = _extract_cabecera_administrativa(unified_text)
    
    # 4. Generar texto clínico puro extirpando la cabecera administrativa
    texto_clinico = _extirpar_cabecera(unified_text)

    return texto_clinico, cabecera_data

def _extract_cabecera_administrativa(text: str) -> Dict[str, Any]:
    lines = text.split("\n")[:15]
    header_text = "\n".join(lines)
    
    data = {
        "nombre": None,
        "dni": None,
        "telefono": None,
        "obra_social": None,
        "nro_afiliado": None
    }
    
    # DNI (soporta variantes como "DNI:", "DNI.:", "D.N.I.:")
    m_dni = re.search(r"(?:dni|d\.n\.i\.|documento)\s*[:\.\-]*\s*([\d\.\s]{7,12})", header_text, re.IGNORECASE)
    if m_dni:
        clean_dni = "".join(filter(str.isdigit, m_dni.group(1)))
        if 7 <= len(clean_dni) <= 9:
            data["dni"] = clean_dni

    # Teléfono
    m_tel = re.search(r"(?:tel[eé]fono|tel|celular|cel)\s*[:\.]?\s*([\d\s\-\(\)\/\+]{6,20})", header_text, re.IGNORECASE)
    if m_tel:
        tel_raw = re.sub(r"[^\d]", "", m_tel.group(1)).strip()
        if len(tel_raw) >= 6:
            data["telefono"] = tel_raw
    else:
        m_tel2 = re.search(r"\b(?:-\d{6,10}|\d{2,4}-\d{6,8})\b", header_text)
        if m_tel2:
            data["telefono"] = re.sub(r"[^\d]", "", m_tel2.group(0))

    # Obra Social
    m_os = re.search(r"(?:obra social|o\.s\.|cobertura)\s*[:\.]?[ \t]*([^:\n\r]+)", header_text, re.IGNORECASE)
    if m_os:
        raw_os = m_os.group(1).strip()
        clean_os = re.split(r"(?i)\s+(?:n[ro°º\.]+(?:\s*de)?|afiliado|socio|credencial|plan|tel|direcci[oó]n)", raw_os)[0].strip()
        clean_os = re.sub(r"(?i)[\s.,\-_Nº°]+$", "", clean_os).strip()
        norm_os = normalize_obra_social(clean_os)
        if norm_os:
            data["obra_social"] = norm_os

    # Nº Afiliado (no cruzar salto de línea si la etiqueta viene vacía)
    m_af = re.search(r"(?:n[ro°º\.]?\s*de\s*)?afiliado\s*[:\.]?[ \t]*([^\n\r]+)", header_text, re.IGNORECASE)
    if m_af:
        raw_af = m_af.group(1).strip()
        clean_af = re.split(r"(?i)\s+(?:tel[eé]fono|tel|celular|cel|direcci[oó]n|dni|f\.?\s*nac|plan|cobertura|edad)\b", raw_af)[0].strip()
        clean_af = re.sub(r"^[\s:.\-_]+|[\s:.\-_]+$", "", clean_af)
        clean_af = re.sub(r"\s+", " ", clean_af)
        if clean_af and not re.match(r"^[-_.\s]+$", clean_af) and not re.match(r"^(?:no\s+posee|sin\s+n[uú]mero)$", clean_af, re.IGNORECASE):
            data["nro_afiliado"] = clean_af

    # Paciente / Nombre (exige inicio de línea y delimitador de etiqueta para no capturar prosa clínica)
    m_nom = re.search(
        r"(?:^|\n)[ \t]*(?:paciente\s*:|(?:nombres?(?:\s*/\s*s|\(s\))?\s*(?:y\s*)?apellidos?(?:\s*/\s*s|\(s\))?|apellidos?(?:\s*/\s*s|\(s\))?\s*(?:y\s*)?nombres?(?:\s*/\s*s|\(s\))?|nombres?(?:\s*/\s*s|\(s\))?|apellidos?(?:\s*/\s*s|\(s\))?)\s*[:\.])[ \t]*([^\n\r]+)",
        header_text,
        re.IGNORECASE,
    )
    if m_nom:
        clean_nom = sanitize_patient_name(m_nom.group(1))
        if clean_nom:
            data["nombre"] = clean_nom

    return data

def _extirpar_cabecera(text: str) -> str:
    """Remueve metadatos administrativos iniciales antes de la primera sección clínica."""
    lines = text.split("\n")
    cutoff_idx = 0
    
    sec_triggers = [
        r"s[ií]?ntomas", r"motivo de consulta", r"enfermedad actual", r"anamnesis",
        r"antecedentes?", r"agrupaci[oó]?n", r"examen", r"estudios", r"diagn[oó]?stico",
        r"comentarios?", r"tratamiento", r"evoluci[oó]?n"
    ]
    pattern = r"^\s*(?:[\d\.\-]*)\s*(?:" + "|".join(sec_triggers) + r")\s*[:\.]?"
    
    for idx, line in enumerate(lines[:20]):
        if re.search(pattern, line, re.IGNORECASE):
            cutoff_idx = idx
            break
        if any(kw in line.lower() for kw in ["paciente:", "dni:", "teléfono:", "obra social:", "dirección:"]):
            cutoff_idx = idx + 1
            
    clinical_lines = lines[cutoff_idx:]
    return "\n".join(clinical_lines).strip()
