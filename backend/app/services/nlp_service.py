from typing import Dict, Any, List, Optional
import re
import os
from app.utils.extract_text import extract_text
from app.utils.document_normalizer import normalize_raw_document, sanitize_patient_name
from app.utils.normalize import (
    to_float, normalize_fecha, normalize_mes_texto, norm_forma, normalize_obra_social
)
from app.utils import patterns as P

# Cargar .env manualmente si existe para configuración local
def _cargar_env():
    directorios = [".", "backend", "..", "backend/.."]
    for d in directorios:
        env_path = os.path.join(d, ".env")
        if os.path.exists(env_path):
            try:
                with open(env_path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line or line.startswith("#"):
                            continue
                        if "=" in line:
                            k, v = line.split("=", 1)
                            os.environ[k.strip()] = v.strip().strip('"').strip("'")
            except Exception:
                pass

_cargar_env()

def _clean_text(text: str) -> str:
    t = text.replace('\x0c', '\n').replace('\r\n', '\n').replace('\r', '\n')
    t = re.sub(r'([-\u2013]?\s*RMN\s+de\s+C\.?)\s*\n\s*(?:Cervical\s+y\s+Cerebro\s*)?', 'RMN Cervical y Cerebro ', t, flags=re.IGNORECASE)
    t = re.sub(r'([-\u2013]?\s*PESS\s+de\s+mm\.?)\s*\n\s*', r'\1 ', t, flags=re.IGNORECASE)
    t = re.sub(r'(\bGd\.?)\s*\n\s*', r'\1 ', t, flags=re.IGNORECASE)
    # Proteger puntos en vías de administración médica (SC., IM., IV., VO.)
    t = re.sub(r'\b(s[\.\s]*c|i[\.\s]*m|i[\.\s]*v|v[\.\s]*o)\.\s*', r'\1 ', t, flags=re.IGNORECASE)
    # Reparar cortes de línea en resultados analíticos y unidades de laboratorio
    t = re.sub(r'(\b\d+[\.,]?\d*\s*(?:mg/dl|grs?[./]*dl|g/dl|mm|miliseg|mui|ui)\.?)\s*\n\s*(?=[a-z+↑↓(])', r'\1 ', t, flags=re.IGNORECASE)
    # Reparar falta de espacio tras punto entre oraciones pegadas (ej: "4-aminopiridina.Además")
    t = re.sub(r'([a-záéíóúñ0-9])\.([A-ZÁÉÍÓÚÑ])', r'\1. \2', t)
    # Reparar fechas pegadas a palabras precedentes (ej: "cerebro12/05/99" -> "cerebro 12/05/99")
    t = re.sub(r'([a-zA-ZáéíóúñÁÉÍÓÚÑ])(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})', r'\1 \2', t)
    # Reparar números pegados a letras precedentes con unidades médicas (ej: "albúmina12 MUI" -> "albúmina 12 MUI")
    t = re.sub(r'([a-zA-ZáéíóúñÁÉÍÓÚÑ])(\d+(?:[\.,]\d+)?\s*(?:mg|mcg|µg|g|gr|ml|mui|ui)\b)', r'\1 \2', t, flags=re.IGNORECASE)
    # Separar si hay un punto y guion (o guion y punto) seguido de otra viñeta explícita o fecha
    t = re.sub(r'(?:[\.\-\u2013]{2,})\s*(?=(?:[-\u2013•]\s*|[0-3]?\d[\/\-]))', '.\n- ', t)
    t = re.sub(r'\.-\s*(?=[-\u2013•]\s*[a-zA-Z0-9])', '.\n', t)
    t = re.sub(r'[\.\-\u2013]{2,}\s*$', '.', t, flags=re.MULTILINE)
    t = re.sub(r'[|]', ' ', t) 
    lines = [re.sub(r'[ \t]+', ' ', line).strip() for line in t.split('\n')]
    return '\n'.join(lines)

def _get_logical_lines(text: str) -> List[str]:
    # 1. Proteger abreviaturas médicas frecuentes (C., cerebr., mm., Dr., Gd., vías de administración SC., IM., unidades de dosis mg., mcg., comp.), iniciales de nombres y unidades analíticas para evitar falsos cortes
    t = re.sub(r'\b(dr|dra|sr|sra|prof|lic|c|cerebr|cereb|mm|col|nro?|art|vs|av|ej|obs|atte|gd|sc|im|iv|vo|mg|mcg|mcgrs?|grs?|ml|ui|mui|comp|amp|hab|aprox|[a-zA-Z])\.[ \t]*(?=[a-záéíóúA-ZÁÉÍÓÚ0-9])', r'\1 ', text, flags=re.IGNORECASE)
    t = re.sub(r'\bc/u\.[ \t]*', 'c/u ', t, flags=re.IGNORECASE)
    t = re.sub(r'(\b\d+[\.,]?\d*[ \t]*(?:mg/dl|grs?[./]*dl|g/dl|mg|mcg|mcgrs?|grs?|g|ml|mm|miliseg|mui|ui))\.[ \t]*(?=[a-záéíóúA-ZÁÉÍÓÚ0-9])', r'\1 ', t, flags=re.IGNORECASE)
    
    # 2. Divide por saltos de línea físicos, oraciones capitalizadas, o viñetas fechadas de estudios agrupadas en un mismo párrafo
    raw_chunks = re.split(
        r'\n|\.\s+(?=[A-ZÁÉÍÓÚÑ"\(])|(?<=[.;\)])\s*(?=(?i:[-\u2013•]\s*(?:(?:l[oa]s?\s+)?(?:rmn|tac|eeg|potenciales|pess|pev|pea|electromiograf[ií]a|emg|examen|serolog[ií]a|laboratorio|inmunocolagenograma|campimetr[ií]a|ácidos)|\d{1,2}[\/\-]\d{1,2})))|(?<=[a-zA-Z0-9\)])\s*[-–•]\s+(?=(?i:(?:l[oa]s?\s+)?(?:rmn|tac|eeg|potenciales|pess|pev|pea|electromiograf[ií]a|emg|examen|serolog[ií]a|laboratorio|inmunocolagenograma|campimetr[ií]a|ácidos)|\d{1,2}[\/\-]\d{1,2}))',
        t
    )
    cleaned = [c.strip() for c in raw_chunks if c and c.strip()]
    # Si un fragmento solo contiene fechas o números sin palabras sustantivas (ej: "-12/02/07 -03/01/08."),
    # se mantiene unido al estudio siguiente para preservar su cronología histórica completa
    merged = []
    buffer = ""
    for c in cleaned:
        if not re.search(r'[a-zA-ZáéíóúÁÉÍÓÚ]{3,}', c):
            buffer = f"{buffer} {c}".strip() if buffer else c
        else:
            if buffer:
                merged.append(f"{buffer} {c}")
                buffer = ""
            else:
                merged.append(c)
    if buffer:
        merged.append(buffer)
    return merged

def _extraer_seccion_inteligente(text: str, headers_inicio: List[str], headers_fin: List[str]) -> str:
    lines = _get_logical_lines(text)
    bloque = []
    capturando = False
    
    patron_inicio = r"(?:^|[\s\-\u2013•*])(" + "|".join(headers_inicio) + r")\b[:\.\-]*"
    
    titulos_fuertes = [
        r"diagn[oó]?sticos?", r"tratamiento", r"plan", r"s[ií]?ntomas(?:\s+principales)?", r"motivo", r"enfermedad\s+actual",
        r"antecedentes?", r"agrupaci[oó]?n\s+sindr[oó]?mica", r"examen f[ií]?sico", r"examen neurol[oó]?gico",
        r"estudios", r"rmn", r"laboratorio", r"conclusi[oó]?n", r"bibliograf[ií]?a", r"firma", r"dr\.", 
        r"comentarios?", r"rasgos semiol[oó]?gicos", r"evoluci[oó]?n", r"solicito"
    ]

    for linea in lines:
        low = linea.lower().strip()
        if not low: continue
        
        if not capturando:
            if re.search(patron_inicio, low):
                capturando = True
                content = re.sub(patron_inicio, "", linea, count=1, flags=re.IGNORECASE).strip()
                content = re.sub(r"^[:\-\.]+\s*", "", content)
                if content: bloque.append(content)
                continue
        
        if capturando:
            if any(re.search(r"\b" + fin + r"\b", low) for fin in headers_fin):
                break
            
            es_titulo_nuevo = any(re.search(r"(?:^|[\s\-\u2013•*])" + t + r"\b[:\.\-]?", low) for t in titulos_fuertes)
            es_mismo_tipo = any(re.search(ini, low) for ini in headers_inicio)
            
            if es_titulo_nuevo and not es_mismo_tipo:
                if len(linea) < 50 or ":" in linea:
                    break

            bloque.append(linea.strip())
            
    return "\n".join(bloque).strip()

def _find_fecha(text: str):
    if not text:
        return None
    s = text.strip()
    if re.fullmatch(r"(?:19\d{2}|20\d{2})", s):
        return normalize_fecha(1, 1, s)
    for m in P.RE_FECHA_TXT.finditer(text):
        d, mes_txt, y = m.groups()
        mes = normalize_mes_texto(mes_txt)
        if mes:
            norm = normalize_fecha(d, mes, y)
            if norm: return norm
    for m in P.RE_FECHA_NUM.finditer(text):
        d, mo, y = m.groups()
        norm = normalize_fecha(d, mo, y)
        if norm: return norm
    for m in P.RE_MES_ANO.finditer(text):
        mes_txt, y = m.groups()
        mes = normalize_mes_texto(mes_txt)
        if mes:
            norm = normalize_fecha(1, mes, y)
            if norm: return norm
    m_ano = re.search(r"\b(?:a[ñn]o\s+(?:de\s+)?)(19\d{2}|20\d{2})\b", text, re.IGNORECASE)
    if m_ano:
        return normalize_fecha(1, 1, m_ano.group(1))
    return None

def _extract_medico(text: str) -> Optional[str]:
    lines = _get_logical_lines(text)
    for line in lines[-10:]:
        m = re.search(r"(?:atte\.?|firma|atentamente|m[eé]dico\s+tratante)?\s*\b(dr[a]?\.?\s+[a-záéíóúñ\.\s]{3,40})", line, re.IGNORECASE)
        if m:
            raw = m.group(1).strip()
            clean = re.sub(r"\s+", " ", raw).strip(" .,-")
            if len(clean) > 5 and not any(w in clean.lower() for w in ["paciente", "informe", "consulta", "estudio", "evaluación"]):
                # Normalizar prefijo Dr. / Dra.
                clean = re.sub(r"^(dr[a]?)\b\.?\s*", r"\1. ", clean, flags=re.IGNORECASE)
                return clean
    return None

# --- DATOS PACIENTE ---

def _extract_paciente_nombre(text: str) -> Optional[str]:
    lineas = [l.strip() for l in text.replace("\r\n", "\n").replace("\r", "\n").split("\n") if l.strip()]
    label_patterns = [
        r"(?:^|\s)(?:paciente\s*:|(?:nombres?(?:\s*/\s*s|\(s\))?\s*(?:y\s*)?apellidos?(?:\s*/\s*s|\(s\))?|apellidos?(?:\s*/\s*s|\(s\))?\s*(?:y\s*)?nombres?(?:\s*/\s*s|\(s\))?|nombres?(?:\s*/\s*s|\(s\))?|apellidos?(?:\s*/\s*s|\(s\))?)\s*[:\.])[ \t]*(.+)$",
    ]
    for linea in lineas[:30]:
        for pat in label_patterns:
            m = re.search(pat, linea, flags=re.IGNORECASE)
            if m:
                clean_name = sanitize_patient_name(m.group(1))
                if clean_name:
                    return clean_name

    # Patrones de carta/nota administrativa con nombre propio capitalizado tras "la/el paciente" o "Sr./Sra."
    _tok = r"(?!DNI\b|D\.N\.I\b|Documento\b|Edad\b|Talla\b|Peso\b|Tel\b|HC\b|OS\b|Obra\b|Afiliado\b)[A-ZÁÉÍÓÚÑ][a-záéíóúñ\.]*\b"
    inline_patterns = [
        rf"(?i:\b(?:el|la|al|del)\s+paciente)[ \t]+({_tok}(?:(?:[\s,\-]+(?:de|del|la|las|los)\b)*[\s,\-]+{_tok}){{1,5}})",
        rf"(?i:\b(?:sr\.|sra\.))[ \t]+({_tok}(?:(?:[\s,\-]+(?:de|del|la|las|los)\b)*[\s,\-]+{_tok}){{1,5}})",
    ]
    for linea in lineas[:25]:
        for pat in inline_patterns:
            for m in re.finditer(pat, linea):
                clean_name = sanitize_patient_name(m.group(1))
                if clean_name:
                    return clean_name

    # Fallback sin etiqueta solo para líneas estrictamente en Title Case / mayúsculas (evita frases como "Se adjunta")
    _name_connectors = {"de", "del", "la", "las", "los", "y"}
    for linea in lineas[:10]:
        clean_name = sanitize_patient_name(linea)
        if clean_name:
            toks = [t.strip(".,-") for t in clean_name.split() if t.strip(".,-")]
            if all(t[0].isupper() or t.lower() in _name_connectors for t in toks):
                return clean_name
    return "Paciente Desconocido"

# ESTA ES LA FUNCIÓN QUE CORREGIMOS PARA QUE ENCUENTRE EL DNI
def _extract_dni(text: str) -> Optional[str]:
    lineas = _get_logical_lines(text)
    
    # Patrones más agresivos para encontrar el DNI en cualquier parte
    patterns = [
        r"DNI\s*[:\.\-]*\s*(\d{1,2}[\.,]?\d{3}[\.,]?\d{3})", # DNI explícito (ej: 29.371.624 o DNI.: 26.489.489)
        r"(?:Documento|Doc)\s*[:\.\-]?\s*([\d\.]+(?:\s*\d)?)",
        r"(?:HC|H\.C\.|Historia Cl[ií]nica)\s*[:\.\-]?\s*([\d\.]+)",
        r"\bDNI\b.*?(\d{7,8})" # DNI mencionado en medio de texto
    ]
    
    for linea in lineas[:60]: # Buscamos en las primeras 60 líneas
        for pat in patterns:
            m = re.search(pat, linea, flags=re.IGNORECASE)
            if m:
                dni_limpio = re.sub(r"[^\d]", "", m.group(1))
                if 6 <= len(dni_limpio) <= 8:
                    return dni_limpio
    return None

def _clean_section_content(raw_content: str) -> str:
    """Elimina metadatos administrativos de cabecera y subtítulos internos sobrantes de los bloques clínicos."""
    if not raw_content:
        return ""
    
    cleaned = raw_content
    # 1. Remover patrones de teléfono explícitos (e.g. Teléfono: 482-9468)
    cleaned = re.sub(r"(?i)\b(?:tel[eé]fono|tel|celular|cel)\s*[:\.]?\s*[\d\s\-\(\)\/\+]+", "", cleaned)
    
    # 2. Remover cabeceras y subtítulos de sección sobrantes (e.g. principales:, personales:, según refiere:)
    cleaned = re.sub(r"^(?:[\d\s/\.:\-]*)(?:s[ií]?ntomas(?:\s+principales)?|motivo de consulta|enfermedad actual|anamnesis|antecedentes?|antecedentes?\s+(?:personales|familiares|patol[oó]?gicos|destacables?|relevantes?)|agrupaci[oó]?n sindr[oó]?mica|examen\s+(?:f[ií]?sico[- ]neurol[oó]?gico|f[ií]?sico|neurol[oó]?gico)|rasgos\s+semiol[oó]?gicos|evoluci[oó]?n|comentarios?|observaciones|principales|personales|familiares|destacables?|relevantes?|seg[uú]n refiere)?\s*[:\.\-/]*\s*", "", cleaned, flags=re.IGNORECASE)
    
    lines = []
    for line in cleaned.split("\n"):
        stripped = line.strip()
        # Limpiar prefijos de subtítulo interno al inicio de línea
        stripped = re.sub(r"^(?:principales|personales|familiares|destacables?|relevantes?|seg[uú]n refiere)\s*[:\.\-/]*\s*", "", stripped, flags=re.IGNORECASE)
        if stripped:
            lines.append(stripped)
            
    return "\n".join(lines).strip()

def _extract_datos_extra_paciente(text: str) -> Dict[str, Optional[str]]:
    data = {"fecha_nacimiento": None, "obra_social": None, "nro_afiliado": None, "telefono": None}
    
    m_fn = re.search(r"(?:nacimiento|f\. nac|nac)\s*[:\.\-]?\s*([\d]{1,2}[/\-][\d]{1,2}[/\-][\d]{2,4})", text, re.IGNORECASE)
    if m_fn:
        try:
            partes = re.split(r"[/\-]", m_fn.group(1))
            if len(partes) == 3:
                d, m, y = partes
                data["fecha_nacimiento"] = normalize_fecha(d, m, y)
        except: pass
        
    m_os = re.search(r"(?:obra social|o\.s\.|cobertura)\s*[:\.][ \t]*([^:\n\r]+)", text, re.IGNORECASE)
    if m_os:
        raw = m_os.group(1).strip()
        clean = re.split(r"(?i)\s+(?:n[ro°º\.]+(?:\s*de)?|afiliado|socio|credencial|beneficiario|plan|tel|direcci[oó]n)", raw)[0].strip()
        clean = re.sub(r"(?i)[\s.,\-_Nº°]+$", "", clean).strip()
        norm_os = normalize_obra_social(clean)
        if norm_os:
            data["obra_social"] = norm_os
    else:
        m_sres = re.search(r"(?:sres\.?|se[ñn]ores|a\s+la\s+obra\s+social|sr\s+director\s+de)\s*[:\.]?\s*(IOMA|OSDE|PAMI|Swiss\s+Medical|Galeno|Medif[eé]|OSECAC|OMINT|Medicus|IAPOS|DOSEP|UP|Sancor\s+Salud)\b", text, re.IGNORECASE)
        if m_sres:
            data["obra_social"] = normalize_obra_social(m_sres.group(1))

    m_af = re.search(r"(?:n[ro°º\.]?\s*de\s*)?afiliado(?:\s*n[ro°º\.]*)?\s*[:\.]?[ \t]*([^\n\r]+)", text, re.IGNORECASE)
    if m_af:
        raw_af = m_af.group(1).strip()
        clean_af = re.split(
            r"(?i)\s+(?:tel[eé]fono|tel|celular|cel|direcci[oó]n|dni|f\.?\s*nac|plan|cobertura|edad|con|que|quien|diagnostico|diagn[oó]stico|presenta|posee|tiene|solicita|es\b|se\b|del\b|para\b|por\b)\b",
            raw_af,
        )[0].strip()
        clean_af = re.sub(r"^[\s:.\-_]+|[\s:.\-_.,;]+$", "", clean_af)
        clean_af = re.sub(r"\s+", " ", clean_af)
        if (
            clean_af
            and len(clean_af) <= 35
            and sum(ch.isdigit() for ch in clean_af) >= 3
            and not re.match(r"^[-_.\s]+$", clean_af)
            and not re.match(r"^(?:no\s+posee|sin\s+n[uú]mero)$", clean_af, re.IGNORECASE)
        ):
            data["nro_afiliado"] = clean_af

    m_tel = re.search(r"(?:tel[eé]fono|tel|celular|cel)\s*[:\.]?\s*([\d\s\-\(\)\/\+]{6,20})", text, re.IGNORECASE)
    if m_tel:
        tel_raw = re.sub(r"[^\d]", "", m_tel.group(1)).strip()
        if len(tel_raw) >= 6:
            data["telefono"] = tel_raw
    else:
        m_tel2 = re.search(r"\b(?:-\d{6,10}|\d{2,4}-\d{6,8})\b", text)
        if m_tel2:
            data["telefono"] = re.sub(r"[^\d]", "", m_tel2.group(0))
        
    return data

# --- TRATAMIENTOS ---

def _extract_tratamientos_bloque(text: str) -> List[Dict[str, Any]]:
    entries = []
    lines = _get_logical_lines(_clean_text(text))

    farmacos_patterns = [
        (r"Interfer[oó]?n\s*beta[\s\-]*1a", "Interferón Beta-1a"),
        (r"Rebif", "Interferón Beta-1a"),
        (r"Blastofer[oó]?n", "Interferón Beta-1a"),
        (r"Avonex", "Interferón Beta-1a"),
        (r"Inmunomas", "Interferón Beta-1a"),
        (r"Plegridy", "Interferón Beta-1a"),
        (r"Interfer[oó]?n\s*beta[\s\-]*1b", "Interferón Beta-1b"),
        (r"Betafer[oó]?n|Betafe\b|Extavia", "Interferón Beta-1b"),
        (r"Interfer[oó]?n", "Interferón"), 
        (r"Glatiramer", "Acetato de Glatiramer"), 
        (r"Copol[ií]?mero(?:\s*[\-1I])?", "Acetato de Glatiramer"),
        (r"Copaxone", "Acetato de Glatiramer"),
        (r"Escadra", "Acetato de Glatiramer"),
        (r"Polirrast", "Acetato de Glatiramer"),
        (r"\bCop[\s\-]*[1I]\b", "Acetato de Glatiramer"),
        (r"Fingolimod", "Fingolimod"), 
        (r"Gilenya", "Fingolimod"),
        (r"Lebrina", "Fingolimod"),
        (r"Fibroneurina", "Fingolimod"), 
        (r"Natalizumab", "Natalizumab"), 
        (r"Tysabri", "Natalizumab"),
        (r"Ocrelizumab", "Ocrelizumab"), 
        (r"Ocrevus", "Ocrelizumab"),
        (r"Rituximab", "Rituximab"), 
        (r"Teriflunomida", "Teriflunomida"), 
        (r"Aubagio", "Teriflunomida"),
        (r"Dimetil(?:\s*fumarato)?", "Dimetil Fumarato"), 
        (r"Tecfidera", "Dimetil Fumarato"),
        (r"Dimeful", "Dimetil Fumarato"),
        (r"Lemtrada", "Alemtuzumab"), 
        (r"Alemtuzumab", "Alemtuzumab"),
        (r"Mavenclad", "Cladribina"), 
        (r"Cladribina", "Cladribina"),
        (r"Siponimod", "Siponimod"),
        (r"Mayzent", "Siponimod"),
        (r"Ozanimod", "Ozanimod"),
        (r"Zeposia", "Ozanimod"),
        (r"Pregabal[ií]n[a]?", "Pregabalina"),
        (r"Gabapent[ií]n[a]?", "Gabapentina"),
        (r"\bBaclofen[o]?\b", "Baclofeno"),
        (r"Fampiridina", "Fampiridina"),
        (r"Datizic", "Fampiridina"),
        (r"Fampyra", "Fampiridina"),
        (r"4-?Aminopiridina", "Fampiridina"),
        (r"\b4-?AP\b", "Fampiridina"),
        (r"Azatioprina|Imuran", "Azatioprina"),
        (r"Betanecol|Miotonachol|Mitonachol", "Betanecol"),
        (r"Modafinil[o]?|Visper", "Modafinilo"),
        (r"Oxibutinin[a]?", "Oxibutinina"),
        (r"Ditropan", "Oxibutinina"),
        (r"Paroxetin[a]?", "Paroxetina"),
        (r"Aropax|Tiarix|Meplar", "Paroxetina"),
        (r"Kinesiolog[ií]?a|kinesioterapia|kin[eé]sic[oa]", "Kinesiología"),
        (r"Terapia\s*Ocupacional", "Terapia Ocupacional"),
        (r"Acompañante\s*Terap[eé]utico", "Acompañante Terapéutico"),
        (r"Cuidador", "Acompañante Terapéutico")
    ]

    brands_map = {
        'rebif': 'Rebif', 'avonex': 'Avonex', 'blastoferon': 'Blastoferón',
        'inmunomas': 'Inmunomas', 'plegridy': 'Plegridy', 'betaferon': 'Betaferón',
        'betafe': 'Betaferón', 'extavia': 'Extavia', 'copaxone': 'Copaxone',
        'escadra': 'Escadra', 'polirrast': 'Polirrast', 'gilenya': 'Gilenya',
        'lebrina': 'Lebrina', 'fibroneurina': 'Fibroneurina', 'aubagio': 'Aubagio',
        'tecfidera': 'Tecfidera', 'dimeful': 'Dimeful', 'tysabri': 'Tysabri',
        'ocrevus': 'Ocrevus', 'lemtrada': 'Lemtrada', 'mavenclad': 'Cladribina',
        'mayzent': 'Mayzent', 'zeposia': 'Zeposia', 'fampyra': 'Fampyra',
        'datizic': 'Datizic', 'imuran': 'Imuran', 'miotonachol': 'Miotonachol',
        'mitonachol': 'Miotonachol', 'visper': 'Visper', 'lioresal': 'Lioresal',
        'neurontin': 'Neurontin', 'ditropan': 'Ditropan', 'aropax': 'Aropax',
        'tiarix': 'Tiarix', 'meplar': 'Meplar'
    }
    
    # Dividir oraciones compuestas en cláusulas clínicas por conectores temporales, de adición (+) o de cambio terapéutico
    clausulas = []
    in_bibliografia = False
    for l in lines:
        low_line = l.lower().strip()
        if re.search(r"^(?:bibliograf[ií]a|referencias)\b", low_line):
            in_bibliografia = True
            continue
        if in_bibliografia:
            if re.search(r"^(?:solicito|plan|tratamiento|diagn[oó]?stico|atte|firma|examen)\b", low_line):
                in_bibliografia = False
            else:
                continue

        # Descartar citas bibliográficas individuales de literatura médica o ensayos clínicos
        if re.search(r"\b(?:trial\s+group|placebo-controlled|randomized|n\s+engl\s+j\s+med|ectrims|actrims|et\s+al\.?)\b", low_line):
            continue

        # Delimitar también por conectores explicativos / causales con o sin paréntesis (ej: "(ya que...", "debió pasar a")
        partes = re.split(
            r'(?:;\s*|\.\s+(?=[A-ZÁÉÍÓÚÑ"\(])|\s*\+\s*|(?:\s*[,;\(]\s*|\s*,\s*)(?=(?i:ya\s+que\b|pues\b|dado\s+que\b|debido\s+a\s+que\b|porque\b))|\s*(?:,|y|\bque\b)?\s*(?=(?i:(?:poco\s+despu[eé]s|luego|posteriormente|m[aá]s\s+tarde|inici[oó]|comenz[oó]|cambi[oó]|rot[oó]|actualmente|hasta\s+la\s+fecha|se\s+indica|se\s+solicita|(?:debe|debi[oó])\s+(?:cambiar|rotar|pasar)\b|pase\s+a\b|cambio\s+a\b|(?:oblig[oó]|obliga)\s+(?:al?\s+|a\s+un\s+)?(?:pase|cambio|rotaci[oó]n)\b))))',
            l
        )
        for p in partes:
            if not p.strip():
                continue
            # Si una cláusula contiene un conector pasivo de reemplazo/rotación ("reemplazado por Y", "rotado a Y"),
            # conservar el predicado con el fármaco previo (para marcarlo Suspendido) e iniciar nueva cláusula con Y.
            p_sep = re.sub(
                r'(\b(?:reemplazad[oa]|sustituid[oa]|cambiad[oa])\s+por|\brotad[oa]\s+a)\s+',
                r'\1\n',
                p,
                flags=re.IGNORECASE,
            )
            for sp in p_sep.splitlines():
                if sp.strip():
                    clausulas.append(sp.strip())

    for clausula in clausulas:
        low = clausula.lower()
        if any(sec in low for sec in ["bibliografía", "bibliografia", "referencias"]):
            continue

        # Descartar menciones de fármacos en contexto explícitamente negativo, alternativo descartado o contraindicado
        # (ej: "la otra terapia oral como Fingolimod... no es aceptado por la paciente")
        if re.search(r"\b(?:no\s+(?:es\s+)?aceptad[oa]|descartad[oa]|contraindicad[oa]|no\s+(?:se\s+)?indica|no\s+(?:se\s+)?aconseja)\b", low):
            continue

        # Encontrar todas las menciones de fármacos en esta cláusula con sus posiciones
        matches_en_linea = []
        for patron, nombre_mol in farmacos_patterns:
            for m in re.finditer(patron, clausula, re.IGNORECASE):
                matches_en_linea.append((m.start(), m.end(), nombre_mol, m.group(0)))

        if not matches_en_linea:
            continue

        # Ordenar menciones por posición en la cláusula
        matches_en_linea.sort(key=lambda x: x[0])
        
        # Eliminar fármacos duplicados o solapados en el mismo span (ej. "Blastoferón" e "Interferón", o "Fingolimod" y "Gilenya")
        dedup_matches = []
        last_end = -1
        seen_moleculas = set()
        for start, end, nombre_mol, matched_text in matches_en_linea:
            if start >= last_end and nombre_mol not in seen_moleculas:
                dedup_matches.append((start, end, nombre_mol, matched_text))
                last_end = end
                seen_moleculas.add(nombre_mol)

        # Descartar enumeraciones parentéticas de clase terapéutica (>=3 fármacos en un mismo paréntesis, ej: "(Avonex, Betaferon, Copaxone y Rebif)")
        if len(dedup_matches) >= 3:
            paren_spans = [m.span() for m in re.finditer(r"\([^)]+\)", clausula)]
            filtered_matches = []
            for item in dedup_matches:
                s_idx, e_idx = item[0], item[1]
                en_enum = False
                for p_start, p_end in paren_spans:
                    if p_start <= s_idx and e_idx <= p_end:
                        count_in_paren = sum(1 for x in dedup_matches if p_start <= x[0] and x[1] <= p_end)
                        if count_in_paren >= 3:
                            en_enum = True
                            break
                if not en_enum:
                    filtered_matches.append(item)
            dedup_matches = filtered_matches

        for start, end, nombre_mol, matched_text in dedup_matches:
            clausula_low = clausula.lower()

            # Dosis (priorizar dosis total expresada con '=', 'total', 'dosis diaria')
            dosis = None
            m_tot = re.search(r"(?:=\s*|total(?:\s+de)?\s*|dosis\s+diaria(?:\s+de)?\s*)(\d+[\.,]?\d*)\s*(mg|mcg|µg|g|gr|ml|mui|millones\s*(?:de\s*)?ui|ui)\b", clausula, re.IGNORECASE)
            if m_tot:
                dosis = f"{m_tot.group(1)} {m_tot.group(2)}"
            else:
                m_dosis = re.search(r"(\d+[\.,]?\d*)\s*(mg|mcg|µg|g|gr|ml|mui|millones\s*(?:de\s*)?ui|ui)\b", clausula, re.IGNORECASE)
                if m_dosis:
                    dosis = f"{m_dosis.group(1)} {m_dosis.group(2)}"

            # Frecuencia con límites de palabra para evitar colisiones (ej. mes dentro de semestre o cajas/mes de farmacia)
            frecuencia = None
            is_dispensing_mes = bool(re.search(r"\b(?:comp(?:rimidos?)?|c[aá]ps(?:ulas?)?|envases?|cajas?|frascos?)\s*/\s*mes\b", clausula_low))
            has_diario = bool(re.search(r"(?:\b(?:diari[oa]s?|diariamente|por\s+d[ií]a|cada\s+d[ií]a|al\s+d[ií]a|c/\s*24\s*hs?|\d+\s*(?:veces|tomas|amp(?:ollas?)?|jeringas?|comp(?:rimidos?)?|c[aá]ps(?:ulas?)?|inyecc(?:iones?)?|aplic(?:aciones?)?|dosis)?\s*(?:al|por)\s*d[ií]a)\b|/\s*d[ií]a\b|\b\d+\s*(?:mg|mcg|grs?|g)\.?\s+d[ií]a\b)", clausula_low))

            if re.search(r"(?:\b(?:cada\s+6\s*hs?|c/\s*6\s*hs?|(?:4|cuatro)\s*(?:veces|tomas|comp(?:rimidos?)?|c[aá]ps(?:ulas?)?)?\s*(?:al|por|/\s*)\s*d[ií]a)\b|c/\s*6\s*hs?\b)", clausula_low):
                frecuencia = "Cada 6 horas"
            elif re.search(r"(?:\b(?:cada\s+8\s*hs?|c/\s*8\s*hs?|(?:3|tres)\s*(?:veces|tomas|comp(?:rimidos?)?|c[aá]ps(?:ulas?)?)?\s*(?:al|por|/\s*)\s*d[ií]a)\b|c/\s*8\s*hs?\b)", clausula_low):
                frecuencia = "Cada 8 horas"
            elif re.search(r"(?:\b(?:cada\s+12\s*hs?|c/\s*12\s*hs?|(?:2|dos)\s*(?:veces|tomas|comp(?:rimidos?)?|c[aá]ps(?:ulas?)?)?(?:\s+de\s+[^\/]+)?\s*(?:al|por|/\s*)\s*d[ií]a)\b|c/\s*12\s*hs?\b)", clausula_low):
                frecuencia = "Cada 12 horas"
            elif re.search(r"(?:\b(?:semanal(?:es)?|por\s+semana|a\s+la\s+semana|cada\s+semana|\d+\s*(?:d[ií]as?|veces|amp(?:ollas?)?|jeringas?|comp(?:rimidos?)?|c[aá]ps(?:ulas?)?|inyecc(?:iones?)?|aplic(?:aciones?)?|dosis)?\s*(?:por\s+|/\s*)s(?:em(?:ana)?)?|\d+\s*(?:d[ií]as?|veces|amp(?:ollas?)?|jeringas?|comp(?:rimidos?)?|c[aá]ps(?:ulas?)?|inyecc(?:iones?)?|aplic(?:aciones?)?|dosis)?\s*(?:por\s+semana|a\s+la\s+semana|semanal(?:es)?|(?:a\s+la\s+|por\s+)?sem(?:ana)?|\s+semanales?))\b|/\s*s(?:em(?:ana)?)?\b)", clausula_low):
                frecuencia = "Semanal"
            elif not (is_dispensing_mes and has_diario) and re.search(r"(?:\b(?:mensual(?:es)?|por\s+mes|al\s+mes|cada\s+mes)\b|/\s*mes\b)", clausula_low):
                frecuencia = "Mensual"
            elif has_diario:
                frecuencia = "Diario"

            # Estado, fin y motivo dentro de la cláusula
            is_opposed_suspension = bool(re.search(
                r"\b(?:no|sin|evitar|desaconsejo|sugiero\s+no|proponen|pretenden|intentan)\s+(?:suspender|discontinuar|interrumpir)\b",
                clausula_low,
            ))
            is_prescribed_new = bool(re.search(
                r"\b(?:se\s+indica|se\s+solicita|solicito|solicita|receto|prescribe|prescribo|uso\s+inmediato|debe\s+(?:pasar|cambiar|iniciar|rotar))\b",
                clausula_low,
            ))
            is_explicit_active = is_opposed_suspension or bool(re.search(r"\b(?:inicia|iniciar|inicio\s+de|comienza|comenzar|se\s+indica|se\s+solicita|solicito|solicita|receto|prescribe|prescribo|uso\s+inmediato|actualmente|contin[uú]a|mantiene|continuidad(?:\s+terap[eé]utica)?)\b", clausula_low))
            is_explicit_suspended = (not is_opposed_suspension) and bool(
                any(neg in clausula_low for neg in ["hasta", "suspende", "suspendio", "suspendió", "previo", "rotar", "discontinuar", "inicialmente", "recibio", "recibió", "abandono", "abandonó", "abandonar", "interrumpio", "interrumpió", "interrumpir", "dejo", "dejó"])
                or re.search(r"\b(?:recibir|recibi[oó]|a\s+pesar\s+de\s+(?:recibir|tratamiento)|ven[ií]a\s+recibiendo|tratamiento\s+anterior|medicaci[oó]n\s+anterior|terapia\s+anterior|abandon[oó]|abandonar|dej[oó]\s+(?:de\s+tomar|el\s+tratamiento)?|interrumpi[oó]|interrumpir|(?:reemplazad[oa]|sustituid[oa]|cambiad[oa])\s+por|rotad[oa]\s+a)\b", clausula_low)
                or re.search(r"\b(?:sin\s+respuesta|falta\s+de\s+respuesta|escasa\s+eficacia|falla\s+terap[eé]utic[oa]|fracaso|intolerancia|no\s+tolera|ya\s+no|no\s+puede\s+esperarse|continu[oó]\s+brotando|sigui[oó]\s+brotando|nuevos?\s+brotes?|nuevas?\s+reca[íi]das?|increment[oó]\s+(?:su\s+)?discapacidad|cambiar\s+la\s+terapia|cambio\s+de\s+terapia|obliga\s+a\s+(?:un\s+)?cambio|cambio\s+urgente)\b", clausula_low)
            )

            is_rotation_away = bool(re.search(r"\b(?:debe\s+(?:cambiar|rotar|pasar)|pase\s+a|cambio\s+a|obliga\s+a\s+(?:un\s+)?cambio|cambio\s+urgente|(?:reemplazad[oa]|sustituid[oa]|cambiad[oa])\s+por|rotad[oa]\s+a)\b", clausula_low))

            estado = "Activo"
            fin = None
            motivo = None

            m_hasta = re.search(r"\bhasta\s+(?!la\s+fecha\b|el\s+presente\b|el\s+d[ií]a\s+de\s+hoy\b|hoy\b)(?:(?:que\s+|el\s+|la\s+|su\s+)?[^\.,;]*?\b(?:del?\s+)?(?:a[ñn]o\s+(?:de\s+)?)?([a-z]+\s+de\s+\d{4}|\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}|\b\d{4}\b)|([^\s\.,;]+(?:\s+de\s+[^\s\.,;]+)?))", clausula_low)
            if m_hasta:
                fecha_str = m_hasta.group(1) or m_hasta.group(2)
                fin = _find_fecha(fecha_str)

            has_hasta_termination = bool(fin or m_hasta)

            if (is_explicit_suspended and not is_explicit_active) or has_hasta_termination:
                if is_rotation_away or has_hasta_termination or not re.search(r"\b(?:hasta\s+la\s+fecha|actualmente|en\s+curso|contin[uú]a|sigue)\b", clausula_low):
                    estado = "Suspendido"

            if estado == "Suspendido":
                m_motivo = re.search(r"\b(?:motivo|debido a|a causa de|por causa de|suspendid[oa]\s+(?:por|debido\s+a|a\s+causa\s+de)|(?:abandon[oó]|suspendi[oó]|interrumpi[oó]|dej[oó])\s+(?:por|al|debido\s+a))\s*[:\.]?\s*([^,\.;\n]+)", clausula_low)
                if m_motivo:
                    motivo = m_motivo.group(1).strip()
                elif re.search(r"\b(?:inyectof[oó]bi\w*|fobia\s+a\s+las?\s+inyecci\w*|hartazgo\s+(?:en\s+los\s+sitios\s+de|de\s+las)?\s+aplicaci\w*)\b", clausula_low):
                    motivo = "Inyectofobia / Dificultad de aplicación"
                elif re.search(r"\b(?:por\s+decisi[oó]n\s+(?:propia|personal)|seg[uú]n\s+(?:su\s+)?propia\s+decisi[oó]n|decisi[oó]n\s+del\s+paciente|abandono\s+voluntario)\b", clausula_low):
                    motivo = "Decisión propia del paciente / Abandono voluntario"
                elif re.search(r"\b(?:por\s+)?(falta\s+de\s+(?:respuesta|eficacia)|fall[oa]\s+terap[eé]utic[oa][^\.,;]*|intolerancia[^\.,;]*|efectos?\s+adversos?[^\.,;]*|ineficacia|progresi[oó]n|toxicidad)\b", clausula_low):
                    m_p = re.search(r"\b(?:por\s+)?(falta\s+de\s+(?:respuesta|eficacia)|fall[oa]\s+terap[eé]utic[oa][^\.,;]*|intolerancia[^\.,;]*|efectos?\s+adversos?[^\.,;]*|ineficacia|progresi[oó]n|toxicidad)\b", clausula_low)
                    motivo = m_p.group(1).strip()
                elif re.search(r"\b(?:continu[oó]\s+brotando|sigui[oó]\s+brotando|increment[oó]\s+(?:su\s+)?discapacidad|nuevos?\s+brotes?|nuevas?\s+reca[íi]das?)\b", clausula_low):
                    motivo = "Falta de respuesta / Progresión"
            if motivo:
                motivo = re.sub(r'["“”\'\(\)]+', '', motivo).strip()
                motivo = re.sub(r'\s*(?:del?\s+)?(?:a[ñn]o\s+(?:de\s+)?)?\d{4}$', '', motivo).strip()
                motivo = re.sub(r"^(?:el|la|los|las|un|una|que|de|al|l)\s+", "", motivo, flags=re.IGNORECASE).strip()

            # Descartar fechas que pertenezcan a menciones de estudios o RMN en la cláusula, y fechas tras 'hasta'
            clausula_sin_estudios = re.sub(r'\b(?:rmn|resonancia|tac|eeg|laboratorio|an[aá]lisis|control|reciente|[uú]ltim[ao])\b[^,\.;\(\)]*[:\s]*\(?\s*\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}', '', clausula, flags=re.IGNORECASE)
            clausula_para_inicio = re.sub(r'\bhasta\b.*', '', clausula_sin_estudios, flags=re.IGNORECASE) if fin else clausula_sin_estudios
            fecha_inicio = None
            m_desde = re.search(r'\b(?:desde|inici[oó]|comenz[oó]|a\s+partir\s+de)\s+([^\s,;]+(?:\s+de\s+[^\s,;]+)?)', clausula_para_inicio, re.IGNORECASE)
            if m_desde:
                fecha_inicio = _find_fecha(m_desde.group(1))
            if not fecha_inicio and re.search(r'\b(?:inici\w*|comenz\w*|desde)\b', clausula_para_inicio, re.IGNORECASE):
                fecha_inicio = _find_fecha(clausula_para_inicio)
            if fecha_inicio and fin and fecha_inicio == fin:
                fecha_inicio = None

            matched_brand = None
            brands_by_molecule = {
                "Interferón Beta-1a": [("rebif", "Rebif"), ("blastofer", "Blastoferón"), ("avonex", "Avonex"), ("inmunomas", "Inmunomas"), ("plegridy", "Plegridy")],
                "Interferón Beta-1b": [("betafer", "Betaferón"), ("betafe", "Betaferón"), ("extavia", "Extavia")],
                "Acetato de Glatiramer": [("copaxone", "Copaxone"), ("escadra", "Escadra"), ("polirrast", "Polirrast")],
                "Fingolimod": [("gilenya", "Gilenya"), ("lebrina", "Lebrina"), ("fibroneurina", "Fibroneurina")],
                "Teriflunomida": [("aubagio", "Aubagio")],
                "Dimetil Fumarato": [("tecfidera", "Tecfidera"), ("dimeful", "Dimeful")],
                "Natalizumab": [("tysabri", "Tysabri")],
                "Ocrelizumab": [("ocrevus", "Ocrevus")],
                "Alemtuzumab": [("lemtrada", "Lemtrada")],
                "Cladribina": [("mavenclad", "Cladribina")],
                "Siponimod": [("mayzent", "Siponimod")],
                "Ozanimod": [("zeposia", "Ozanimod")],
                "Fampiridina": [("fampyra", "Fampyra"), ("datizic", "Datizic")],
                "Azatioprina": [("imuran", "Imuran")],
                "Betanecol": [("miotonachol", "Miotonachol"), ("mitonachol", "Miotonachol")],
                "Modafinilo": [("visper", "Visper")],
                "Baclofeno": [("lioresal", "Lioresal")],
                "Gabapentina": [("neurontin", "Neurontin")],
                "Oxibutinina": [("ditropan", "Ditropan")],
                "Paroxetina": [("aropax", "Aropax"), ("tiarix", "Tiarix"), ("meplar", "Meplar")]
            }
            if nombre_mol in brands_by_molecule:
                for b_key, b_val in brands_by_molecule[nombre_mol]:
                    if b_key in matched_text.lower() or b_key in clausula_low:
                        matched_brand = b_val
                        break
            if not matched_brand:
                for b_key, b_val in brands_map.items():
                    if b_key in matched_text.lower():
                        matched_brand = b_val
                        break

            mention = {
                "molecula": nombre_mol,
                "droga": matched_brand or nombre_mol,
                "brand": matched_brand,
                "dosis": dosis,
                "frecuencia": frecuencia,
                "estado": estado,
                "is_explicit_active": is_explicit_active,
                "is_prescribed_new": is_prescribed_new and estado == "Activo",
                "inicio": fecha_inicio,
                "fin": fin,
                "motivo_suspension": motivo
            }

            found = False
            for e in entries:
                if e["molecula"] == mention["molecula"]:
                    # Tratamientos de marcas comerciales distintas de la misma molécula se preservan independientes (ej: Avonex y Rebif)
                    if e.get("brand") and mention.get("brand") and e["brand"] != mention["brand"]:
                        continue
                    found = True
                    e["dosis"] = mention["dosis"] or e.get("dosis")
                    e["frecuencia"] = mention["frecuencia"] or e.get("frecuencia")
                    e["inicio"] = mention["inicio"] or e.get("inicio")
                    e["fin"] = mention["fin"] or e.get("fin")
                    e["motivo_suspension"] = mention["motivo_suspension"] or e.get("motivo_suspension")
                    if mention.get("is_prescribed_new"):
                        e["is_prescribed_new"] = True
                    if mention["estado"] == "Suspendido":
                        if not (e.get("is_explicit_active") and not mention.get("motivo_suspension") and not mention.get("fin")):
                            e["estado"] = "Suspendido"
                    elif mention["estado"] == "Activo" and mention["is_explicit_active"]:
                        if not e.get("fin") and not e.get("motivo_suspension"):
                            e["estado"] = "Activo"
                            e["is_explicit_active"] = True
                    if mention.get("brand") and not e.get("brand"):
                        e["droga"] = mention["droga"]
                        e["brand"] = mention["brand"]
                    break
            if not found:
                entries.append(mention)

    # Si coexisten la categoría genérica "Interferón" y una específica ("Interferón Beta-1a" / "Interferón Beta-1b"), consolidar en la específica
    interferon_gen = [e for e in entries if e["molecula"] == "Interferón"]
    interferon_esp = [e for e in entries if e["molecula"] in ("Interferón Beta-1a", "Interferón Beta-1b")]
    if interferon_gen and interferon_esp:
        gen = interferon_gen[0]
        esp = interferon_esp[0]
        for k in ["dosis", "frecuencia", "inicio", "fin", "motivo_suspension"]:
            if not esp.get(k) and gen.get(k):
                esp[k] = gen[k]
        entries = [e for e in entries if e["molecula"] != "Interferón"]

    # En EM no se prescriben dos DMTs simultáneos: si se solicita/rota explícitamente a un nuevo DMT, el DMT previo pasa a Suspendido
    dmt_molecules = {
        "Interferón Beta-1a", "Interferón Beta-1b", "Interferón", "Acetato de Glatiramer",
        "Fingolimod", "Teriflunomida", "Dimetil Fumarato", "Natalizumab", "Ocrelizumab",
        "Alemtuzumab", "Cladribina", "Rituximab", "Ofatumumab", "Siponimod", "Ozanimod",
    }
    active_dmts = [e for e in entries if e["molecula"] in dmt_molecules and e["estado"] == "Activo"]
    if len(active_dmts) >= 2:
        prescribed = [e for e in active_dmts if e.get("is_prescribed_new")]
        non_prescribed = [e for e in active_dmts if not e.get("is_prescribed_new")]
        if prescribed and non_prescribed:
            for e in non_prescribed:
                e["estado"] = "Suspendido"

    res_list = []
    for e in entries:
        res_list.append({
            "molecula": e["molecula"],
            "droga": e.get("droga", e["molecula"]),
            "dosis": e.get("dosis"),
            "frecuencia": e.get("frecuencia"),
            "estado": e.get("estado", "Activo"),
            "inicio": e.get("inicio"),
            "fin": e.get("fin") if e.get("estado") == "Suspendido" else None,
            "motivo_suspension": e.get("motivo_suspension") if e.get("estado") == "Suspendido" else None
        })
    return res_list

def _extract_diagnostico_bloque(text: str) -> Dict[str, Any]:
    res = {"diagnostico": None, "codigo": None, "diagnosticos_diferenciales": []}
    
    # 1. Detectar Neuromielitis Óptica / Enfermedad de Devic (CIE-10: G36.0 / OMS 341)
    has_nmo = bool(re.search(r"\b(?:neuromielitis\s+optica|neuromielitis\s+[oó]ptica|\bnmo\b|enfermedad\s+de\s+devic|enf\.?\s+de\s+devic|devic|oms[\s\.:]*341)\b", text, re.IGNORECASE))
    if has_nmo and not re.search(r"\b(?:descartar|descarte\s+de)\s+(?:nmo|devic)\b", text, re.IGNORECASE):
        res["codigo"] = "G36.0"
        res["diagnostico"] = "Neuromielitis Óptica (Devic)"

    # 2. Detectar código CIE-10 o presencia de EM / G35 / 340 / EMRR / EMSP / EMPP
    has_g35 = bool(re.search(r"\b(?:G35|340|EMRR|EMSP|EMPP|EM[\s\-]*RR|EM[\s\-]*SP|EM[\s\-]*PP|\bEM\b|esclerosis\s+m[uú]?ltiple)\b", text, re.IGNORECASE))
    if has_g35 and not res["diagnostico"]:
        res["codigo"] = "G35"
        res["diagnostico"] = "Esclerosis Múltiple"

    # 3. Diagnóstico principal explícito si no era EM/NMO o si trae etiqueta Diagnóstico:
    m_dx = re.search(r"(?:diagn[oó]?stico(?:\s+principal)?|imp\.?\s*diag\.?)\s*[:\.]\s*([^\n\r]+)", text, re.IGNORECASE)
    if m_dx:
        raw_dx = m_dx.group(1).strip()
        if re.search(r"\b(?:debido\s+a|secundari[oa]\s+a|por\s+causa\s+de|consecuencia\s+de)\s+(?:la\s+)?esclerosis\s+m[uú]?ltiple\b", raw_dx, re.IGNORECASE):
            res["diagnostico"] = "Esclerosis Múltiple"
            res["codigo"] = "G35"
        elif re.search(r"\b(?:debido\s+a|secundari[oa]\s+a|por\s+causa\s+de|consecuencia\s+de)\s+(?:la\s+)?(?:neuromielitis|nmo|devic)\b", raw_dx, re.IGNORECASE):
            res["diagnostico"] = "Neuromielitis Óptica (Devic)"
            res["codigo"] = "G36.0"
        elif not any(w in raw_dx.lower() for w in ["déficit", "onda", "potencial", "rmn", "lcr", "análisis", "excesivo"]):
            if re.search(r"esclerosis m[uú]?ltiple", raw_dx, re.IGNORECASE) and not re.search(r"\b(?:en\s+estudio|descartar|presuntiv[oa])\b|\?", raw_dx, re.IGNORECASE):
                res["diagnostico"] = "Esclerosis Múltiple"
                res["codigo"] = "G35"
            elif not res["diagnostico"]:
                es_en_estudio = bool(re.search(r"\b(?:proceso\s+en\s+estudio|en\s+estudio|a\s+descartar|descartar)\b|\?", raw_dx, re.IGNORECASE))
                clean_raw = re.split(r"\.\s+(?=[A-ZÁÉÍÓÚÑ])", raw_dx)[0].strip(" .-")
                clean_raw = re.sub(
                    r"^(?:(?:adem[aá]s\s+de|sumado\s+a|junto\s+con|aparte\s+de|independientemente\s+de)\s+(?:los?|las?|lo)\s+(?:ya\s+)?(?:mencionad[oa]s?|referid[oa]s?|descript[oa]s?|citad[oa]s?|consignad[oa]s?|detallad[oa]s?)(?:\s+en\s+(?:los?\s+)?(?:antecedentes|apartados?|p[aá]rrafos?|items?)(?:\s+previos?)?)?\s*[,;:\-]\s*|(?:seg[uú]n|como)\s+(?:lo\s+)?(?:ya\s+)?(?:mencionad[oa]|referid[oa]|descript[oa]|expuesto|antedicho)\s*[,;:\-]\s*)",
                    "",
                    clean_raw,
                    flags=re.IGNORECASE,
                ).strip(" .,-?")
                clean_raw = re.sub(r"\b(?:proceso\s+en\s+estudio|en\s+estudio)\b[\s\?\.\-]*$", "", clean_raw, flags=re.IGNORECASE).strip(" .,-?:")
                if len(clean_raw) > 2 and clean_raw.lower() not in ("proceso en estudio", "en estudio"):
                    if es_en_estudio:
                        if clean_raw not in res["diagnosticos_diferenciales"]:
                            res["diagnosticos_diferenciales"].append(clean_raw)
                    else:
                        res["diagnostico"] = clean_raw

    # 4. Fallback de descarte directo de enfermedades
    if not res["diagnostico"]:
        if re.search(r"\besclerosis\s+m[uú]?ltiple\b", text, re.IGNORECASE):
            res["diagnostico"] = "Esclerosis Múltiple"
            res["codigo"] = "G35"
        elif re.search(r"\bs[ií]ndrome\s+cl[ií]nico\s+aislado\b|\bcis\b", text, re.IGNORECASE):
            res["diagnostico"] = "Síndrome Clínico Aislado (CIS)"

    # 4. Diagnósticos Diferenciales / Presuntivos
    raw_dif = _extraer_seccion_inteligente(text, [r"diagn[oó]?sticos?\s+(?:presuntivos?[/\s]*diferenciales?|diferenciales?|presuntivos?)", r"en\s+estudio\s+para\s+descartar", r"descarte\s+de"], [r"comentarios?", r"tratamiento", r"estudios", r"evoluci[oó]?n", r"atte"])
    if raw_dif:
        lines = [line.strip() for line in raw_dif.split("\n") if line.strip()]
        difs = []
        for line in lines:
            if any(w in line.lower() for w in ["proceso en estudio", "diagnósticos presuntivos"]):
                continue
            clean_it = re.sub(r"^\s*-\s*", "", line).strip()
            clean_it = re.sub(r"[\?;\.\,\s\-]+$", "", clean_it).strip()
            if len(clean_it) > 2:
                difs.append(clean_it)
        for d in difs:
            if d not in res["diagnosticos_diferenciales"]:
                res["diagnosticos_diferenciales"].append(d)
        
    return res

def _extract_sintomas_bloque(text: str) -> str:
    raw = _extraer_seccion_inteligente(text, [r"s[ií]?ntomas(?:\s+principales)?", r"motivo de consulta", r"enfermedad actual", r"anamnesis"], [r"antecedentes?", r"examen", r"estudios", r"laboratorio", r"rasgos", r"evoluci[oó]?n", r"diagn[oó]?stico"])
    return _clean_section_content(raw)

def _extract_antecedentes_bloque(text: str) -> Dict[str, str]:
    raw = _extraer_seccion_inteligente(text, [r"antecedentes?", r"historia personal", r"app"], [r"s[ií]?ntomas", r"enfermedad actual", r"agrupaci[oó]?n", r"examen", r"rasgos", r"evoluci[oó]?n", r"estudios"])
    cleaned = _clean_section_content(raw)
    
    pers = []
    fam = []
    in_fam = False
    
    for line in cleaned.split("\n"):
        low = line.lower().strip()
        if "antecedentes familiares" in low or low.startswith("familiares"):
            in_fam = True
            clean_line = re.sub(r"^(?:antecedentes\s+familiares|familiares)(?:\s*,\s*|\s+)?(?:destacables?|relevantes?|patol[oó]?gicos?)?\s*[:\.\-,]*\s*", "", line, flags=re.IGNORECASE).strip()
            if clean_line: fam.append(clean_line)
            continue
        if in_fam:
            fam.append(line.strip())
        else:
            # Si la línea menciona un familiar directo como sujeto clínico (madre, padre, hermano/a, etc.)
            if re.match(r"^(?:la\s+|el\s+)?(?:madre|padre|herman[oa]s?|hij[oa]s?|abuel[oa]s?|t[ií][oa]s?|familiar(?:es)?)\b", low):
                fam.append(line.strip())
            else:
                pers.append(line.strip())
            
    return {
        "antecedentes_personales": "\n".join(pers).strip(),
        "antecedentes_familiares": "\n".join(fam).strip()
    }

def _extract_examen_fisico_bloque(text: str) -> str:
    raw = _extraer_seccion_inteligente(text, [r"examen\s+f[ií]?sico[- ]neurol[oó]?gico", r"examen\s+f[ií]?sico", r"examen\s+neurol[oó]?gico", r"rasgos\s+semiol[oó]?gicos"], [r"estudios", r"rmn", r"diagn[oó]?stico", r"plan", r"evoluci[oó]?n"])
    return _clean_section_content(raw)

def _extract_agrupacion_sindromica(text: str) -> str:
    raw = _extraer_seccion_inteligente(text, [r"agrupaci[oó]?n\s+sindr[oó]?mica", r"s[ií]ndromes?\s*[:\.]"], [r"enfermedad actual", r"s[ií]?ntomas", r"estudios", r"examen", r"diagn[oó]?stico"])
    return _clean_section_content(raw)

def _extract_estudios_bloque(text: str) -> str:
    raw = _extraer_seccion_inteligente(text, [r"estudios", r"laboratorio", r"rmn", r"potenciales"], [r"diagn[oó]?stico", r"comentarios?", r"tratamiento", r"solicito", r"evoluci[oó]?n"])
    return _clean_section_content(raw)

def _extract_comentario_bloque(text: str) -> str:
    raw = _extraer_seccion_inteligente(text, [r"comentarios?\s*m[eé]dicos?", r"comentarios?", r"observaciones", r"nota", r"justificaci[oó]?n"], [r"solicito", r"bibliograf[ií]?a", r"atte", r"firma", r"evoluci[oó]?n\s*:"])
    return _clean_section_content(raw)

def _extract_evolucion_bloque(text: str) -> str:
    raw = _extraer_seccion_inteligente(text, [r"evoluci[oó]?n"], [r"atte", r"dr\.", r"firma", r"bibliograf[ií]?a", r"solicito"])
    return _clean_section_content(raw)

def _extract_puncion(text: str) -> Dict[str, Any]:
    lines = _get_logical_lines(text)
    lcr_clauses = []
    fecha = None
    for line in lines:
        low = line.lower()
        if re.search(r'\b(?:lcr|punci[oó]n\s+lumbar|l[ií]quido\s+c[eé]falo\w*|boc)\b', low):
            lcr_clauses.append(line)
            if not fecha:
                fecha = _find_fecha(line)
            
    if not lcr_clauses:
        return {"realizada": False, "bandas": None}
        
    contexto_lcr = " ".join(lcr_clauses).lower()
    
    # Evaluar si se mencionan específicamente las bandas oligoclonales o BOC
    menciona_boc = any(kw in contexto_lcr for kw in ["bandas", "boc", "isoelectroenfoque", "oligoclonal"])
    
    if "pendiente" in contexto_lcr or "en tr[aá]mite" in contexto_lcr or "en tramite" in contexto_lcr:
        bandas = "Pendiente"
    elif menciona_boc:
        if any(x in contexto_lcr for x in ["positiv", "tipo 2", "tipo ii", "presencia", "(+)"]) or re.search(r'\b(?:bandas|boc)\b.*?\+', contexto_lcr):
            bandas = "Positivas"
        elif any(x in contexto_lcr for x in ["negativ", "tipo 1", "tipo i", "ausencia", "(-)"]):
            bandas = "Negativas"
        else:
            bandas = "No informado"
    else:
        # Se realizó estudio de LCR pero no se evaluaron/reportaron bandas oligoclonales
        bandas = "No informado"
        
    res = {"realizada": True, "bandas": bandas}
    if fecha:
        res["fecha"] = fecha
    return res

def _extract_potenciales(text: str) -> List[Dict[str, Any]]:
    pot_list = []
    lines = _get_logical_lines(text)
    for i, line in enumerate(lines):
        low = line.lower().strip()
        if any(bad in low for bad in ["antecedentes", "comentario", "diagnóstico", "diagnostico"]):
            continue
        if re.search(r"\b(?:pess|pev|pea|potenciales)\b", low):
            fecha = _find_fecha(line)
            if not fecha:
                # Buscar hacia atrás dentro del mismo bloque de potenciales
                for k in range(i - 1, max(-1, i - 4), -1):
                    prev_low = lines[k].lower()
                    if any(bad in prev_low for bad in ["antecedentes", "comentario", "diagnóstico", "diagnostico", "laboratorio", "rmn", "eeg"]):
                        break
                    f_prev = _find_fecha(lines[k])
                    if f_prev:
                        fecha = f_prev
                        break
            
            sub_chunks = re.split(r"(?:;\s*|\.\s+|\s*:\s+)(?=(?:[-\u2013•]?\s*(?:\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}\s*[:\-]\s*)?)?(?:PEA|PEV|PESS|Visual|Tronco|Somato|Auditiv))|(?<=[^-\s\u2013])\s*[-\u2013•](?=\s*(?:PEA|PEV|PESS|Visual|Tronco|Somato|Auditiv))", line, flags=re.IGNORECASE)
            for chunk in sub_chunks:
                chunk_low = chunk.lower().strip()
                if not re.search(r"\b(?:pea|pev|pess)\b|visual|tronco|auditiv|somato", chunk_low):
                    continue
                # Si el chunk solo lista nombres de estudios sin descriptor o hallazgo (ej. "Visuales, Auditivos y SomatoSensitivos"), es un título
                tiene_descriptor = bool(re.search(r'\b(?:conservad\w*|normal\w*|alterad\w*|prolongad\w*|demorad\w*|patol[oó]gic\w*|p100|latencia|onda|miliseg|ms|d[eé]ficit|respuesta)\b', chunk_low))
                es_estudio_individual = bool(re.search(r"\b(?:pea|pev|pess|p100)\b", chunk_low)) or sum(1 for m in ["visual", "tronco", "auditivo", "somato"] if m in chunk_low) <= 1
                if not tiene_descriptor and not es_estudio_individual:
                    continue

                if "inferior" in chunk_low:
                    tipo = "PESS Inferiores"
                elif "superior" in chunk_low:
                    tipo = "PESS Superiores"
                elif "somato" in chunk_low or re.search(r"\bpess\b", chunk_low):
                    tipo = "PESS"
                elif "visual" in chunk_low or re.search(r"\b(?:pev|p100)\b", chunk_low):
                    tipo = "PEV"
                elif "tronco" in chunk_low or "auditiv" in chunk_low or re.search(r"\bpea\b", chunk_low):
                    tipo = "PEA"
                else:
                    tipo = "Potenciales Evocados"
                    
                clean_chunk = chunk.strip("- \u2013\t\r\n.;")
                clean_chunk = re.sub(r"(?i)^potenciales\s+evocados\s*[:\.\-]*\s*", "", clean_chunk).strip("- \u2013\t\r\n.;")
                clean_chunk = re.sub(r"\s+y$", "", clean_chunk).strip()
                if len(clean_chunk) > 4 and not clean_chunk.lower().endswith("de mm"):
                    pot_list.append({
                        "tipo_estudio": tipo,
                        "fecha": _find_fecha(chunk) or fecha,
                        "hallazgos": clean_chunk
                    })
    return pot_list

def _extract_laboratorios(text: str) -> List[Dict[str, Any]]:
    labs = []
    lines = _get_logical_lines(text)
    in_estudios = False
    
    lab_keywords = [
        "lyme", "borrelia", "vdrl", "fta-abs", "ácidos grasos", "acidos grasos", "adrenoleucodistrofia",
        "serología", "serologia", "aqp4", "mog", "ers:", "fan", "rutina", "enzimas musculares",
        "kptt", "lipidograma", "proteinograma", "tiroideo", "tsh", "t3", "t4", "antifosfolipid",
        "anticardiolipin", "inmunocolagenograma", "colagenograma", "anca", "anti-adn", "antinucleares"
    ]
    
    new_study_patterns = [
        r"^[-•\u2013]?\s*(?:rmn|angio-rmn|resonancia|eeg|electroencefalo|ecocardiograma|doppler|potenciales|pess|pev|pea|tac|emg|electromio)\b",
        r"^[-•\u2013]?\s*(?:examen\s+de\s+lcr|punci[oó]n\s+lumbar)\b",
        r"^[-•\u2013]?\s*(?:inmunocolagenograma|colagenograma)\b",
        r"^[-•\u2013]?\s*(?:serolog[ií]a|vih|lyme|borrelia|vdrl|fta-abs)\b",
        r"^[-•\u2013]?\s*(?:[aá]cidos\s+grasos)\b",
        r"^[-•\u2013]?\s*(?:tambi[eé]n\s+se\s+evalu[oó]|evaluaci[oó]n\s+para)\b",
        r"^[-•\u2013]?\s*\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}\s*[:\-]",
        r"^(?:diagn[oó]?sticos?|comentarios?|conclusi[oó]?n|atte|firma|tratamiento)\b"
    ]
    
    i = 0
    while i < len(lines):
        line = lines[i]
        low = line.lower().strip()
        
        if any(hdr in low for hdr in ["estudios realizados", "estudios:", "laboratorios:", "laboratorio:"]):
            in_estudios = True
        if any(hdr in low for hdr in ["diagnósticos", "diagnosticos", "comentario:", "comentarios:", "plan", "tratamiento"]):
            in_estudios = False
            
        if any(bad in low for bad in ["diagnóstico", "diagnostico", "presuntivo", "diferencial", "comentario", "mandatorio", "proceso en estudio", "electromiograf", "eeg", "tac", "ecocardiograma", "rmn", "potenciales", "pess", "pev", "pea", "lcr", "punción lumbar", "puncion lumbar"]):
            i += 1
            continue
            
        has_analytical_res = any(token in low for token in ["1/", "(+)", "(-)", "positi", "negati", "normal", "mg/dl", "gr/dl", "grs/dl", "ifi", "elisa", "vdr", "fan", "ers", "s/p", "t3", "t4", "tsh"])
        fecha = _find_fecha(line)
        
        if in_estudios and (any(kw in low for kw in lab_keywords) or has_analytical_res):
            tipo = (
                "Serología Lyme" if any(k in low for k in ["lyme", "borrelia"]) else
                "Ácidos Grasos Cadena Muy Larga" if any(k in low for k in ["ácidos grasos", "acidos grasos", "adrenoleucodistrofia"]) else
                "Inmunocolagenograma" if any(k in low for k in ["inmunocolagenograma", "colagenograma", "fan", "anca", "antinucleares", "anti-adn"]) else
                "Rutina de Laboratorio" if "rutina" in low else
                "VDRL" if "vdrl" in low and not any(k in low for k in ["lyme", "borrelia"]) else
                "Laboratorio Especial"
            )
            
            resultado = line.strip()
            j = i + 1
            while j < len(lines):
                next_line = lines[j].strip()
                next_low = next_line.lower()
                if any(re.search(pat, next_low) for pat in new_study_patterns):
                    break
                if len(next_line) > 2 and not any(k in next_low for k in ["rmn", "eeg", "ecocardiograma", "potenciales", "lcr"]):
                    resultado += " " + next_line
                    j += 1
                else:
                    break
            i = j - 1
            
            resultado = re.sub(r"^(?:estudios\s+realizados|estudios|laboratorios?)\s*[:\.\-]*\s*", "", resultado, flags=re.IGNORECASE).strip()
            resultado = resultado.strip("- \u2013\t.")
            
            if not any(r["resultado"] == resultado for r in labs):
                labs.append({
                    "estudio": tipo,
                    "fecha": fecha,
                    "resultado": resultado
                })
        i += 1
        
    return labs

def _extract_otros_estudios(text: str) -> List[Dict[str, Any]]:
    otros = []
    lines = _get_logical_lines(text)
    for i, line in enumerate(lines):
        low = line.lower().strip()
        if any(re.search(r'\b' + bad + r'\b', low) for bad in ["antecedentes", "comentario", "tec", "traumatismo", "párrafos"]):
            continue
        if re.search(r"\b(?:eeg|electroencefalograma|ecocardiograma|doppler|tac|tomograf[ií]a|oct|coherencia\s+[oó]ptica|electromiograf[ií]a|emg)\b", low):
            fecha = _find_fecha(line)
            if not fecha and i > 0: fecha = _find_fecha(lines[i-1])
            if "coherencia" in low or re.search(r"\boct\b", low):
                tipo = "OCT"
            elif "eeg" in low or "electroencefalo" in low:
                tipo = "EEG"
            elif "ecocardio" in low:
                tipo = "Ecocardiograma"
            elif "electromio" in low or "emg" in low:
                tipo = "EMG"
            else:
                tipo = "TAC"
            clean_h = line.strip().lstrip("- \u2013\t.")
            clean_h = re.sub(r"^(?:estudios\s+realizados|estudios)\s*[:\.\-]*\s*", "", clean_h, flags=re.IGNORECASE).strip("- \u2013\t.")
            otros.append({
                "tipo": tipo,
                "fecha": fecha,
                "hallazgos": clean_h
            })
    return otros

def _extract_rmn(text: str) -> List[Dict[str, Any]]:
    rmn_list = []
    lineas = _get_logical_lines(text)
    for i, linea in enumerate(lineas):
        low = linea.lower().strip()
        if low in ["estudios rmn:", "estudios rmn", "rmn:", "rmn", "estudios:"]:
            continue
        if any(bad in low for bad in ["eeg:", "ecocardiograma:", "laboratorio:", "potenciales:"]):
            continue
        if re.search(r"^(?:diagn[oó]?sticos?|plan|solicito|conclusi[oó]?n|discusi[oó]?n|bibliograf[ií]?a|atte)\b", low):
            continue
        if re.search(r"^comentarios?\b", low) and not (any(w in low for w in ["rmn", "resonancia"]) and re.search(r"\b(?:\d{1,2}[\/\-]\d{1,2}|realiz[oó]|mostr[oó]|evidenci[oó]|informe|im[aá]genes)\b", low)):
            continue
        if re.search(r"\b(?:se\s+realizar[aá]|a\s+realizar|se\s+posterga|se\s+difiere|(?:debe|conviene|decide|para)\s+postergar\s+(?:el\s+)?estudio|diferir\s+(?:el\s+)?estudio|control\s+por\s+im[aá]genes\s+ante)\b", low):
            continue

        if any(w in low for w in ["rmn", "resonancia", "gadolinio"]) or re.search(r"\b(?:gd|angio-rmn|(?:la\s+)?m[aá]s\s+reciente)\b", low):
            fecha = _find_fecha(linea)
            if not fecha and i > 0:
                prev_low = lineas[i-1].lower()
                if not any(bad in prev_low for bad in ["eeg", "ecocardiograma", "laboratorio", "potenciales"]):
                    fecha = _find_fecha(lineas[i-1])
            
            has_cerebro = bool(re.search(r"\b(?:cerebr\w*|enc[eé]fal\w*|cr[aá]ne\w*)\b", low))
            has_medula = bool(re.search(r"\b(?:cervic\w*|medul\w*|dorsal\w*|lumbar\w*|lumbo\w*|columna\w*|espinal\w*)\b", low))
            if has_cerebro and has_medula:
                tipo_estudio = "RMN Cervical y Cerebro"
            elif has_medula:
                tipo_estudio = "RMN Medular"
            else:
                tipo_estudio = "RMN Cerebro"

            hallazgos = linea.strip()
            # Capturar oraciones continuas de hallazgos
            j = i + 1
            while j < len(lineas):
                next_line = lineas[j].strip()
                next_low = next_line.lower()
                if re.search(r"^[-•\u2013]?\s*(?:(?:las?\s+|el\s+)?(?:[uú]ltim[ao]s?\s+|m[aá]s\s+recientes?\s+)?(?:rmn|angio|resonancia)|rmn|angio|eeg|ecocardio|laboratorio|potenciales|pess|pev|pea|tac|emg|diagn[oó]?sticos?|comentarios?|solicito|atte|\d{1,2}[\/\-]\d{1,2})\b", next_low):
                    break
                if len(next_line) > 2 and not any(k in next_low for k in ["eeg", "ecocardiograma", "pess", "pev", "pea", "potenciales", "diagn"]):
                    hallazgos += " " + next_line
                    j += 1
                else:
                    break

            hallazgos = re.sub(r"^[-•\u2013]?\s*(?:RMN|Resonancia\s*Magn[eé]tica)[^:]*:\s*", "", hallazgos, flags=re.IGNORECASE).strip()
            hallazgos_low = hallazgos.lower()

            m_reciente = re.search(r'(?:la\s+m[aá]s\s+reciente|m[aá]s\s+reciente|[uú]ltim[ao])\s*[:\.\s]*(?:del?)?\s*\(?\s*(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})', hallazgos, re.IGNORECASE)
            if m_reciente:
                f_rec = _find_fecha(m_reciente.group(1))
                if f_rec:
                    fecha = f_rec

            actividad = None
            if re.search(r"\b(?:sin\s+actividad|inactiv\w*|sin\s+lesiones\s+nuevas|sin\s+volcado)\b", hallazgos_low):
                actividad = "Sin actividad reportada"
            elif re.search(r"\b(?:activ[ao]s?|actividad|nuevas?\s+(?:lesiones|topograf[ií]as|im[aá]genes)|brote|inestabilidad\s+lesional)\b", hallazgos_low):
                actividad = "Activa"

            gd = None
            if re.search(r'\b(?:no\s+capta\w*|sin\s+captar|sin\s+realce|no\s+realce|sin\s+refuerzo|sin\s+volcado|negativ\w*)\b|gd\s*(?:\.\s*)?(?:iv\s*)?\(?\s*[\-–]\s*\)?', hallazgos_low):
                gd = "No captante"
            elif re.search(r'\b(?:capta\w*|realce|refuerzo|positivo|volcado\s+de\s+(?:gd|gadolinio)|pasaje\s+de\s+(?:gd|gadolinio)|con\s+(?:gd|gadolinio))\b|gd\s*(?:\.\s*)?(?:iv\s*)?\(?\s*\+\s*\)?', hallazgos_low):
                gd = "Captante"

            regiones_list = [
                "periventricular", "subcortical", "yuxtacortical", "bifronto-parietal", 
                "coronas radiatas", "centros semiovales", "centros ovales", "tapetum", 
                "bioccipital", "infratentorial", "tronco del encéfalo", "tronco del encefalo",
                "tronco encefálico", "tronco encefalico", "bulbo raquídeo", "bulbo raquideo",
                "protuberancia", "mesencéfalo", "mesencefalo", "cerebelo", "pedúnculos cerebelosos",
                "pedunculo cerebeloso", "pedúnculo cerebeloso", "temporal", "frontal", "parietal",
                "occipital", "medular", "cuerpo calloso"
            ]
            regiones = [r for r in regiones_list if r in hallazgos_low]
            if re.search(r"\b(?<!sub)(?<!yuxta)cortical(?:es)?\b", hallazgos_low):
                regiones.append("cortical")
            
            if not (fecha or actividad or gd or regiones):
                continue

            res = {
                "tipo_estudio": tipo_estudio
            }
            if fecha: res["fecha"] = fecha
            if hallazgos: res["hallazgos"] = hallazgos
            if actividad: res["actividad"] = actividad
            if gd: res["gd"] = gd
            if regiones: res["regiones"] = regiones
            
            if not any(r.get("fecha") == fecha and r.get("tipo_estudio") == tipo_estudio for r in rmn_list):
                rmn_list.append(res)
    return rmn_list

def _find_fecha_consulta(text: str, fecha_nacimiento: str = None, file_path: str = None) -> Optional[str]:
    lines = _get_logical_lines(text)
    skip_kw = [
        "nacimiento", "nac", "inicio", "comienzo", "diagn", "sintoma", "afeccion",
        "asistid", "atendid", "seguimiento", "rmn", "resonancia", "laboratorio",
        "estudio", "potenciales", "pess", "pev", "pea", "eeg", "tac", "emg"
    ]
    for line in lines[:20]:
        low = line.lower()
        if any(x in low for x in skip_kw):
            continue
        f = _find_fecha(line)
        if f and f != fecha_nacimiento: return f
    for line in lines[-10:]:
        low = line.lower()
        if any(x in low for x in skip_kw):
            continue
        f = _find_fecha(line)
        if f and f != fecha_nacimiento: return f
    if file_path:
        base_name = os.path.splitext(os.path.basename(file_path))[0].replace("_", " ")
        f_file = _find_fecha(base_name)
        if f_file and f_file != fecha_nacimiento:
            return f_file
    return None

def _find_fecha_inicio_sintomas(text: str):
    m = re.search(r"(?:inicio|comienzo)(?:\s+(?:del?|de\s+(?:la|el|los|las|su|sus)))?\s+(?:s[ií]?ntomas|enfermedad|cuadro|afecci[oó]?n)[:\.\s]*", text, re.IGNORECASE)
    if m:
        subtext = text[m.end():m.end()+100] 
        # Cortar en el siguiente campo administrativo o salto de línea para no invadir campos vecinos
        subtext = re.split(r"\n|\.\s+|\s{2,}(?=[A-Z])", subtext)[0].strip()
        f = _find_fecha(subtext)
        if f: return f
        m_ano = re.search(r"\b(?:a[ñn]o\s+)?(19\d\d|20\d\d)\b", subtext, re.IGNORECASE)
        if m_ano:
            return f"{m_ano.group(1)}-01-01"
            
    # Búsqueda en bloque narrativo de síntomas o cuadro clínico cuando el inicio se expresa narrativamente
    m_sint = re.search(r"(?:s[ií]?ntomas(?:\s+principales)?|motivo de consulta|enfermedad actual|anamnesis)[:\.\s]*([^\n\r]+)", text, re.IGNORECASE)
    if m_sint:
        linea_sint = m_sint.group(1)
        m_inicia = re.search(r"\b(?:inicia|comienza|debut[aó]|comenz[oó]|inici[oó])\s+(?:el\s+|en\s+|hacia\s+)?([^\.,;:\n]+(?:\s+de\s+[^\.,;:\n]+)?)", linea_sint, re.IGNORECASE)
        if m_inicia:
            f_inicia = _find_fecha(m_inicia.group(1))
            if f_inicia:
                return f_inicia
            m_ano2 = re.search(r"\b(19\d\d|20\d\d)\b", m_inicia.group(1))
            if m_ano2:
                return f"{m_ano2.group(1)}-01-01"
        m_desde = re.search(r"(?:reca[ií]das?|brotes?|s[ií]?ntomas?|episodios?|cuadro)[^\.\n]*\((?:desde\s+)?(19\d\d|20\d\d)\)", linea_sint, re.IGNORECASE)
        if m_desde:
            return f"{m_desde.group(1)}-01-01"
            
    return None

def _process_with_ollama(text: str, file_path: str, tipo: str, modelo: str = "qwen2.5:3b") -> Optional[Dict[str, Any]]:
    import urllib.request
    import json
    
    url = "http://localhost:11434/api/chat"
    
    prompt_sistema = (
        "Eres un asistente de NLP clínico experto en neurología y Esclerosis Múltiple. "
        "Analiza el texto médico provisto y extrae la información en un objeto JSON estricto. "
        "No agregues explicaciones, introducciones ni bloques markdown. Retorna ÚNICAMENTE el JSON estructurado. "
        "El JSON debe tener la siguiente estructura exacta:\n"
        "{\n"
        "  \"paciente\": {\n"
        "    \"nombre\": \"Nombre y Apellido del paciente (e.g., 'Juan Pérez') o null. Busca patrones como 'Paciente... Juan Pérez' o 'Sr. ...' y extrae el nombre completo. No devuelvas null si hay un nombre propio en el texto.\",\n"
        "    \"dni\": \"DNI numérico sin puntos o null\",\n"
        "    \"fecha_nacimiento\": \"YYYY-MM-DD o null\",\n"
        "    \"obra_social\": \"Nombre de obra social o null\",\n"
        "    \"nro_afiliado\": \"Número de afiliado o null\"\n"
        "  },\n"
        "  \"consulta\": {\n"
        "    \"fecha\": \"YYYY-MM-DD o null de la consulta actual\"\n"
        "  },\n"
        "  \"enfermedad\": {\n"
        "    \"diagnostico\": \"diagnóstico extraído conciso. NOTA: Si el diagnóstico no es definitivo, o si es presuntivo/diferencial/en estudio (e.g. proceso en estudio para descartar Lyme, vasculopatía, enfermedad desmielinizante), escribe una descripción muy breve como 'En estudio: Descarte de enfermedad desmielinizante vs infecciosa'. NUNCA pongas párrafos largos de laboratorio aquí.\",\n"
        "    \"codigo\": \"G35 o null\",\n"
        "    \"forma\": \"RR, SP, PP, CIS o null\",\n"
        "    \"fecha_inicio\": \"YYYY-MM-DD o null del inicio de síntomas\",\n"
        "    \"edss\": número flotante o null\n"
        "  },\n"
        "  \"complementarios\": {\n"
        "    \"rmn\": [\n"
        "      {\n"
        "        \"fecha\": \"YYYY-MM-DD o null\",\n"
        "        \"actividad\": \"Activa o Inactiva o null\",\n"
        "        \"gd\": \"Positiva o Negativa o null\",\n"
        "        \"regiones\": [\"lista de regiones encontradas de: periventricular, yuxtacortical, infratentorial, medular, cortical\"]\n"
        "      }\n"
        "    ],\n"
        "    \"puncion_lumbar\": {\n"
        "      \"realizada\": true o false,\n"
        "      \"bandas\": \"Positivas o Negativas o No informado o null\"\n"
        "    }\n"
        "  },\n"
        "  \"tratamientos\": [\n"
        "    {\n"
        "      \"molecula\": \"Nombre de la molécula/droga\",\n"
        "      \"droga\": \"Nombre de la droga (igual a molecula)\",\n"
        "      \"dosis\": \"dosis o null\",\n"
        "      \"frecuencia\": \"Diario, Semanal, Mensual o null\",\n"
        "      \"estado\": \"Activo o Suspendido\",\n"
        "      \"inicio\": \"YYYY-MM-DD o null\"\n"
        "    }\n"
        "  ],\n"
        "  \"secciones_texto\": {\n"
        "    \"sintomas_principales\": \"resumen de síntomas principales o null\",\n"
        "    \"antecedentes\": \"antecedentes médicos o null\",\n"
        "    \"examen_fisico\": \"examen físico/neurológico o null\",\n"
        "    \"agrupacion_sindromica\": \"agrupación sindrómica o null\",\n"
        "    \"comentario\": \"comentarios/justificación del médico o null\",\n"
        "    \"estudios\": \"estudios complementarios descritos o null\",\n"
        "    \"evolucion\": \"resumen de evolución clínica o null\"\n"
        "  }\n"
        "}"
    )
    
    data = {
        "model": modelo,
        "messages": [
            {"role": "system", "content": prompt_sistema},
            {"role": "user", "content": f"Texto de la consulta:\n{text[:4000]}"}
        ],
        "options": {
            "num_predict": 1024,
            "temperature": 0.1
        },
        "stream": False,
        "format": "json"
    }
    
    req = urllib.request.Request(
        url, 
        data=json.dumps(data).encode("utf-8"), 
        headers={"Content-Type": "application/json"}
    )
    
    try:
        with urllib.request.urlopen(req, timeout=25.0) as response:
            res_data = json.loads(response.read().decode("utf-8"))
            content = res_data["message"]["content"]
            ollama_data = json.loads(content)
            
            ollama_data["estado"] = "Procesado"
            ollama_data["fuente"] = {"tipo": tipo, "nombre_archivo": os.path.basename(file_path)}
            ollama_data["texto_original"] = text[:5000]
            ollama_data["confidencia"] = {"forma": "Alta"}
            
            if "consulta" not in ollama_data or not ollama_data["consulta"]:
                ollama_data["consulta"] = {"fecha": None, "medico": None}
            else:
                ollama_data["consulta"]["medico"] = None
                
            if "enfermedad" not in ollama_data or not isinstance(ollama_data["enfermedad"], dict):
                ollama_data["enfermedad"] = {}
            if "diagnosticos_diferenciales" not in ollama_data["enfermedad"]:
                ollama_data["enfermedad"]["diagnosticos_diferenciales"] = []

            return ollama_data
    except Exception as e:
        print(f"Advertencia: No se pudo realizar la extracción con Ollama ({e}). Cayendo en procesamiento por reglas...")
        return None

from app.services import profile_service

def _apply_active_profile_rules(text: str, medico_id: str):
    """
    Capa 1: Aplica las reglas y glosario aprobados en el perfil activo perfiles_medicos/{medico_id}.json.
    Retorna: (texto_normalizado, reglas_aplicadas, version_perfil)
    """
    reglas_aplicadas = []
    version_perfil = 1
    
    try:
        perfil = profile_service.get_active_profile(medico_id)
        version_perfil = perfil.get("version", 1)
        glosario = perfil.get("glosario", {})
        
        for origen, destino in glosario.items():
            pattern = re.compile(r'\b' + re.escape(origen) + r'\b', re.IGNORECASE)
            if pattern.search(text):
                text = pattern.sub(destino, text)
                reglas_aplicadas.append({
                    "origen": origen,
                    "destino": destino,
                    "tipo": "glosario"
                })
    except Exception as e:
        print(f"[WARN] Fallo al aplicar perfil activo para {medico_id}: {e}")
        
    return text, reglas_aplicadas, version_perfil

def process(
    file_path: str,
    medico_id: Optional[str] = None,
    use_ollama: bool = False,
    original_filename: Optional[str] = None,
) -> Dict[str, Any]:
    raw_text, n_pages, tipo = extract_text(file_path)
    
    # 0. Capa 0.5: Normalizador Documental & Aislamiento de Cabecera Administrativa
    text_clinico, cabecera_data = normalize_raw_document(raw_text)
    text = _clean_text(text_clinico)
    
    target_medico_id = medico_id or profile_service.get_default_medico_id()
    text, reglas_aplicadas, version_perfil = _apply_active_profile_rules(text, target_medico_id)
    
    meta_perfil = {
        "medico_id": target_medico_id,
        "version_perfil": version_perfil,
        "reglas_aplicadas": reglas_aplicadas
    }
    
    # 1. Extracción con Ollama solo si se solicita explícitamente (predeterminado: False para alta velocidad)
    if use_ollama:
        borrador = _process_with_ollama(text, file_path, tipo)
        if borrador:
            borrador["meta_perfil"] = meta_perfil
            pac = borrador.get("paciente")
            if isinstance(pac, dict) and pac.get("obra_social"):
                pac["obra_social"] = normalize_obra_social(pac.get("obra_social"))
            return borrador
        
    # 2. Extractor Determinista Híbrido (Capas 1, 2 y 3)
    datos_extra = _extract_datos_extra_paciente(raw_text)
    
    dni = cabecera_data.get("dni") or _extract_dni(raw_text)
    paciente_nombre = cabecera_data.get("nombre") or _extract_paciente_nombre(raw_text)
    telefono = cabecera_data.get("telefono") or datos_extra.get("telefono")
    obra_social = normalize_obra_social(cabecera_data.get("obra_social") or datos_extra.get("obra_social"))
    nro_afiliado = cabecera_data.get("nro_afiliado") or datos_extra.get("nro_afiliado")
    
    fecha_nac = datos_extra.get("fecha_nacimiento")
    fecha_cons = _find_fecha_consulta(raw_text, fecha_nac, original_filename or file_path)
    fecha_ini = _find_fecha_inicio_sintomas(raw_text)
    medico_cons = _extract_medico(raw_text)
    
    txt_sintomas = _extract_sintomas_bloque(text)
    ant_data = _extract_antecedentes_bloque(text)
    txt_examen = _extract_examen_fisico_bloque(text)
    txt_agrupacion = _extract_agrupacion_sindromica(text)
    # Evitar duplicación idéntica si examen físico capturó la agrupación sindrómica
    if txt_examen and txt_agrupacion and (txt_examen == txt_agrupacion or txt_examen in txt_agrupacion):
        txt_examen = ""
    txt_comentario = _extract_comentario_bloque(text)
    txt_estudios = _extract_estudios_bloque(text)
    txt_evolucion = _extract_evolucion_bloque(text)
    
    info_dx = _extract_diagnostico_bloque(raw_text)
    tratamientos = _extract_tratamientos_bloque(raw_text)
    
    edss = None
    m_edss = re.search(
        r"\b(?:edss(?:\s+de\s+kurtzke)?|kurtzke)(?:\s+(?:actual(?:mente)?|estimad[oa]|estabilizad[oa]|estable|est[aá]|se\s+mantiene|se\s+encuentra|de|en|es))*\s*[:\.]?\s*(?:de\s+|en\s+)?(\d+(?:[\.,]\d+)?)\b",
        raw_text,
        re.IGNORECASE,
    )
    if m_edss:
        try:
            edss_val = to_float(m_edss.group(1))
            if edss_val is not None and 0.0 <= edss_val <= 10.0:
                edss = edss_val
        except Exception:
            pass

    forma = None
    texto_para_forma = "\n".join(
        ln for ln in raw_text.splitlines()
        if not re.search(r"\b(?:trial\s+group|placebo-controlled|randomized|n\s+engl\s+j\s+med|ectrims|actrims|et\s+al\.?|vol\.\s*\d+|pp\.?\s*\d+)\b", ln, re.IGNORECASE)
    )
    if re.search(
        r"\b(?:emrr|rr|(?:reca[ií]das?|brotes?)\s*y\s*remisiones|reca[ií]da[\s\-]+remisi[oó]n|recurrente[\s\-]*remitente|remitente[\s\-]*recurrente)\b",
        texto_para_forma,
        re.IGNORECASE,
    ):
        forma = "RR"
    elif re.search(r"\b(?:emsp|sp|progresi[oó]n\s+secundaria|secundariamente\s+progresiva)\b", texto_para_forma, re.IGNORECASE):
        forma = "SP"
    elif re.search(r"\b(?:empp|pp(?!\.?\s*\d)|primaria\s+progresiva|progresiva\s+primaria)\b", texto_para_forma, re.IGNORECASE):
        forma = "PP"
    elif re.search(r"\b(?:cis|s[ií]ndrome\s+cl[ií]nico\s+aislado)\b", texto_para_forma, re.IGNORECASE):
        forma = "CIS"
     
    puncion = _extract_puncion(text)
    rmn = _extract_rmn(text)
    potenciales = _extract_potenciales(text)
    laboratorios = _extract_laboratorios(text)
    otros_estudios = _extract_otros_estudios(text)
 
    fuente_meta = {"tipo": tipo, "nombre_archivo": os.path.basename(file_path)}
    if original_filename:
        fuente_meta["nombre_original"] = os.path.basename(original_filename)

    borrador = {
        "estado": "Procesado",
        "fuente": fuente_meta,
        "meta_perfil": meta_perfil,
        "paciente": {
            "nombre": paciente_nombre, 
            "dni": dni,
            "fecha_nacimiento": fecha_nac,
            "obra_social": obra_social,
            "nro_afiliado": nro_afiliado,
            "telefono": telefono
        },
        "consulta": {
            "fecha": fecha_cons, 
            "medico": medico_cons 
        },
        "enfermedad": {
            "diagnostico": info_dx["diagnostico"], 
            "codigo": info_dx["codigo"],
            "diagnosticos_diferenciales": info_dx.get("diagnosticos_diferenciales", []),
            "forma": forma, 
            "fecha_inicio": fecha_ini, 
            "edss": edss
        },
        "complementarios": {
            "rmn": rmn, 
            "puncion_lumbar": puncion,
            "potenciales_evocados": potenciales,
            "laboratorios": laboratorios,
            "otros_estudios": otros_estudios
        },
        "tratamientos": tratamientos,
        "secciones_texto": {
            "sintomas_principales": txt_sintomas,
            "antecedentes": ant_data.get("antecedentes_personales", ""),
            "antecedentes_familiares": ant_data.get("antecedentes_familiares", ""),
            "examen_fisico": txt_examen,
            "agrupacion_sindromica": txt_agrupacion,
            "comentario": txt_comentario,
            "estudios": txt_estudios,
            "evolucion": txt_evolucion
        },
        "texto_original": raw_text[:5000],
        "confidencia": {"forma": "Alta"}
    }
    
    return borrador


from app.utils.gender import infer_gender as _infer_gender


def evaluate_quality_alerts(data: Optional[Dict[str, Any]]) -> List[str]:
    """
    Evalúa completitud mínima de una historia clínica para Validación por Excepción.
    Si devuelve [] la historia puede auto-validarse; caso contrario requiere revisión humana.
    """
    if not isinstance(data, dict):
        return ["Sin datos extraídos"]

    alertas: List[str] = []
    pac = data.get("paciente") if isinstance(data.get("paciente"), dict) else {}
    cons = data.get("consulta") if isinstance(data.get("consulta"), dict) else {}
    enf = data.get("enfermedad") if isinstance(data.get("enfermedad"), dict) else {}

    nombre = str(pac.get("nombre") or "").strip()
    if not nombre or "desconocido" in nombre.lower():
        alertas.append("Falta nombre")

    dni_digits = "".join(filter(str.isdigit, str(pac.get("dni") or "")))
    if len(dni_digits) < 7:
        alertas.append("Falta DNI")

    if _infer_gender(pac.get("sexo"), nombre) is None:
        alertas.append("Falta género")

    fecha = str(cons.get("fecha") or "").strip()
    if not fecha:
        alertas.append("Falta fecha")

    dx = str(enf.get("diagnostico") or "").strip()
    difs = [
        d for d in (enf.get("diagnosticos_diferenciales") or [])
        if isinstance(d, str) and d.strip() and not d.strip().endswith(":")
    ]
    if not dx and not difs:
        alertas.append("Falta diagnóstico")

    return alertas