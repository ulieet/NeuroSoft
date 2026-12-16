import re
import unicodedata
from collections import Counter
from datetime import datetime
from app.services import storage_service
from app.utils.gender import infer_gender as _infer_gender

DATA_DIR = "./data/historias"

HIGH_EFF = [
    "natalizumab", "tysabri", "ocrelizumab", "ocrevus", "rituximab", "mabthera",
    "alemtuzumab", "lemtrada", "cladribina", "mavenclad", "fingolimod", "gilenya",
    "siponimod", "mayzent", "ofatumumab", "kesimpta"
]
MOD_EFF = [
    "dimetil", "fumarato", "tecfidera", "dimeful", "teriflunomida", "aubagio",
    "interferon", "interferón", "rebif", "betaferon", "avonex", "blastoferon",
    "blastoferón", "glatiramer", "copaxone"
]

_REPORT_CACHE = {"key": None, "data": None}


def _as_dict(val) -> dict:
    return val if isinstance(val, dict) else {}


def _as_list(val) -> list:
    return val if isinstance(val, list) else []


def _strip_accents(text) -> str:
    if not text:
        return ""
    return "".join(
        c for c in unicodedata.normalize("NFD", str(text).lower())
        if unicodedata.category(c) != "Mn"
    )


def _es_paciente_em(visits: list) -> bool:
    """Determina si el paciente pertenece a la cohorte de Esclerosis Múltiple / CIS."""
    for v in reversed(visits):
        v_data = _as_dict(v.get("data"))
        enf = _as_dict(v_data.get("enfermedad"))
        cod = str(enf.get("codigo") or "").strip().upper()
        dx = _strip_accents(enf.get("diagnostico"))
        forma = str(enf.get("forma") or "").strip().upper()
        if cod == "G35" or "esclerosis multiple" in dx or "sindrome clinico aislado" in dx or forma in ("RR", "SP", "PP", "CIS"):
            return True
        if cod or dx:
            return False
    return False


def _select_recent_rmns(rmn_list: list, ref_dt: datetime, max_days: int = 548) -> list:
    """Selecciona RMNs recientes (<= 18 meses) respecto a la consulta; si todas son anteriores, usa la más reciente."""
    if not rmn_list:
        return []
    dated = []
    undated = []
    for r in rmn_list:
        if not isinstance(r, dict):
            continue
        r_dt = _parse_date(r.get("fecha"))
        if r_dt and r_dt.year > 1900:
            dated.append((r_dt, r))
        else:
            undated.append(r)

    if dated and ref_dt and ref_dt.year > 1900:
        recientes = [r for r_dt, r in dated if -30 <= (ref_dt - r_dt).days <= max_days]
        if recientes:
            return recientes
        dated.sort(key=lambda pair: pair[0])
        return [dated[-1][1]]

    if dated:
        dated.sort(key=lambda pair: pair[0])
        return [dated[-1][1]]

    return undated


def clasificar_potencia(med_name: str) -> str:
    if not med_name or med_name == "Sin Tratamiento":
        return "sin_tratamiento"
    m = _strip_accents(med_name)
    if any(k in m for k in HIGH_EFF):
        return "alta_eficacia"
    if any(k in m for k in MOD_EFF):
        return "moderada"
    return "soporte"


def _parse_date(date_str):
    if not date_str:
        return None
    s = str(date_str).strip().split("T")[0].split(" ")[0]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def get_age(birth, ref=None) -> int:
    b = _parse_date(birth)
    if not b:
        return 0
    r = _parse_date(ref) if ref else datetime.now()
    if not r:
        return 0
    age = r.year - b.year - ((r.month, r.day) < (b.month, b.day))
    return age if 0 < age < 120 else 0


def _parse_edss(enf: dict):
    val = _as_dict(enf).get("edss")
    if val is None or val == "":
        return None
    try:
        num = float(str(val).replace(",", "."))
        return num if 0.0 <= num <= 10.0 else None
    except (ValueError, TypeError):
        return None


