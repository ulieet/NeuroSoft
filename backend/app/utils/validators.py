from datetime import date, datetime
from typing import Any, Optional

from fastapi import HTTPException


def validate_dni_value(dni: Any, required: bool = False) -> Optional[str]:
    raw = str(dni or "").strip()
    if not raw:
        if required:
            raise HTTPException(
                status_code=400,
                detail="El DNI es obligatorio y debe contener entre 6 y 9 dígitos numéricos.",
            )
        return None
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) < 6 or len(digits) > 9:
        raise HTTPException(
            status_code=400,
            detail="El DNI debe contener entre 6 y 9 dígitos numéricos.",
        )
    return digits


def validate_and_normalize_date(
    value: Any,
    field_label: str,
    required: bool = False,
    allow_future: bool = False,
    allow_partial: bool = False,
    min_year: int = 1900,
) -> Optional[str]:
    if value is None:
        if required:
            raise HTTPException(status_code=400, detail=f"El campo '{field_label}' es obligatorio.")
        return None

    s = str(value).strip()
    if not s:
        if required:
            raise HTTPException(status_code=400, detail=f"El campo '{field_label}' es obligatorio.")
        return None

    date_part = s.split("T")[0].split(" ")[0]

    # Soportar fechas parciales (YYYY o YYYY-MM) en campos clínicos como fecha de inicio de síntomas
    if allow_partial:
        if date_part.isdigit() and len(date_part) == 4:
            year = int(date_part)
            if year < min_year or (not allow_future and year > date.today().year):
                raise HTTPException(
                    status_code=400,
                    detail=f"El campo '{field_label}' contiene un año fuera de rango ({min_year}-{date.today().year}).",
                )
            return date_part
        if len(date_part) == 7 and date_part[4] == "-":
            try:
                ym = datetime.strptime(date_part, "%Y-%m").date()
                if ym.year < min_year or (not allow_future and (ym.year, ym.month) > (date.today().year, date.today().month)):
                    raise HTTPException(
                        status_code=400,
                        detail=f"El campo '{field_label}' no puede ser una fecha futura o anterior a {min_year}.",
                    )
                return date_part
            except ValueError:
                pass

    parsed: Optional[date] = None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            parsed = datetime.strptime(date_part, fmt).date()
            break
        except ValueError:
            continue

    if parsed is None:
        raise HTTPException(
            status_code=400,
            detail=f"El campo '{field_label}' tiene un formato de fecha inválido.",
        )

    if parsed.year < min_year:
        raise HTTPException(
            status_code=400,
            detail=f"El campo '{field_label}' no puede ser anterior al año {min_year}.",
        )

    if not allow_future and parsed > date.today():
        raise HTTPException(
            status_code=400,
            detail=f"El campo '{field_label}' no puede ser una fecha futura.",
        )

    return parsed.isoformat()


def validate_edss_value(value: Any) -> Optional[float]:
    if value is None or str(value).strip() == "":
        return None
    try:
        num = float(str(value).replace(",", "."))
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="La escala EDSS debe ser un valor numérico válido.")

    if num < 0.0 or num > 10.0:
        raise HTTPException(status_code=400, detail="La escala EDSS debe estar entre 0.0 y 10.0.")

    if abs((num * 2) - round(num * 2)) > 1e-6:
        raise HTTPException(status_code=400, detail="La escala EDSS debe expresarse en incrementos de 0.5.")

    return round(num * 2) / 2.0


def validate_non_empty_text(value: Any, field_label: str) -> str:
    text = str(value or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail=f"El campo '{field_label}' no puede estar vacío.")
    return text
