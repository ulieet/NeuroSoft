export interface DatosPacienteSensibles {
  nombre?: string | null
  apellido?: string | null
  dni?: string | null
  id?: string | null
  nro_afiliado?: string | null
  numeroAfiliado?: string | null
}

const STOPWORDS_NOMBRE = new Set([
  "de",
  "del",
  "la",
  "las",
  "los",
  "el",
  "san",
  "santa",
  "paciente",
  "desconocido",
  "desconocida",
])

function fnv1aHash(input: string): number {
  let hash = 0x811c9dc5
  for (let i = 0; i < input.length; i++) {
    hash ^= input.charCodeAt(i)
    hash = Math.imul(hash, 0x01000193)
  }
  return hash >>> 0
}

function normalizarDigitos(valor?: string | null): string {
  if (!valor) return ""
  return String(valor).replace(/\D/g, "")
}

export function generarCodigoPaciente(
  dni?: string | null,
  nombre?: string | null,
  apellido?: string | null
): string {
  const dniLimpio = normalizarDigitos(dni)
  const nombreComp = `${apellido || ""} ${nombre || ""}`.trim().toLowerCase()
  const semilla = dniLimpio || nombreComp || "sin-id"
  const num = (fnv1aHash(semilla) % 9000) + 1000
  return `Paciente #${num}`
}

export function enmascararDni(dni?: string | null): string {
  const digitos = normalizarDigitos(dni)
  if (!digitos) return "—"
  return "••.•••.•••"
}

export function enmascararFechaNacimiento(fecha?: string | null): string {
  if (!fecha || !String(fecha).trim()) return "—"
  const str = String(fecha).trim()
  const matchAnio = str.match(/\b(19\d{2}|20\d{2})\b/)
  if (matchAnio) {
    return `••/••/${matchAnio[1]}`
  }
  return "••/••/••••"
}

export function enmascararDatoSensible(valor?: string | null): string {
  if (!valor || !String(valor).trim()) return "—"
  return "••••••••"
}

export function enmascararNombreArchivo(filename?: string | null, index?: number): string {
  if (!filename || !String(filename).trim()) return "documento_clinico"
  const raw = String(filename).trim()
  const dotIdx = raw.lastIndexOf(".")
  const ext = dotIdx > 0 ? raw.slice(dotIdx).toLowerCase() : ""
  if (typeof index === "number" && Number.isFinite(index) && index >= 0) {
    return `documento_${String(index + 1).padStart(3, "0")}${ext}`
  }
  const code = (fnv1aHash(raw.toLowerCase()) % 9000) + 1000
  return `documento_${code}${ext}`
}

function escapeRegExp(str: string): string {
  return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
}

export function sanitizarTextoClinico(
  texto?: string | null,
  paciente?: DatosPacienteSensibles | null
): string {
  if (!texto) return ""
  let resultado = String(texto)
  if (!paciente) return resultado

  const nombreCompleto = `${paciente.apellido || ""} ${paciente.nombre || ""}`
    .replace(/,/g, " ")
    .trim()

  const tokensNombre = nombreCompleto
    .split(/\s+/)
    .map((t) => t.trim())
    .filter((t) => t.length >= 3 && !STOPWORDS_NOMBRE.has(t.toLowerCase()))

  // Ordenar por longitud descendente para evitar reemplazos parciales
  const tokensUnicos = Array.from(new Set(tokensNombre)).sort((a, b) => b.length - a.length)
  for (const token of tokensUnicos) {
    const regex = new RegExp(`\\b${escapeRegExp(token)}\\b`, "gi")
    resultado = resultado.replace(regex, "[PACIENTE]")
  }

  // Colapsar menciones repetidas consecutivas: "[PACIENTE], [PACIENTE]" -> "[PACIENTE]"
  resultado = resultado.replace(/(\[PACIENTE\][\s,]*){2,}/g, "[PACIENTE] ")

  const dniDigits = normalizarDigitos(paciente.dni || paciente.id)
  if (dniDigits.length >= 6) {
    const patternDni = dniDigits.split("").join("[.\\-\\s]?")
    resultado = resultado.replace(new RegExp(patternDni, "g"), "[DNI]")
  }

  const afiliadoRaw = paciente.nro_afiliado || paciente.numeroAfiliado
  const afiliadoDigits = normalizarDigitos(afiliadoRaw)
  if (afiliadoDigits.length >= 5) {
    const patternAf = afiliadoDigits.split("").join("[.\\-\\/\\s]?")
    resultado = resultado.replace(new RegExp(patternAf, "g"), "[AFILIADO]")
  }

  return resultado.trim()
}
