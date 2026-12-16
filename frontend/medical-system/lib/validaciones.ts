export function getHoyIso(): string {
  const now = new Date()
  const y = now.getFullYear()
  const m = String(now.getMonth() + 1).padStart(2, "0")
  const d = String(now.getDate()).padStart(2, "0")
  return `${y}-${m}-${d}`
}

export function normalizarFechaAInputDate(valor?: string | null): string {
  if (!valor) return ""
  const s = String(valor).trim().split("T")[0].split(" ")[0]
  if (!s) return ""

  const iso = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/)
  if (iso) {
    const y = Number(iso[1])
    const m = Number(iso[2])
    const d = Number(iso[3])
    if (esFechaCalendarioValida(y, m, d)) {
      return `${String(y).padStart(4, "0")}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`
    }
    return ""
  }

  const latam = s.match(/^(\d{1,2})[\/\-](\d{1,2})[\/\-](\d{4})$/)
  if (latam) {
    const d = Number(latam[1])
    const m = Number(latam[2])
    const y = Number(latam[3])
    if (esFechaCalendarioValida(y, m, d)) {
      return `${String(y).padStart(4, "0")}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`
    }
    return ""
  }

  return ""
}

export function esFechaCalendarioValida(y: number, m: number, d: number): boolean {
  if (!Number.isInteger(y) || !Number.isInteger(m) || !Number.isInteger(d)) return false
  if (y < 1900 || y > 2100 || m < 1 || m > 12 || d < 1 || d > 31) return false
  const dt = new Date(Date.UTC(y, m - 1, d))
  return dt.getUTCFullYear() === y && dt.getUTCMonth() === m - 1 && dt.getUTCDate() === d
}

export function validarFechaIso(
  fechaIso: string | null | undefined,
  etiqueta: string,
  opciones: { obligatoria?: boolean; permitirFutura?: boolean; minAnio?: number } = {}
): string | null {
  const { obligatoria = false, permitirFutura = false, minAnio = 1900 } = opciones
  const limpia = (fechaIso || "").trim()

  if (!limpia) {
    return obligatoria ? `El campo "${etiqueta}" es obligatorio.` : null
  }

  const match = limpia.match(/^(\d{4})-(\d{2})-(\d{2})$/)
  if (!match) {
    return `El campo "${etiqueta}" no tiene una fecha válida.`
  }

  const y = Number(match[1])
  const m = Number(match[2])
  const d = Number(match[3])

  if (!esFechaCalendarioValida(y, m, d) || y < minAnio) {
    return `El campo "${etiqueta}" contiene una fecha inválida (año mínimo ${minAnio}).`
  }

  if (!permitirFutura && limpia > getHoyIso()) {
    return `El campo "${etiqueta}" no puede ser una fecha futura.`
  }

  return null
}

export function validarDni(dni?: string | null, obligatorio = false): string | null {
  const raw = (dni || "").trim()
  if (!raw) {
    return obligatorio ? "El DNI es obligatorio." : null
  }
  const digitos = raw.replace(/\D/g, "")
  if (digitos.length < 6 || digitos.length > 9) {
    return "El DNI debe contener entre 6 y 9 dígitos numéricos."
  }
  return null
}

export function validarCoherenciaFechasClinicas(params: {
  fechaNacimiento?: string | null
  fechaInicio?: string | null
  fechaConsulta?: string | null
}): string | null {
  const nac = normalizarFechaAInputDate(params.fechaNacimiento)
  const ini = normalizarFechaAInputDate(params.fechaInicio)
  const cons = normalizarFechaAInputDate(params.fechaConsulta)

  if (nac && cons && cons < nac) {
    return "La fecha de consulta no puede ser anterior a la fecha de nacimiento del paciente."
  }
  if (nac && ini && ini < nac) {
    return "La fecha de inicio de síntomas no puede ser anterior a la fecha de nacimiento."
  }
  if (ini && cons && ini > cons) {
    return "La fecha de inicio de síntomas no puede ser posterior a la fecha de consulta."
  }
  return null
}
