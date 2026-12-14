export const OBRAS_SOCIALES_CATALOGO: string[] = [
  "IOMA",
  "OSDE",
  "PAMI",
  "Swiss Medical",
  "Galeno",
  "Medifé",
  "OMINT",
  "Sancor Salud",
  "Medicus",
  "Accord Salud",
  "Unión Personal",
  "OSECAC",
  "Incluir Salud",
  "AMEBPBA (Banco Provincia)",
  "AMI (ASOME)",
  "IOSFA",
  "OSDEPYM",
  "OSPE",
  "OSPIP",
  "OSPLAD",
  "OSPAT",
  "OSPJN",
  "OSPRERA",
  "OSUTHGRA",
  "OSMATA",
  "OSFATLYF",
  "OSOCNA",
  "Avalian",
  "Jerárquicos Salud",
  "Federada Salud",
  "Prevención Salud",
  "Primedic Salud",
  "Construir Salud (OSPECON)",
  "Luis Pasteur",
  "ObSBA",
  "DOSUBA",
  "DASPU",
  "OSUNLP",
  "IAPOS",
  "APROSS",
  "OSEP",
  "DOSEP",
  "IOSPER",
  "INSSSEP",
  "IPSST",
  "ISSN",
  "IPROSS",
  "SEROS",
  "Hospital Italiano",
  "Hospital Alemán",
  "Hospital Británico",
  "CEMIC",
  "William Hope",
  "Staff Médico",
  "Particular",
];

const NEGACIONES_OS = new Set([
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
]);

const REGLAS_OBRA_SOCIAL: Array<[RegExp, string]> = [
  [/\bosdepym\b/i, "OSDEPYM"],
  [/\bosde\b/i, "OSDE"],
  [/\bpami\b|i\s*\.?\s*n\s*\.?\s*s\s*\.?\s*s\s*\.?\s*j\s*\.?\s*(?:y\s*)?p\b|instituto\s+nacional\s+de\s+servicios\s+sociales/i, "PAMI"],
  [/\bioma\b/i, "IOMA"],
  [/incluir\s+salud|\bprofe\b/i, "Incluir Salud"],
  [/\bamebpba\b|banco\s+provincia/i, "AMEBPBA (Banco Provincia)"],
  [/\basome\b|\bami\b/i, "AMI (ASOME)"],
  [/swiss\s*medical|\bsmg\b/i, "Swiss Medical"],
  [/\bgaleno\b/i, "Galeno"],
  [/\bmedife\b/i, "Medifé"],
  [/\bomint\b/i, "OMINT"],
  [/\bsancor(?:\s+salud)?\b/i, "Sancor Salud"],
  [/\bmedicus\b/i, "Medicus"],
  [/\baccord(?:\s+salud)?\b/i, "Accord Salud"],
  [/union\s+personal/i, "Unión Personal"],
  [/\bosecac\b|empleados\s+de\s+comercio/i, "OSECAC"],
  [/\bospe\b/i, "OSPE"],
  [/\bospip\b/i, "OSPIP"],
  [/\bosocna\b/i, "OSOCNA"],
  [/\bprimedic(?:\s+salud)?\b/i, "Primedic Salud"],
  [/\bavalian\b|aca\s+salud/i, "Avalian"],
  [/\bjerarquicos(?:\s+salud)?\b/i, "Jerárquicos Salud"],
  [/\bfederada(?:\s+salud)?\b/i, "Federada Salud"],
  [/prevencion\s+salud/i, "Prevención Salud"],
  [/\biosfa\b|\bdiba\b|\biose\b|\bdibpfa\b/i, "IOSFA"],
  [/\biapos\b/i, "IAPOS"],
  [/\bapross\b/i, "APROSS"],
  [/\bosep\b/i, "OSEP"],
  [/\bdosep\b/i, "DOSEP"],
  [/\biosper\b/i, "IOSPER"],
  [/\binsssep\b/i, "INSSSEP"],
  [/\bipsst\b/i, "IPSST"],
  [/\bissn\b/i, "ISSN"],
  [/\bipross\b/i, "IPROSS"],
  [/\bseros\b/i, "SEROS"],
  [/\bobsba\b|\bosba\b/i, "ObSBA"],
  [/\bdosuba\b/i, "DOSUBA"],
  [/\bdaspu\b/i, "DASPU"],
  [/\bosunlp\b/i, "OSUNLP"],
  [/\bosplad\b/i, "OSPLAD"],
  [/\bospat\b/i, "OSPAT"],
  [/\bospjn\b/i, "OSPJN"],
  [/\bosprera\b/i, "OSPRERA"],
  [/\bosuthgra\b|\buthgra\b/i, "OSUTHGRA"],
  [/\bosmata\b|\bsmata\b/i, "OSMATA"],
  [/construir\s+salud|\buocra\b|\bospecon\b/i, "Construir Salud (OSPECON)"],
  [/\bosfatlyf\b/i, "OSFATLYF"],
  [/luis\s+pasteur/i, "Luis Pasteur"],
  [/hospital\s+italiano/i, "Hospital Italiano"],
  [/hospital\s+aleman/i, "Hospital Alemán"],
  [/hospital\s+britanico/i, "Hospital Británico"],
  [/\bcemic\b/i, "CEMIC"],
  [/william\s+hope/i, "William Hope"],
  [/staff\s+medico/i, "Staff Médico"],
];

export function normalizarObraSocial(raw?: string | null): string | null {
  if (!raw) return null;
  const txt = raw.replace(/\s+/g, " ").replace(/^[\s.,\-_:/;]+|[\s.,\-_:/;]+$/g, "");
  if (!txt || /^[-_.\s]+$/.test(txt)) return null;

  const low = txt
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();

  if (NEGACIONES_OS.has(low)) return null;
  if (low === "particular") return "Particular";

  const compact = low.replace(/\./g, "").replace(/\s+/g, " ").trim();
  for (const [pattern, canonical] of REGLAS_OBRA_SOCIAL) {
    if (pattern.test(compact)) return canonical;
  }

  const cleaned = txt
    .replace(/\(\s*(?:plan\s*)?\d{2,4}\s*\)/gi, "")
    .replace(/\bplan\s+[a-z0-9-]+$/gi, "")
    .replace(/\s+/g, " ")
    .replace(/^[\s.,\-_:/;]+|[\s.,\-_:/;]+$/g, "");

  return cleaned || null;
}
