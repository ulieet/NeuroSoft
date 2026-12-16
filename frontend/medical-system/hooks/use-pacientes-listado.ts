"use client"

import { useState, useEffect, useMemo, useCallback } from "react"
import { getPacientes, normalizarDni, PacienteBackend } from "@/lib/api-pacientes"
import { listarHistorias } from "@/lib/api-historias"
import { normalizarObraSocial } from "@/lib/obras-sociales"
import { usePrivacy } from "@/components/privacy-provider"

export interface FiltrosPaciente {
  obra_social: string
  edss: string
  genero: string
}

export type SortOrderPacientes = "asc" | "desc" | "edss_desc" | "edss_asc"

export interface ResumenEdssPaciente {
  ultimoEdss: number | null
  tieneCambioEdss: boolean
  cantidadConEdss: number
}

const EDSS_VACIO: ResumenEdssPaciente = {
  ultimoEdss: null,
  tieneCambioEdss: false,
  cantidadConEdss: 0,
}

function coincideFiltroEdss(resumen: ResumenEdssPaciente, filtroEdss: string): boolean {
  if (!filtroEdss || filtroEdss === "todas") return true
  const { ultimoEdss, tieneCambioEdss } = resumen
  if (filtroEdss === "con_edss") return ultimoEdss !== null
  if (filtroEdss === "sin_edss") return ultimoEdss === null
  if (filtroEdss === "con_cambio") return tieneCambioEdss
  if (ultimoEdss === null) return false
  if (filtroEdss === "leve") return ultimoEdss <= 2.5
  if (filtroEdss === "moderado") return ultimoEdss >= 3.0 && ultimoEdss <= 5.5
  if (filtroEdss === "severo") return ultimoEdss >= 6.0 && ultimoEdss <= 7.5
  if (filtroEdss === "avanzado") return ultimoEdss >= 8.0
  return true
}

