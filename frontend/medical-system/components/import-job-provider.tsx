"use client"

import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react"
import { BASE_URL } from "@/lib/api-historias"
import { useToast } from "@/components/ui/use-toast"

const ACTIVE_JOB_STORAGE_KEY = "neurosoft_active_import_job"

export interface UploadedFile {
  id: string
  name: string
  size: number
  status: "pending" | "processing" | "completed" | "error"
  progress: number
  fileObject: File
  extractedData?: {
    paciente: string
    fecha: string
    diagnostico: string
    estado?: string
    alertas?: string[]
    sintomas: string[]
    tratamiento: string
  }
  error?: string
}

export type GlobalImportStatus = "idle" | "uploading" | "processing" | "completed" | "error"

export interface ImportJobState {
  jobId: string | null
  status: GlobalImportStatus
  processed: number
  total: number
  successful: number
  failed: number
  progress: number
  message: string
  dismissed: boolean
}

interface ImportJobContextValue {
  files: UploadedFile[]
  job: ImportJobState
  isProcessing: boolean
  addFiles: (fileList: File[]) => void
  removeFile: (id: string) => void
  clearFinishedFiles: () => void
  startBatchImport: () => Promise<void>
  dismissJobIndicator: () => void
}

const INITIAL_JOB: ImportJobState = {
  jobId: null,
  status: "idle",
  processed: 0,
  total: 0,
  successful: 0,
  failed: 0,
  progress: 0,
  message: "",
  dismissed: false,
}

const ImportJobContext = createContext<ImportJobContextValue | null>(null)

