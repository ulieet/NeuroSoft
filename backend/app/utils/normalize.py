import re
import unicodedata
from datetime import datetime
from .patterns import MESES_ES, FORMAS, MOLECULAS

_OBRA_SOCIAL_NEGACIONES = {
    "no posee",
    "sin obra social",
    "sin cobertura",
    "ninguna",
    "ninguno",
    "no tiene",
    "no",
    "s/d",
    "sd",
    "s/n",
    "n/a",
    "na",
}

_OBRA_SOCIAL_RULES = [
    # Prepagas y obras sociales nacionales / de dirección / gerenciadoras
    (re.compile(r"\bosdepym\b", re.I), "OSDEPYM"),
    (re.compile(r"\bosde\b", re.I), "OSDE"),
    (re.compile(r"\bpami\b|i\s*\.?\s*n\s*\.?\s*s\s*\.?\s*s\s*\.?\s*j\s*\.?\s*(?:y\s*)?p\b|instituto\s+nacional\s+de\s+servicios\s+sociales", re.I), "PAMI"),
    (re.compile(r"\bioma\b", re.I), "IOMA"),
    (re.compile(r"incluir\s+salud|\bprofe\b", re.I), "Incluir Salud"),
    (re.compile(r"\bamebpba\b|banco\s+provincia", re.I), "AMEBPBA (Banco Provincia)"),
    (re.compile(r"\basome\b|\bami\b", re.I), "AMI (ASOME)"),
    (re.compile(r"swiss\s*medical|\bsmg\b", re.I), "Swiss Medical"),
    (re.compile(r"\bgaleno\b", re.I), "Galeno"),
    (re.compile(r"\bmedif[eé]\b", re.I), "Medifé"),
    (re.compile(r"\bomint\b", re.I), "OMINT"),
    (re.compile(r"\bsancor(?:\s+salud)?\b", re.I), "Sancor Salud"),
    (re.compile(r"\bmedicus\b", re.I), "Medicus"),
    (re.compile(r"\baccord(?:\s+salud)?\b", re.I), "Accord Salud"),
    (re.compile(r"uni[oó]n\s+personal", re.I), "Unión Personal"),
    (re.compile(r"\bosecac\b|empleados\s+de\s+comercio", re.I), "OSECAC"),
    (re.compile(r"\bospe\b", re.I), "OSPE"),
    (re.compile(r"\bospip\b", re.I), "OSPIP"),
    (re.compile(r"\bosocna\b", re.I), "OSOCNA"),
    (re.compile(r"\bprimedic(?:\s+salud)?\b", re.I), "Primedic Salud"),
    (re.compile(r"\bavalian\b|aca\s+salud", re.I), "Avalian"),
    (re.compile(r"\bjer[aá]rquicos(?:\s+salud)?\b", re.I), "Jerárquicos Salud"),
    (re.compile(r"\bfederada(?:\s+salud)?\b", re.I), "Federada Salud"),
    (re.compile(r"prevenci[oó]n\s+salud", re.I), "Prevención Salud"),
    (re.compile(r"\biosfa\b|\bdiba\b|\biose\b|\bdibpfa\b", re.I), "IOSFA"),
    # Obras sociales provinciales, universitarias y sindicales frecuentes
    (re.compile(r"\biapos\b", re.I), "IAPOS"),
    (re.compile(r"\bapross\b", re.I), "APROSS"),
    (re.compile(r"\bosep\b", re.I), "OSEP"),
    (re.compile(r"\bdosep\b", re.I), "DOSEP"),
    (re.compile(r"\biosper\b", re.I), "IOSPER"),
    (re.compile(r"\binsssep\b", re.I), "INSSSEP"),
    (re.compile(r"\bipsst\b", re.I), "IPSST"),
    (re.compile(r"\bissn\b", re.I), "ISSN"),
    (re.compile(r"\bipross\b", re.I), "IPROSS"),
    (re.compile(r"\bseros\b", re.I), "SEROS"),
    (re.compile(r"\bobsba\b|\bosba\b", re.I), "ObSBA"),
    (re.compile(r"\bdosuba\b", re.I), "DOSUBA"),
    (re.compile(r"\bdaspu\b", re.I), "DASPU"),
    (re.compile(r"\bosunlp\b", re.I), "OSUNLP"),
    (re.compile(r"\bosplad\b", re.I), "OSPLAD"),
    (re.compile(r"\bospat\b", re.I), "OSPAT"),
    (re.compile(r"\bospjn\b", re.I), "OSPJN"),
    (re.compile(r"\bosprera\b", re.I), "OSPRERA"),
    (re.compile(r"\bosuthgra\b|\buthgra\b", re.I), "OSUTHGRA"),
    (re.compile(r"\bosmata\b|\bsmata\b", re.I), "OSMATA"),
    (re.compile(r"construir\s+salud|\buocra\b|\bospecon\b", re.I), "Construir Salud (OSPECON)"),
    (re.compile(r"\bosfatlyf\b", re.I), "OSFATLYF"),
    (re.compile(r"luis\s+pasteur", re.I), "Luis Pasteur"),
    (re.compile(r"hospital\s+italiano", re.I), "Hospital Italiano"),
    (re.compile(r"hospital\s+alem[aá]n", re.I), "Hospital Alemán"),
    (re.compile(r"hospital\s+brit[aá]nico", re.I), "Hospital Británico"),
    (re.compile(r"\bcemic\b", re.I), "CEMIC"),
    (re.compile(r"william\s+hope", re.I), "William Hope"),
    (re.compile(r"staff\s+m[eé]dico", re.I), "Staff Médico"),
]