export function usePacientesListado() {
  const { privacyMode, formatNombre } = usePrivacy()
  const [pacientes, setPacientes] = useState<PacienteBackend[]>([])
  const [estaCargando, setEstaCargando] = useState(true)
  const [conteosHistorias, setConteosHistorias] = useState<Record<string, number>>({})
  const [edssPorPaciente, setEdssPorPaciente] = useState<Record<string, ResumenEdssPaciente>>({})
  const [terminoBusqueda, setTerminoBusqueda] = useState("")
  const [filtros, setFiltros] = useState<FiltrosPaciente>({ obra_social: "todas", edss: "todas", genero: "todos" })
  const [sortOrder, setSortOrder] = useState<SortOrderPacientes>("asc")

  const cargarPacientes = useCallback(async () => {
    setEstaCargando(true)
    try {
      const [dataPacientes, dataHistorias] = await Promise.all([
        getPacientes(),
        listarHistorias(10000),
      ])

      const conteosPorDni: Record<string, number> = {}
      const medicionesPorDni: Record<string, Array<{ fechaTs: number; edss: number }>> = {}

      for (const h of dataHistorias) {
        const pac = h.paciente as ({ dni?: string | null; id?: string | null } | undefined)
        const dniHistoria = normalizarDni(pac?.dni) || normalizarDni(pac?.id)
        if (!dniHistoria) continue

        conteosPorDni[dniHistoria] = (conteosPorDni[dniHistoria] || 0) + 1

        if (h.edss !== null && h.edss !== undefined && h.edss !== "") {
          const parsed = typeof h.edss === "number" ? h.edss : parseFloat(String(h.edss).replace(",", "."))
          if (Number.isFinite(parsed)) {
            const fechaTs = h.fecha_consulta ? new Date(h.fecha_consulta).getTime() : 0
            if (!medicionesPorDni[dniHistoria]) medicionesPorDni[dniHistoria] = []
            medicionesPorDni[dniHistoria].push({
              fechaTs: Number.isFinite(fechaTs) ? fechaTs : 0,
              edss: parsed,
            })
          }
        }
      }

      const counts: Record<string, number> = {}
      const edssMap: Record<string, ResumenEdssPaciente> = {}
      for (const p of dataPacientes) {
        const dniPaciente = normalizarDni(p.dni) || normalizarDni(p.id)
        counts[p.id] = dniPaciente ? (conteosPorDni[dniPaciente] || 0) : 0

        const meds = dniPaciente ? medicionesPorDni[dniPaciente] : undefined
        if (meds && meds.length > 0) {
          const ordenadas = [...meds].sort((a, b) => a.fechaTs - b.fechaTs)
          const valoresUnicos = new Set(ordenadas.map(m => m.edss))
          edssMap[p.id] = {
            ultimoEdss: ordenadas[ordenadas.length - 1].edss,
            tieneCambioEdss: valoresUnicos.size > 1,
            cantidadConEdss: ordenadas.length,
          }
        } else {
          edssMap[p.id] = EDSS_VACIO
        }
      }

      setPacientes(dataPacientes)
      setConteosHistorias(counts)
      setEdssPorPaciente(edssMap)
    } catch (error) {
      console.error("Error:", error)
    } finally {
      setEstaCargando(false)
    }
  }, [])

  useEffect(() => { cargarPacientes() }, [cargarPacientes])

  const pacientesFiltrados = useMemo(() => {
    return pacientes.filter((p) => {
      const nombreVisible = formatNombre(p.nombre, p.dni)
      const nombreLimpio = nombreVisible.toLowerCase().replace(/,/g, '')
      const terminoLimpio = terminoBusqueda.toLowerCase()
      const dniPaciente = privacyMode ? "" : (p.dni || "")
      const coincideBusqueda = !terminoLimpio || nombreLimpio.includes(terminoLimpio) || dniPaciente.includes(terminoBusqueda)
      const osPaciente = normalizarObraSocial(p.obra_social) || "Particular"
      const coincideOS = filtros.obra_social === "todas" || osPaciente === filtros.obra_social
      const resumenEdss = edssPorPaciente[p.id] || EDSS_VACIO
      const coincideEdss = coincideFiltroEdss(resumenEdss, filtros.edss)
      const coincideGenero =
        !filtros.genero ||
        filtros.genero === "todos" ||
        (filtros.genero === "F" && p.sexo === "F") ||
        (filtros.genero === "M" && p.sexo === "M") ||
        (filtros.genero === "presunto" && Boolean(p.sexo) && p.sexo_origen === "presunto") ||
        (filtros.genero === "pendiente" && !p.sexo)
      return coincideBusqueda && coincideOS && coincideEdss && coincideGenero
    }).sort((a, b) => {
      if (sortOrder === "edss_desc" || sortOrder === "edss_asc") {
        const edssA = edssPorPaciente[a.id]?.ultimoEdss
        const edssB = edssPorPaciente[b.id]?.ultimoEdss
        if (edssA === null && edssB === null) return 0
        if (edssA === null) return 1
        if (edssB === null) return -1
        return sortOrder === "edss_desc" ? edssB - edssA : edssA - edssB
      }
      const nombreA = formatNombre(a.nombre, a.dni)
      const nombreB = formatNombre(b.nombre, b.dni)
      return sortOrder === "asc" 
        ? nombreA.localeCompare(nombreB) 
        : nombreB.localeCompare(nombreA)
    })
  }, [pacientes, edssPorPaciente, terminoBusqueda, filtros, sortOrder, privacyMode, formatNombre])

  const obrasSocialesDisponibles = useMemo(() => {
    const unicas = new Set<string>()
    for (const p of pacientes) {
      unicas.add(normalizarObraSocial(p.obra_social) || "Particular")
    }
    return Array.from(unicas).sort((a, b) => a.localeCompare(b))
  }, [pacientes])

  return {
    pacientesFiltrados,
    estaCargando,
    obrasSocialesDisponibles,
    terminoBusqueda,
    setTerminoBusqueda,
    filtros,
    manejarCambioFiltro: (id: keyof FiltrosPaciente, value: string) => setFiltros(prev => ({ ...prev, [id]: value })),
    sortOrder,
    setSortOrder,
    limpiarFiltros: () => { setTerminoBusqueda(""); setFiltros({ obra_social: "todas", edss: "todas", genero: "todos" }) },
    cargarPacientes,
    obtenerConteoHistorias: (id: string) => conteosHistorias[id] || 0,
    obtenerResumenEdss: (id: string) => edssPorPaciente[id] || EDSS_VACIO,
    pacientesSinGenero: pacientes.filter((p) => !p.sexo).length,
    hayFiltrosActivos: terminoBusqueda !== "" || filtros.obra_social !== "todas" || filtros.edss !== "todas" || filtros.genero !== "todos"
  }
}