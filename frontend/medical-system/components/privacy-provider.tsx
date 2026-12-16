"use client"

import React, { createContext, useContext, useEffect, useState, useCallback, useMemo } from "react"
import {
  enmascararDatoSensible,
  enmascararDni,
  enmascararFechaNacimiento,
  enmascararNombreArchivo,
  generarCodigoPaciente,
  sanitizarTextoClinico,
  type DatosPacienteSensibles,
} from "@/lib/privacy"

const STORAGE_KEY = "neurosoft_privacy_mode"

interface PrivacyContextValue {
  privacyMode: boolean
  togglePrivacyMode: () => void
  setPrivacyMode: (enabled: boolean) => void
  formatNombre: (nombre?: string | null, dni?: string | null, apellido?: string | null) => string
  formatDni: (dni?: string | null) => string
  formatFechaNacimiento: (fecha?: string | null, formattedNormal?: string) => string
  formatAfiliado: (valor?: string | null) => string
  formatContacto: (valor?: string | null) => string
  formatNombreArchivo: (filename?: string | null, index?: number) => string
  sanitizeText: (texto?: string | null, paciente?: DatosPacienteSensibles | null) => string
  blurClass: string
}

const PrivacyContext = createContext<PrivacyContextValue | null>(null)

export function PrivacyProvider({ children }: { children: React.ReactNode }) {
  const [privacyMode, setPrivacyModeState] = useState(false)

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY)
      if (saved === "true") {
        setPrivacyModeState(true)
      }
    } catch {
      // Ignorar si localStorage no está disponible
    }

    const handleStorage = (e: StorageEvent) => {
      if (e.key === STORAGE_KEY) {
        setPrivacyModeState(e.newValue === "true")
      }
    }
    window.addEventListener("storage", handleStorage)
    return () => window.removeEventListener("storage", handleStorage)
  }, [])

  const setPrivacyMode = useCallback((enabled: boolean) => {
    setPrivacyModeState(enabled)
    try {
      window.localStorage.setItem(STORAGE_KEY, String(enabled))
    } catch {
      // Ignorar errores de storage
    }
  }, [])

  const togglePrivacyMode = useCallback(() => {
    setPrivacyModeState((prev) => {
      const next = !prev
      try {
        window.localStorage.setItem(STORAGE_KEY, String(next))
      } catch {
        // Ignorar errores de storage
      }
      return next
    })
  }, [])

  const value = useMemo<PrivacyContextValue>(() => {
    return {
      privacyMode,
      togglePrivacyMode,
      setPrivacyMode,
      formatNombre: (nombre, dni, apellido) => {
        if (privacyMode) {
          return generarCodigoPaciente(dni, nombre, apellido)
        }
        if (apellido && nombre) return `${apellido}, ${nombre}`
        return (apellido || nombre || "Paciente Desconocido").trim()
      },
      formatDni: (dni) => {
        if (privacyMode) return enmascararDni(dni)
        return dni && String(dni).trim() ? String(dni) : "—"
      },
      formatFechaNacimiento: (fecha, formattedNormal) => {
        if (privacyMode) return enmascararFechaNacimiento(fecha)
        if (formattedNormal !== undefined) return formattedNormal
        return fecha && String(fecha).trim() ? String(fecha) : "—"
      },
      formatAfiliado: (valor) => {
        if (privacyMode) return enmascararDatoSensible(valor)
        return valor && String(valor).trim() ? String(valor) : "—"
      },
      formatContacto: (valor) => {
        if (privacyMode) return enmascararDatoSensible(valor)
        return valor && String(valor).trim() ? String(valor) : "—"
      },
      formatNombreArchivo: (filename, index) => {
        if (privacyMode) return enmascararNombreArchivo(filename, index)
        return filename && String(filename).trim() ? String(filename) : "—"
      },
      sanitizeText: (texto, paciente) => {
        if (!texto) return ""
        if (!privacyMode) return texto
        return sanitizarTextoClinico(texto, paciente)
      },
      blurClass: privacyMode ? "blur-[4px] select-none transition-all duration-200" : "transition-all duration-200",
    }
  }, [privacyMode, togglePrivacyMode, setPrivacyMode])

  return <PrivacyContext.Provider value={value}>{children}</PrivacyContext.Provider>
}

export function usePrivacy(): PrivacyContextValue {
  const ctx = useContext(PrivacyContext)
  if (!ctx) {
    throw new Error("usePrivacy debe utilizarse dentro de un PrivacyProvider")
  }
  return ctx
}