def generar_estadisticas_generales():
    reporte_base = {
        "resumen_general": {
            "total_pacientes": 0,
            "pacientes_em": 0,
            "historias_registradas": 0,
            "promedio_edad_diagnostico": 0,
            "promedio_edad_actual": 0,
            "porcentaje_femenino": 0
        },
        "kpis_em": {
            "pacientes_neda3": 0.0,
            "neda3_estables": 0,
            "neda3_evaluables": 0,
            "neda3_actividad_desglose": {"rmn": 0, "brotes": 0, "edss": 0},
            "arr_promedio": 0.0,
            "tiempo_a_edss_6_0_promedio": None,
            "porcentaje_boc_positivas": 0
        },
        "discapacidad_y_progression": {
            "relacion_forma_terapia": [],
            "edss_progresion_historica": []
        },
        "tratamiento_dmt": {
            "uso_dmt_actual": [],
            "motivos_cambio_dmt": []
        },
        "neuroimagen": {
            "conteo_lcr": 0,
            "conteo_rmn_total": 0,
            "porcentaje_atrofia_reportada": 0,
            "actividad_rmn_bianual": [{"periodo": "Actual", "activos": 0, "inactivos": 0}]
        },
        "tratamiento_soporte": [],
        "alertas_clinicas": [],
        "analisis_por_genero": {
            "ratio_fm": None,
            "totales": {"F": 0, "M": 0, "sin_definir": 0},
            "por_genero": {},
            "mujeres_edad_fertil": {
                "total": 0,
                "con_dmt_alta_eficacia": 0,
                "con_dmt_moderada": 0,
                "con_terapia_riesgo_gestacional": 0,
            },
        },
    }

    raw_historias = [
        h for h in _as_list(storage_service.list_all_historias(data_dir=DATA_DIR))
        if isinstance(h, dict) and not str(h.get("id", "")).startswith("hc_bundle")
    ]
    total_registradas = len(raw_historias)

    raw_pacientes = _as_list(storage_service.list_pacientes())
    pacientes_por_dni = {
        storage_service.clean_dni(p.get("dni") or p.get("id")): p
        for p in raw_pacientes
        if isinstance(p, dict) and storage_service.clean_dni(p.get("dni") or p.get("id"))
    }
    pac_marker = max(
        (str(p.get("ultima_actualizacion") or "") for p in raw_pacientes if isinstance(p, dict)),
        default=""
    )

    validadas_count = sum(1 for h in raw_historias if h.get("estado") == "validada")
    latest_marker = max(
        (str(h.get("updated_at") or h.get("fecha_validacion") or h.get("id") or "") for h in raw_historias),
        default=""
    )
    cache_key = (total_registradas, validadas_count, latest_marker, len(pacientes_por_dni), pac_marker)
    if _REPORT_CACHE["key"] == cache_key and _REPORT_CACHE["data"] is not None:
        return _REPORT_CACHE["data"]

    patient_histories = {}
    for raw in raw_historias:
        try:
            data = _as_dict(raw.get("validada")) or _as_dict(raw.get("borrador")) or raw
            pac_raw = _as_dict(data.get("paciente"))
            dni = re.sub(r"\D", "", str(pac_raw.get("dni", "")))
            if not dni:
                continue
            consulta_raw = _as_dict(data.get("consulta"))
            fecha_str = str(consulta_raw.get("fecha") or "1900-01-01")
            fecha_dt = _parse_date(fecha_str) or datetime(1900, 1, 1)
            patient_histories.setdefault(dni, []).append({"fecha_dt": fecha_dt, "fecha_str": fecha_str, "data": data})
        except Exception:
            continue

    total = len(patient_histories)
    if total == 0:
        return reporte_base

    for dni in patient_histories:
        patient_histories[dni].sort(key=lambda x: x["fecha_dt"])

    neda_evaluables = 0
    neda_count = 0
    neda_fail_rmn = 0
    neda_fail_brotes = 0
    neda_fail_edss = 0
    total_brotes_cohorte = 0
    total_anios_seguimiento = 0.0
    motivos = []
    rmn_stats = {"activos": 0, "inactivos": 0}
    rmn_por_bienio = {}  # bienio_start -> {dni: bool_activa}

    formas_clinicas = {
        "RR": {"alta_eficacia": 0, "moderada": 0, "sin_tratamiento": 0},
        "SP": {"alta_eficacia": 0, "moderada": 0, "sin_tratamiento": 0},
        "PP": {"alta_eficacia": 0, "moderada": 0, "sin_tratamiento": 0},
        "CIS": {"alta_eficacia": 0, "moderada": 0, "sin_tratamiento": 0},
        "Sin especificar": {"alta_eficacia": 0, "moderada": 0, "sin_tratamiento": 0},
    }

    dmts_count = {}
    soporte_count = {}
    atrofia_count = 0
    boc_pos = 0
    boc_total = 0
    genero_fem = 0
    genero_conocido = 0
    edades_actuales = []
    edades_diagnostico = []
    edss_por_anio = {}
    tiempos_a_edss_6 = []
    pacientes_em = 0
    alertas_clinicas = []

    RIESGO_GESTACIONAL = (
        "fingolimod", "fibroneurina", "gilenya", "siponimod", "mayzent",
        "teriflunomida", "aubagio", "cladribina", "mavenclad"
    )
    gen_acc = {
        "F": {
            "pacientes": 0, "pacientes_em": 0, "edades_dx": [], "edades_act": [],
            "edss": [], "neda_ok": 0, "neda_eval": 0, "brotes": 0, "anios": 0.0,
            "alta_eficacia": 0, "moderada": 0, "sin_tratamiento": 0,
            "formas": {"RR": 0, "SP": 0, "PP": 0, "CIS": 0, "Sin especificar": 0},
        },
        "M": {
            "pacientes": 0, "pacientes_em": 0, "edades_dx": [], "edades_act": [],
            "edss": [], "neda_ok": 0, "neda_eval": 0, "brotes": 0, "anios": 0.0,
            "alta_eficacia": 0, "moderada": 0, "sin_tratamiento": 0,
            "formas": {"RR": 0, "SP": 0, "PP": 0, "CIS": 0, "Sin especificar": 0},
        },
    }
    gen_sin_definir = 0
    mef_total = 0
    mef_alta = 0
    mef_mod = 0
    mef_riesgo = 0

    for dni, visits in patient_histories.items():
        latest = _as_dict(visits[-1].get("data"))
        latest_dt = visits[-1].get("fecha_dt")
        earliest = _as_dict(visits[0].get("data"))

        pac = _as_dict(latest.get("paciente"))
        enf = _as_dict(latest.get("enfermedad"))
        trats = _as_list(latest.get("tratamientos"))
        compl = _as_dict(latest.get("complementarios"))
        txt = _as_dict(latest.get("secciones_texto"))

        sexo = ""
        pac_maestro = pacientes_por_dni.get(dni) or {}
        if pac_maestro.get("sexo"):
            sexo = str(pac_maestro.get("sexo")).strip().upper()
        if not sexo:
            for v in reversed(visits):
                s = str(_as_dict(_as_dict(v.get("data")).get("paciente")).get("sexo") or "").strip().upper()
                if s:
                    sexo = s
                    break
        nombre_str = str(pac.get("nombre") or pac_maestro.get("nombre") or "").strip()
        genero = _infer_gender(sexo, nombre_str)
        if genero in ("F", "M"):
            genero_conocido += 1
            gen_acc[genero]["pacientes"] += 1
            if genero == "F":
                genero_fem += 1
        else:
            gen_sin_definir += 1

        birth_str = pac.get("fecha_nacimiento")
        if not birth_str:
            for v in reversed(visits):
                b = _as_dict(_as_dict(v.get("data")).get("paciente")).get("fecha_nacimiento")
                if b:
                    birth_str = b
                    break
        edad_act = get_age(birth_str)
        if edad_act > 0:
            edades_actuales.append(edad_act)
            if genero in ("F", "M"):
                gen_acc[genero]["edades_act"].append(edad_act)

        fecha_inicio_enf = None
        for v in reversed(visits):
            fi = _as_dict(_as_dict(v.get("data")).get("enfermedad")).get("fecha_inicio")
            if fi:
                fecha_inicio_enf = fi
                break
        ref_dx = fecha_inicio_enf or _as_dict(earliest.get("consulta")).get("fecha")
        edad_dx = get_age(birth_str, ref=ref_dx)
        if edad_dx > 0:
            edades_diagnostico.append(edad_dx)
            if genero in ("F", "M"):
                gen_acc[genero]["edades_dx"].append(edad_dx)

        if not _es_paciente_em(visits):
            continue
        pacientes_em += 1

        dmt_activo = "Sin Tratamiento"
        potencia_activa = "sin_tratamiento"
        soportes_paciente = set()

        for t in trats:
            if not isinstance(t, dict) or str(t.get("estado") or "").lower() != "activo":
                continue
            med_raw = str(t.get("molecula") or t.get("droga") or "")
            med_clean = med_raw.split("(")[0].strip()
            if not med_clean or med_clean == "Sin Tratamiento":
                continue

            pot = clasificar_potencia(med_clean)
            if pot in ("alta_eficacia", "moderada"):
                if potencia_activa != "alta_eficacia":
                    dmt_activo = med_clean
                    potencia_activa = pot
            elif pot == "soporte":
                soportes_paciente.add(med_clean)

        if dmt_activo != "Sin Tratamiento":
            dmts_count[dmt_activo] = dmts_count.get(dmt_activo, 0) + 1
        for sop in soportes_paciente:
            soporte_count[sop] = soporte_count.get(sop, 0) + 1

        forma = None
        for v in reversed(visits):
            f_val = str(_as_dict(_as_dict(v.get("data")).get("enfermedad")).get("forma") or "").strip().upper()
            if f_val in ("RR", "SP", "PP", "CIS"):
                forma = f_val
                break
        if not forma:
            forma = "Sin especificar"
        formas_clinicas[forma][potencia_activa] += 1

        brotes_paciente = 0
        edss_series = []
        primera_fecha_edss_6 = None
        tiene_boc_realizada = False
        tiene_boc_positiva = False
        tiene_atrofia = False
        ultimo_dmt_visto = None
        switches_dmt = 0

        for v in visits:
            try:
                v_data = _as_dict(v.get("data"))
                v_txt = _as_dict(v_data.get("secciones_texto"))
                v_compl = _as_dict(v_data.get("complementarios"))
                v_enf = _as_dict(v_data.get("enfermedad"))

                # Contar switches de DMT a lo largo del historial
                v_trats = _as_list(v_data.get("tratamientos"))
                dmt_visita = None
                for vt in v_trats:
                    if not isinstance(vt, dict) or str(vt.get("estado") or "").lower() != "activo":
                        continue
                    m_clean = str(vt.get("molecula") or vt.get("droga") or "").split("(")[0].strip()
                    if m_clean and clasificar_potencia(m_clean) in ("alta_eficacia", "moderada"):
                        dmt_visita = m_clean
                        break
                if dmt_visita:
                    if ultimo_dmt_visto and dmt_visita != ultimo_dmt_visto:
                        switches_dmt += 1
                    ultimo_dmt_visto = dmt_visita

                edss_val = _parse_edss(v_enf)
                if edss_val is not None:
                    edss_series.append(edss_val)
                    if v["fecha_dt"].year > 1900:
                        edss_por_anio.setdefault(v["fecha_dt"].year, []).append(edss_val)
                        if edss_val >= 6.0 and primera_fecha_edss_6 is None:
                            primera_fecha_edss_6 = v["fecha_dt"]

                full_v_txt = _strip_accents(
                    f"{v_txt.get('evolucion') or ''} {v_txt.get('comentario') or ''} {v_txt.get('sintomas_principales') or ''}"
                )
                negado_brote = any(neg in full_v_txt for neg in ["libre de reca", "sin reca", "sin nuevos brotes", "sin brotes"])
                if not negado_brote and re.search(
                    r"(present[oó]|nuevo|actual|reciente|episodio de|internacion por).{0,40}(brote|recaida|neuritis optica|mielitis)",
                    full_v_txt
                ):
                    brotes_paciente += 1

                lcr = _as_dict(v_compl.get("puncion_lumbar"))
                if lcr.get("realizada") or lcr.get("bandas"):
                    tiene_boc_realizada = True
                    if "positiv" in _strip_accents(lcr.get("bandas")):
                        tiene_boc_positiva = True

                rmn_visit_list = _as_list(v_compl.get("rmn"))
                for r in rmn_visit_list:
                    if not isinstance(r, dict):
                        continue
                    r_dt = _parse_date(r.get("fecha"))
                    if r_dt and 1995 <= r_dt.year <= 2030:
                        bienio_start = (r_dt.year // 2) * 2
                        act_r = _strip_accents(r.get("actividad"))
                        gd_r = _strip_accents(r.get("gd"))
                        r_activa = (
                            ("activa" in act_r and "inactiva" not in act_r and "sin actividad" not in act_r)
                            or ("captante" in gd_r and "no captante" not in gd_r)
                            or ("positiv" in gd_r and "negativ" not in gd_r)
                        )
                        mapa_bienio = rmn_por_bienio.setdefault(bienio_start, {})
                        mapa_bienio[dni] = mapa_bienio.get(dni, False) or r_activa

                rmn_texts = " ".join(
                    f"{r.get('hallazgos', '')} {r.get('conclusion', '')}"
                    for r in rmn_visit_list if isinstance(r, dict)
                )
                estudios_blob = _strip_accents(f"{v_txt.get('estudios') or ''} {rmn_texts}")
                if any(term in estudios_blob for term in ["atrofia", "perdida de volumen", "signos involutivos"]):
                    if not any(neg in estudios_blob for neg in ["sin atrofia", "no se observa atrofia", "sin signos involutivos"]):
                        tiene_atrofia = True
            except Exception:
                continue

        if primera_fecha_edss_6 and fecha_inicio_enf:
            inicio_dt = _parse_date(fecha_inicio_enf)
            if inicio_dt and inicio_dt.year > 1900:
                diff_anios = (primera_fecha_edss_6 - inicio_dt).days / 365.25
                if 0 < diff_anios < 60:
                    tiempos_a_edss_6.append(diff_anios)

        if tiene_boc_realizada:
            boc_total += 1
            if tiene_boc_positiva:
                boc_pos += 1
        if tiene_atrofia:
            atrofia_count += 1

        valid_dates = [v["fecha_dt"] for v in visits if v["fecha_dt"].year > 1900]
        if len(valid_dates) >= 2:
            anios = max((valid_dates[-1] - valid_dates[0]).days / 365.25, 1.0)
        else:
            anios = 1.0
        total_brotes_cohorte += brotes_paciente
        total_anios_seguimiento += anios

        actividad_rmn = False
        rmn_list = _select_recent_rmns(_as_list(compl.get("rmn")), latest_dt)
        if rmn_list:
            for r in rmn_list:
                act = _strip_accents(r.get("actividad"))
                gd = _strip_accents(r.get("gd"))
                es_activa = "activa" in act and "inactiva" not in act and "sin actividad" not in act
                es_captante = (
                    ("captante" in gd and "no captante" not in gd)
                    or ("positiv" in gd and "negativ" not in gd)
                )
                if es_activa or es_captante:
                    actividad_rmn = True
            if actividad_rmn:
                rmn_stats["activos"] += 1
            else:
                rmn_stats["inactivos"] += 1

        full_latest_txt = _strip_accents(f"{txt.get('evolucion') or ''} {txt.get('comentario') or ''}")
        negado_latest = any(neg in full_latest_txt for neg in ["libre de reca", "sin reca", "sin nuevos brotes", "sin brotes"])
        brote_reciente = (not negado_latest) and bool(
            re.search(r"(present[oó]|nuevo|actual|reciente).{0,40}(brote|recaida|episodio)", full_latest_txt)
        )

        progresion_edss = False
        if len(edss_series) >= 2:
            delta = edss_series[-1] - edss_series[-2]
            umbral = 0.5 if edss_series[-2] >= 5.5 else 1.0
            if delta >= umbral:
                progresion_edss = True

        if rmn_list or len(edss_series) >= 2 or brote_reciente or negado_latest:
            neda_evaluables += 1
            es_neda_ok = (not actividad_rmn and not brote_reciente and not progresion_edss)
            if es_neda_ok:
                neda_count += 1
            else:
                if actividad_rmn:
                    neda_fail_rmn += 1
                if brote_reciente:
                    neda_fail_brotes += 1
                if progresion_edss:
                    neda_fail_edss += 1
            if genero in ("F", "M"):
                gen_acc[genero]["neda_eval"] += 1
                if es_neda_ok:
                    gen_acc[genero]["neda_ok"] += 1

        if genero in ("F", "M"):
            ga = gen_acc[genero]
            ga["pacientes_em"] += 1
            ga["brotes"] += brotes_paciente
            ga["anios"] += anios
            if edss_series:
                ga["edss"].append(edss_series[-1])
            if potencia_activa in ("alta_eficacia", "moderada", "sin_tratamiento"):
                ga[potencia_activa] += 1
            if forma in ga["formas"]:
                ga["formas"][forma] += 1

            if genero == "F" and 18 <= edad_act <= 45:
                mef_total += 1
                if potencia_activa == "alta_eficacia":
                    mef_alta += 1
                elif potencia_activa == "moderada":
                    mef_mod += 1
                dmt_low = _strip_accents(dmt_activo)
                if any(k in dmt_low for k in RIESGO_GESTACIONAL):
                    mef_riesgo += 1

        motivos_alerta = []
        if actividad_rmn:
            motivos_alerta.append("RMN activa/captante")
        if progresion_edss:
            motivos_alerta.append("Progresión EDSS")
        if brote_reciente:
            motivos_alerta.append("Brote reciente")
        if switches_dmt >= 2:
            motivos_alerta.append(f"{switches_dmt} switches DMT")
        if motivos_alerta:
            alertas_clinicas.append({
                "dni": dni,
                "nombre": nombre_str or "Paciente",
                "motivos": motivos_alerta,
                "ultimo_edss": edss_series[-1] if edss_series else None,
                "ultima_consulta": visits[-1].get("fecha_str") if visits[-1].get("fecha_dt").year > 1900 else None,
                "switches_dmt": switches_dmt,
            })

        if brote_reciente or actividad_rmn or progresion_edss or "falla" in full_latest_txt:
            motivos.append("Falla Terapéutica")
        elif any(x in full_latest_txt for x in ["adverso", "intolerancia", "toxicidad"]):
            motivos.append("Seguridad/EA")
        elif "embarazo" in full_latest_txt:
            motivos.append("Planificación Familiar")
        elif re.search(r"inicio\s+(de\s+)?(tratamiento|dmt|terapia|medicacion)", full_latest_txt):
            motivos.append("Inicio Tratamiento")
        else:
            motivos.append("Continuidad / Estable")

    formas_chart = [
        {"forma": k, **v}
        for k, v in formas_clinicas.items()
        if k != "Sin especificar" or sum(v.values()) > 0
    ]

    uso_dmt_chart = [
        {
            "dmt": k,
            "pacientes": v,
            "color": "#0ea5e9" if clasificar_potencia(k) == "alta_eficacia" else "#64748b"
        }
        for k, v in sorted(dmts_count.items(), key=lambda x: x[1], reverse=True)
    ]

    soporte_chart = [
        {"name": k, "value": v, "color": "#003e66"}
        for k, v in sorted(soporte_count.items(), key=lambda x: x[1], reverse=True)
    ]

    c_mot = Counter(motivos)
    t_mot = sum(c_mot.values()) or 1
    colores_mot = {
        "Falla Terapéutica": "#ef4444",
        "Seguridad/EA": "#f59e0b",
        "Continuidad / Estable": "#94a3b8",
        "Planificación Familiar": "#10b981",
        "Inicio Tratamiento": "#3b82f6"
    }
    motivos_chart = [
        {"motivo": k, "porcentaje": round((v / t_mot) * 100), "color": colores_mot.get(k, "#cbd5e1")}
        for k, v in c_mot.items()
    ]

    edss_hist_chart = [
        {"anio": str(anio), "edss_promedio": round(sum(vals) / len(vals), 2)}
        for anio, vals in sorted(edss_por_anio.items())
    ]

    if rmn_por_bienio:
        actividad_rmn_bianual = [
            {
                "periodo": f"{anio}-{anio + 1}",
                "activos": sum(1 for es_act in mapa.values() if es_act),
                "inactivos": sum(1 for es_act in mapa.values() if not es_act),
            }
            for anio, mapa in sorted(rmn_por_bienio.items())
        ]
    else:
        actividad_rmn_bianual = [{"periodo": "Actual", "activos": rmn_stats["activos"], "inactivos": rmn_stats["inactivos"]}]

    alertas_clinicas.sort(
        key=lambda a: (len(a["motivos"]), a["ultima_consulta"] or ""),
        reverse=True,
    )

    def _build_gen_summary(g_key: str) -> dict:
        ga = gen_acc[g_key]
        return {
            "pacientes": ga["pacientes"],
            "pacientes_em": ga["pacientes_em"],
            "edad_media_diagnostico": int(round(sum(ga["edades_dx"]) / len(ga["edades_dx"]))) if ga["edades_dx"] else None,
            "edad_media_actual": int(round(sum(ga["edades_act"]) / len(ga["edades_act"]))) if ga["edades_act"] else None,
            "edss_promedio": round(sum(ga["edss"]) / len(ga["edss"]), 2) if ga["edss"] else None,
            "neda3_porcentaje": int(round((ga["neda_ok"] / ga["neda_eval"]) * 100)) if ga["neda_eval"] else None,
            "neda3_evaluables": ga["neda_eval"],
            "arr_promedio": round(ga["brotes"] / ga["anios"], 2) if ga["anios"] else None,
            "dmt_alta_eficacia": ga["alta_eficacia"],
            "dmt_moderada": ga["moderada"],
            "sin_tratamiento": ga["sin_tratamiento"],
            "formas": ga["formas"],
        }

    total_f = gen_acc["F"]["pacientes"]
    total_m = gen_acc["M"]["pacientes"]
    ratio_fm = f"{round(total_f / total_m, 1)}:1" if total_m > 0 else None

    resultado = {
        "resumen_general": {
            "total_pacientes": total,
            "pacientes_em": pacientes_em,
            "historias_registradas": total_registradas,
            "promedio_edad_diagnostico": int(round(sum(edades_diagnostico) / len(edades_diagnostico))) if edades_diagnostico else 0,
            "promedio_edad_actual": int(round(sum(edades_actuales) / len(edades_actuales))) if edades_actuales else 0,
            "porcentaje_femenino": int(round((genero_fem / genero_conocido) * 100)) if genero_conocido else 0
        },
        "kpis_em": {
            "pacientes_neda3": round(neda_count / neda_evaluables, 2) if neda_evaluables else 0.0,
            "neda3_estables": neda_count,
            "neda3_evaluables": neda_evaluables,
            "neda3_actividad_desglose": {
                "rmn": neda_fail_rmn,
                "brotes": neda_fail_brotes,
                "edss": neda_fail_edss,
            },
            "arr_promedio": round(total_brotes_cohorte / total_anios_seguimiento, 2) if total_anios_seguimiento else 0.0,
            "tiempo_a_edss_6_0_promedio": round(sum(tiempos_a_edss_6) / len(tiempos_a_edss_6), 1) if tiempos_a_edss_6 else None,
            "porcentaje_boc_positivas": int(round((boc_pos / boc_total) * 100)) if boc_total else 0
        },
        "discapacidad_y_progression": {
            "relacion_forma_terapia": formas_chart,
            "edss_progresion_historica": edss_hist_chart
        },
        "tratamiento_dmt": {
            "uso_dmt_actual": uso_dmt_chart,
            "motivos_cambio_dmt": motivos_chart
        },
        "neuroimagen": {
            "conteo_lcr": boc_total,
            "conteo_rmn_total": rmn_stats["activos"] + rmn_stats["inactivos"],
            "porcentaje_atrofia_reportada": int(round((atrofia_count / pacientes_em) * 100)) if pacientes_em else 0,
            "actividad_rmn_bianual": actividad_rmn_bianual
        },
        "tratamiento_soporte": soporte_chart,
        "alertas_clinicas": alertas_clinicas,
        "analisis_por_genero": {
            "ratio_fm": ratio_fm,
            "totales": {"F": total_f, "M": total_m, "sin_definir": gen_sin_definir},
            "por_genero": {
                "F": _build_gen_summary("F"),
                "M": _build_gen_summary("M"),
            },
            "mujeres_edad_fertil": {
                "total": mef_total,
                "con_dmt_alta_eficacia": mef_alta,
                "con_dmt_moderada": mef_mod,
                "con_terapia_riesgo_gestacional": mef_riesgo,
            },
        },
    }

    _REPORT_CACHE["key"] = cache_key
    _REPORT_CACHE["data"] = resultado
    return resultado