export function ImportJobProvider({ children }: { children: React.ReactNode }) {
  const { toast } = useToast()
  const [files, setFiles] = useState<UploadedFile[]>([])
  const [job, setJob] = useState<ImportJobState>(INITIAL_JOB)

  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const notifiedJobRef = useRef<string | null>(null)

  const stopPolling = useCallback(() => {
    if (pollingRef.current) {
      clearInterval(pollingRef.current)
      pollingRef.current = null
    }
  }, [])

  const applyJobPollData = useCallback(
    (jobId: string, statusData: any, fallbackTotal: number) => {
      const processed = Number(statusData?.processed || 0)
      const totalCount = Number(statusData?.total || fallbackTotal || 0)
      const successful = Number(statusData?.successful || 0)
      const failed = Number(statusData?.failed || 0)
      const successes = statusData?.successes || {}
      const errors = Array.isArray(statusData?.errors) ? statusData.errors : []
      const pct = totalCount > 0 ? Math.min(100, Math.round((processed / totalCount) * 100)) : 0
      const rawStatus = String(statusData?.status || "processing").toLowerCase()

      setFiles((prev) => {
        const errorMap = new Map<string, string>()
        errors.forEach((err: any) => {
          if (err?.filename) errorMap.set(err.filename, err.error || "Error desconocido")
        })

        const updatedFiles = prev.map((f) => {
          if (f.status === "completed" || f.status === "error") {
            return f
          }
          if (errorMap.has(f.name)) {
            return {
              ...f,
              status: "error" as const,
              progress: 0,
              error: errorMap.get(f.name),
            }
          }
          if (successes[f.name]) {
            const summary = successes[f.name]
            return {
              ...f,
              status: "completed" as const,
              progress: 100,
              extractedData: {
                paciente: summary.paciente,
                fecha: summary.fecha,
                diagnostico: summary.diagnostico,
                estado: summary.estado,
                alertas: Array.isArray(summary.alertas) ? summary.alertas : [],
                sintomas: [],
                tratamiento: "",
              },
            }
          }
          return {
            ...f,
            status: "processing" as const,
            progress: totalCount > 0 ? pct : 50,
          }
        })

        // Agregar archivos extraídos de ZIP o de un job reanudado tras recarga
        Object.keys(successes).forEach((filename) => {
          if (!updatedFiles.some((f) => f.name === filename)) {
            updatedFiles.push({
              id: `${jobId}_ok_${filename}`,
              name: filename,
              size: 0,
              status: "completed",
              progress: 100,
              fileObject: new File([], filename),
              extractedData: {
                paciente: successes[filename].paciente,
                fecha: successes[filename].fecha,
                diagnostico: successes[filename].diagnostico,
                estado: successes[filename].estado,
                alertas: Array.isArray(successes[filename].alertas) ? successes[filename].alertas : [],
                sintomas: [],
                tratamiento: "",
              },
            })
          }
        })

        errors.forEach((err: any, idx: number) => {
          const filename = err?.filename
          if (filename && !updatedFiles.some((f) => f.name === filename)) {
            updatedFiles.push({
              id: `${jobId}_err_${idx}_${filename}`,
              name: filename,
              size: 0,
              status: "error",
              progress: 0,
              fileObject: new File([], filename),
              error: err.error || "Error de extracción",
            })
          }
        })

        return updatedFiles
      })

      if (rawStatus === "completed") {
        stopPolling()
        try {
          window.localStorage.removeItem(ACTIVE_JOB_STORAGE_KEY)
        } catch {
          // ignore
        }

        setJob({
          jobId,
          status: "completed",
          processed: totalCount || processed,
          total: totalCount || processed,
          successful,
          failed,
          progress: 100,
          message: "¡Procesamiento finalizado!",
          dismissed: false,
        })

        if (notifiedJobRef.current !== jobId) {
          notifiedJobRef.current = jobId
          toast({
            title: "Importación de historias finalizada",
            description: `Se procesaron ${totalCount || processed} archivos (${successful} exitosos${
              failed > 0 ? `, ${failed} omitidos/error` : ""
            }).`,
          })
        }
      } else if (rawStatus === "error" || rawStatus === "failed") {
        stopPolling()
        try {
          window.localStorage.removeItem(ACTIVE_JOB_STORAGE_KEY)
        } catch {
          // ignore
        }

        setJob({
          jobId,
          status: "error",
          processed,
          total: totalCount,
          successful,
          failed,
          progress: pct,
          message: "Ocurrió un error al procesar el lote.",
          dismissed: false,
        })

        if (notifiedJobRef.current !== jobId) {
          notifiedJobRef.current = jobId
          toast({
            title: "Error en la importación",
            description: "El procesamiento en lote finalizó con errores. Revisá el detalle en Importar.",
            variant: "destructive",
          })
        }
      } else {
        setJob({
          jobId,
          status: "processing",
          processed,
          total: totalCount,
          successful,
          failed,
          progress: pct,
          message: "Procesando lote en segundo plano...",
          dismissed: false,
        })
      }
    },
    [stopPolling, toast]
  )

  const beginPolling = useCallback(
    (jobId: string, fallbackTotal: number) => {
      stopPolling()

      const pollOnce = async () => {
        try {
          const pollResponse = await fetch(`${BASE_URL}/importaciones/job/${jobId}`, {
            cache: "no-store",
          })
          if (pollResponse.status === 404) {
            stopPolling()
            try {
              window.localStorage.removeItem(ACTIVE_JOB_STORAGE_KEY)
            } catch {
              // ignore
            }
            setJob(INITIAL_JOB)
            return
          }
          if (!pollResponse.ok) return
          const statusData = await pollResponse.json()
          applyJobPollData(jobId, statusData, fallbackTotal)
        } catch (pollErr) {
          console.error("Error al consultar estado del job:", pollErr)
        }
      }

      void pollOnce()
      pollingRef.current = setInterval(() => {
        void pollOnce()
      }, 1800)
    },
    [applyJobPollData, stopPolling]
  )

  // Reanudar polling si había un job activo antes de recargar la página
  useEffect(() => {
    try {
      const savedJobId = window.localStorage.getItem(ACTIVE_JOB_STORAGE_KEY)
      if (savedJobId) {
        setJob({
          jobId: savedJobId,
          status: "processing",
          processed: 0,
          total: 0,
          successful: 0,
          failed: 0,
          progress: 0,
          message: "Reanudando seguimiento del lote...",
          dismissed: false,
        })
        beginPolling(savedJobId, 0)
      }
    } catch {
      // ignore
    }
    return () => {
      stopPolling()
    }
  }, [beginPolling, stopPolling])

  const addFiles = useCallback((fileList: File[]) => {
    const newFiles: UploadedFile[] = fileList.map((file) => {
      const lower = file.name.toLowerCase()
      const esValido =
        lower.endsWith(".doc") ||
        lower.endsWith(".docx") ||
        lower.endsWith(".pdf") ||
        lower.endsWith(".zip")

      return {
        id: `${Date.now()}_${Math.random().toString(36).slice(2, 9)}`,
        name: file.name,
        size: file.size,
        status: esValido ? "pending" : "error",
        progress: 0,
        fileObject: file,
        error: esValido ? undefined : "Error: Formato no permitido. Solo .doc, .docx, .pdf o .zip",
      }
    })
    setFiles((prev) => [...prev, ...newFiles])
  }, [])

  const removeFile = useCallback((id: string) => {
    setFiles((prev) => prev.filter((f) => f.id !== id))
  }, [])

  const clearFinishedFiles = useCallback(() => {
    setFiles((prev) => prev.filter((f) => f.status === "pending" || f.status === "processing"))
    setJob((prev) => (prev.status === "completed" || prev.status === "error" ? INITIAL_JOB : prev))
  }, [])

  const dismissJobIndicator = useCallback(() => {
    setJob((prev) => ({ ...prev, dismissed: true }))
  }, [])

  const startBatchImport = useCallback(async () => {
    const pendingFiles = files.filter((f) => f.status === "pending")
    if (pendingFiles.length === 0) return

    const total = pendingFiles.length
    setJob({
      jobId: null,
      status: "uploading",
      processed: 0,
      total,
      successful: 0,
      failed: 0,
      progress: 5,
      message: "Subiendo archivos al servidor...",
      dismissed: false,
    })

    setFiles((prev) =>
      prev.map((f) => (f.status === "pending" ? { ...f, status: "processing", progress: 10 } : f))
    )

    try {
      const formData = new FormData()
      pendingFiles.forEach((file) => {
        formData.append("files", file.fileObject)
      })

      const uploadResponse = await fetch(`${BASE_URL}/importaciones/lote`, {
        method: "POST",
        body: formData,
      })

      if (!uploadResponse.ok) {
        const errorData = await uploadResponse.json().catch(() => ({}))
        throw new Error(errorData.detail || "Error al iniciar el lote en el servidor")
      }

      const jobData = await uploadResponse.json()
      const jobId = String(jobData.job_id)

      try {
        window.localStorage.setItem(ACTIVE_JOB_STORAGE_KEY, jobId)
      } catch {
        // ignore
      }

      setJob({
        jobId,
        status: "processing",
        processed: 0,
        total,
        successful: 0,
        failed: 0,
        progress: 5,
        message: "Procesando lote en segundo plano...",
        dismissed: false,
      })

      beginPolling(jobId, total)
    } catch (error: any) {
      console.error("Error al procesar lote:", error)
      const errMsg = error?.message || "No se pudo conectar con el servidor"
      setJob({
        jobId: null,
        status: "error",
        processed: 0,
        total,
        successful: 0,
        failed: total,
        progress: 0,
        message: `Error: ${errMsg}`,
        dismissed: false,
      })
      setFiles((prev) =>
        prev.map((f) =>
          f.status === "processing" ? { ...f, status: "error", error: errMsg } : f
        )
      )
      toast({
        title: "Error al iniciar la importación",
        description: errMsg,
        variant: "destructive",
      })
    }
  }, [beginPolling, files, toast])

  const isProcessing = job.status === "uploading" || job.status === "processing"

  return (
    <ImportJobContext.Provider
      value={{
        files,
        job,
        isProcessing,
        addFiles,
        removeFile,
        clearFinishedFiles,
        startBatchImport,
        dismissJobIndicator,
      }}
    >
      {children}
    </ImportJobContext.Provider>
  )
}

export function useImportJob(): ImportJobContextValue {
  const ctx = useContext(ImportJobContext)
  if (!ctx) {
    throw new Error("useImportJob debe utilizarse dentro de un ImportJobProvider")
  }
  return ctx
}