def _strip_accents(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn"
    )


def normalize_obra_social(raw):
    """Normaliza variantes tipográficas, planes y siglas argentinas a un nombre canónico."""
    if raw is None:
        return None
    txt = re.sub(r"\s+", " ", str(raw)).strip(" .,-_:/;")
    if not txt or re.match(r"^[-_.\s]+$", txt):
        return None

    low = _strip_accents(txt).lower()
    if low in _OBRA_SOCIAL_NEGACIONES:
        return None
    if low == "particular":
        return "Particular"

    # Eliminar puntos entre siglas (ej. I.N.S.S.J. y P. -> INSSJ y P) para unificar matches
    compact = re.sub(r"\.", "", low)
    compact = re.sub(r"\s+", " ", compact).strip()

    for pattern, canonical in _OBRA_SOCIAL_RULES:
        if pattern.search(compact):
            return canonical

    # Fallback para entidades locales no listadas: limpiar sufijos de plan/código sin descartar la obra social
    cleaned = re.sub(r"\(\s*(?:plan\s*)?\d{2,4}\s*\)", "", txt, flags=re.I)
    cleaned = re.sub(r"\bplan\s+[a-z0-9\-]+$", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .,-_:/;")
    return cleaned or None

def to_float(s):
    if s is None: return None
    s = str(s).strip().replace(",", ".")
    try:
        return float(s)
    except:
        return None

def normalize_fecha(d, m, y):
    try:
        day = int(d)
        month = int(m)
        year = int(y)

        if year < 100:
            current_year = datetime.now().year % 100
            if year > current_year:
                year += 1900
            else:
                year += 2000
        
        if not (1 <= month <= 12): return None
        if not (1 <= day <= 31): return None
        if year < 1900 or year > 2100: return None

        return f"{year}-{month:02d}-{day:02d}"
    except:
        return None

def normalize_mes_texto(mes_txt):
    mes = mes_txt.lower().strip()
    mes = mes.replace("á","a").replace("é","e").replace("í","i").replace("ó","o").replace("ú","u")
    return MESES_ES.get(mes)

def norm_forma(texto):
    t = (texto or "").lower()
    for forma, alias in FORMAS.items():
        if any(a in t for a in alias) or f" {forma.lower()} " in f" {t} ":
            return forma
    return None

def norm_molecula(texto):
    if not texto: return None
    for m in MOLECULAS:
        if m.lower().replace("-", "").replace(" ", "") in texto.lower().replace("-", "").replace(" ", ""):
            if "interferon beta 1a" in m.lower():
                return "Interferón beta-1a"
            if "interferon beta 1b" in m.lower():
                return "Interferón beta-1b"
            return m
    return None