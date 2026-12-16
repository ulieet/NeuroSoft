import re
from typing import Optional, Tuple

try:
    import gender_guesser.detector as _gender_mod
    _GENDER_DETECTOR = _gender_mod.Detector(case_sensitive=False)
except ImportError:
    _GENDER_DETECTOR = None


def normalize_sexo(val: Optional[str]) -> Optional[str]:
    """Normaliza valores de género/sexo a 'F', 'M' o None."""
    s = str(val or "").strip().upper()
    if s in ("F", "FEMENINO", "FEMALE", "MUJER"):
        return "F"
    if s in ("M", "MASCULINO", "MALE", "HOMBRE", "VARON", "VARÓN"):
        return "M"
    return None


def infer_gender(sexo: Optional[str], nombre_str: Optional[str]) -> Optional[str]:
    """
    Devuelve 'F', 'M' o None priorizando sexo explícito y luego inferencia offline
    por nombre (~40k nombres de gender-guesser).
    """
    norm = normalize_sexo(sexo)
    if norm:
        return norm
    if not nombre_str or _GENDER_DETECTOR is None:
        return None
    if "desconocido" in str(nombre_str).lower():
        return None

    # Prioriza tokens tras la coma ("Apellido, Nombre"), con fallback previo a la coma si viene invertido
    nombre_text = str(nombre_str)
    if "," in nombre_text:
        before, after = nombre_text.split(",", 1)
        grupos = [after, before]
    else:
        grupos = [nombre_text]

    for seg in grupos:
        toks = [t for t in re.sub(r"[^a-zA-ZáéíóúñÁÉÍÓÚÑ\s]", " ", seg).split() if len(t) >= 2]
        for tok in toks:
            for country in ("spain", None):
                g = _GENDER_DETECTOR.get_gender(tok, country) if country else _GENDER_DETECTOR.get_gender(tok)
                if g in ("female", "mostly_female"):
                    return "F"
                if g in ("male", "mostly_male"):
                    return "M"
    return None


def resolve_patient_gender(
    sexo_explicit: Optional[str],
    nombre_str: Optional[str],
    existing_sexo: Optional[str] = None,
    existing_origen: Optional[str] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """
    Resuelve (sexo, sexo_origen) donde sexo_origen es 'confirmado', 'presunto' o None.
    Nunca sobrescribe un género ya confirmado con una inferencia automática.
    """
    norm_explicit = normalize_sexo(sexo_explicit)
    if norm_explicit:
        return norm_explicit, "confirmado"

    norm_existing = normalize_sexo(existing_sexo)
    if norm_existing and existing_origen == "confirmado":
        return norm_existing, "confirmado"

    inferred = infer_gender(None, nombre_str)
    if inferred:
        return inferred, "presunto"

    if norm_existing:
        return norm_existing, existing_origen or "presunto"

    return None, None
