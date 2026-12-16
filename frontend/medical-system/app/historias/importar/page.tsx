"use client"

import type React from "react"
import { useState } from "react"
import Link from "next/link"
import { MedicalLayout } from "@/components/medical-layout"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Badge } from "@/components/ui/badge"
import { ArrowLeft, Upload, FileText, CheckCircle, AlertCircle, AlertTriangle, X, Loader2 } from "lucide-react"
import { useAppDialog } from "@/components/app-dialog-provider"
import { usePrivacy } from "@/components/privacy-provider"
import { useImportJob, type UploadedFile } from "@/components/import-job-provider"

export default function ImportarHistoriasPage() {
  const dialog = useAppDialog()
  const { privacyMode, formatNombre, formatNombreArchivo } = usePrivacy()
  const {
    files,
    job,
    isProcessing,
    addFiles,
    removeFile,
    clearFinishedFiles,
    startBatchImport,
  } = useImportJob()

  const [dragActive, setDragActive] = useState(false)

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true)
    } else if (e.type === "dragleave") {
      setDragActive(false)
    }
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    setDragActive(false)
    const droppedFiles = Array.from(e.dataTransfer.files)
    addFiles(droppedFiles)
  }

  const handleFileInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      const selectedFiles = Array.from(e.target.files)
      addFiles(selectedFiles)
      e.target.value = ""
    }
  }

  const processFiles = async () => {
    const pendingFiles = files.filter((f) => f.status === "pending")
    if (pendingFiles.length === 0) return

    const total = pendingFiles.length
    const hasZip = pendingFiles.some((f) => f.name.toLowerCase().endsWith(".zip"))

    const confirmText = hasZip
      ? `Has seleccionado un archivo ZIP. El servidor lo descomprimirá y procesará todas las historias clínicas contenidas.\n\nPodés seguir navegando por la aplicación mientras se procesa en segundo plano.\n\n¿Deseas iniciar el procesamiento?`
      : `Has seleccionado ${total} archivos para procesar.\n\nSe enviarán en lote al servidor y podrás seguir navegando por la aplicación mientras ves el progreso global en la barra lateral y superior.\n\n¿Deseas iniciar el procesamiento?`

    if (total > 1) {
      const ok = await dialog.confirm({
        title: hasZip ? "Procesar archivo ZIP" : `Procesar ${total} archivos`,
        description: confirmText,
        confirmLabel: "Iniciar procesamiento",
      })
      if (!ok) return
    }

    await startBatchImport()
  }

  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return "0 Bytes"
    const k = 1024
    const sizes = ["Bytes", "KB", "MB", "GB"]
    const i = Math.floor(Math.log(bytes) / Math.log(k))
    return Number.parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i]
  }

  const getStatusIcon = (status: string) => {
    switch (status) {
      case "completed":
        return <CheckCircle className="h-5 w-5 text-green-600" />
      case "processing":
        return <Loader2 className="h-5 w-5 text-blue-600 animate-spin" />
      case "error":
        return <AlertCircle className="h-5 w-5 text-red-600" />
      default:
        return <FileText className="h-5 w-5 text-muted-foreground" />
    }
  }

  const getStatusBadge = (file: UploadedFile) => {
    switch (file.status) {
      case "completed": {
        const alertas = file.extractedData?.alertas || []
        if (alertas.length > 0 || file.extractedData?.estado === "pendiente_validacion") {
          return <Badge className="bg-amber-100 text-amber-800 border-amber-200">Requiere revisión</Badge>
        }
        return <Badge className="bg-green-100 text-green-800 border-green-200">Auto-validada</Badge>
      }
      case "processing":
        return <Badge className="bg-blue-100 text-blue-800 border-blue-200">Procesando</Badge>
      case "error":
        return <Badge variant="destructive">Error</Badge>
      default:
        return <Badge variant="secondary">Pendiente</Badge>
    }
  }

  const completedFiles = files.filter((f) => f.status === "completed")
  const errorFiles = files.filter((f) => f.status === "error")
  const autoValidadasCount = completedFiles.filter(
    (f) => (f.extractedData?.alertas?.length ?? 0) === 0 && f.extractedData?.estado !== "pendiente_validacion"
  ).length
  const requierenRevisionCount = completedFiles.length - autoValidadasCount
  const resumenAlertas = completedFiles.reduce<Record<string, number>>((acc, f) => {
    for (const a of f.extractedData?.alertas || []) {
      acc[a] = (acc[a] || 0) + 1
    }
    return acc
  }, {})

  return (
    <MedicalLayout currentPage="historias">
      <div className="space-y-6">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="sm" asChild>
            <Link href="/historias">
              <ArrowLeft className="h-4 w-4" />
            </Link>
          </Button>
          <div>
            <h1 className="text-2xl font-bold text-balance">Importar Historias Clínicas</h1>
            <p className="text-muted-foreground">
              Carga archivos .doc/.docx, .pdf o .zip para extraer automáticamente los datos médicos
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="lg:col-span-2 space-y-6">
            <Card>
              <CardHeader>
                <CardTitle>Seleccionar Archivos</CardTitle>
                <CardDescription>Arrastra archivos .doc/.docx, .pdf o .zip aquí o haz clic para seleccionar</CardDescription>
              </CardHeader>
              <CardContent>
                <div
                  className={`border-2 border-dashed rounded-lg p-8 text-center transition-colors ${
                    dragActive ? "border-secondary bg-secondary/10" : "border-border hover:border-secondary/50"
                  }`}
                  onDragEnter={handleDrag}
                  onDragLeave={handleDrag}
                  onDragOver={handleDrag}
                  onDrop={handleDrop}
                >
                  <Upload className="mx-auto h-12 w-12 text-muted-foreground mb-4" />
                  <div className="space-y-2">
                    <p className="text-lg font-medium">Arrastra archivos aquí</p>
                    <p className="text-sm text-muted-foreground">
                      Formatos soportados: .doc, .docx, .pdf, .zip (máximo 10MB por archivo)
                    </p>
                    <div className="pt-4 flex flex-col sm:flex-row gap-3 justify-center items-center">
                      <Button asChild>
                        <label htmlFor="file-upload" className="cursor-pointer">
                          Seleccionar Archivos
                        </label>
                      </Button>
                      <input
                        id="file-upload"
                        type="file"
                        multiple
                        accept=".doc,.docx,.pdf,.zip,application/msword,application/vnd.openxmlformats-officedocument.wordprocessingml.document,application/pdf,application/zip,application/x-zip-compressed"
                        onChange={handleFileInput}
                        className="hidden"
                      />

                      <span className="text-xs text-muted-foreground">- O -</span>

                      <Button asChild variant="secondary">
                        <label htmlFor="folder-upload" className="cursor-pointer">
                          Subir Carpeta Completa
                        </label>
                      </Button>
                      <input
                        id="folder-upload"
                        type="file"
                        // @ts-expect-error webkitdirectory no está tipado en React
                        webkitdirectory=""
                        directory=""
                        multiple
                        onChange={handleFileInput}
                        className="hidden"
                      />
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>

            {files.length > 0 && (
              <Card>
                <CardHeader className="flex flex-row items-center justify-between gap-2 space-y-0">
                  <div>
                    <CardTitle>Archivos Cargados ({files.length})</CardTitle>
                    <CardDescription>Lista de archivos listos para procesar</CardDescription>
                  </div>
                  {!isProcessing && (completedFiles.length > 0 || errorFiles.length > 0) && (
                    <Button variant="ghost" size="sm" onClick={clearFinishedFiles}>
                      Limpiar procesados
                    </Button>
                  )}
                </CardHeader>
                <CardContent>
                  <div className="space-y-4">
                    {files.map((file, idx) => {
                      const displayName = formatNombreArchivo(file.name, idx)
                      const errorMessage =
                        privacyMode && file.error && file.name
                          ? file.error.split(file.name).join(displayName)
                          : file.error || "No se pudo procesar el archivo"
                      return (
                        <div key={file.id} className="border border-border rounded-lg p-4">
                          <div className="flex items-center justify-between mb-3">
                            <div className="flex items-center gap-3">
                              {getStatusIcon(file.status)}
                              <div>
                                <p className="font-medium">{displayName}</p>
                                <p className="text-sm text-muted-foreground">{formatFileSize(file.size)}</p>
                              </div>
                            </div>
                            <div className="flex items-center gap-2">
                              {getStatusBadge(file)}
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => removeFile(file.id)}
                                disabled={file.status === "processing"}
                              >
                                <X className="h-4 w-4" />
                              </Button>
                            </div>
                          </div>

                          {file.status === "processing" && (
                            <div className="space-y-2">
                              <div className="flex justify-between text-sm">
                                <span>Procesando...</span>
                                <span>{file.progress}%</span>
                              </div>
                              <Progress value={file.progress} className="h-2" />
                            </div>
                          )}

                          {file.status === "completed" && file.extractedData && (
                            <div className="mt-3 p-3 bg-muted rounded-lg space-y-2">
                              <h4 className="font-medium">Datos Extraídos:</h4>
                              <div className="grid grid-cols-1 gap-1 text-sm">
                                <div>
                                  <strong>Paciente:</strong> {formatNombre(file.extractedData.paciente)}
                                </div>
                                <div>
                                  <strong>Fecha:</strong> {file.extractedData.fecha}
                                </div>
                                <div>
                                  <strong>Diagnóstico:</strong> {file.extractedData.diagnostico}
                                </div>
                              </div>
                              {file.extractedData.alertas && file.extractedData.alertas.length > 0 && (
                                <div className="flex flex-wrap gap-1.5 pt-1">
                                  {file.extractedData.alertas.map((alerta) => (
                                    <Badge
                                      key={alerta}
                                      variant="outline"
                                      className="text-[11px] bg-amber-50 text-amber-800 border-amber-200"
                                    >
                                      {alerta}
                                    </Badge>
                                  ))}
                                </div>
                              )}
                            </div>
                          )}

                          {file.status === "error" && (
                            <div className="mt-3 p-3 bg-destructive/10 border border-destructive/20 rounded-lg">
                              <p className="text-sm text-destructive">Error: {errorMessage}</p>
                            </div>
                          )}
                        </div>
                      )
                    })}
                  </div>
                </CardContent>
              </Card>
            )}
          </div>

          <div className="space-y-6">
            {isProcessing && (
              <Card className="border-blue-200 bg-blue-50/20 shadow-sm">
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-semibold flex items-center justify-between">
                    <span>Progreso General</span>
                    <Badge variant="secondary" className="font-mono">
                      {job.processed} / {job.total}
                    </Badge>
                  </CardTitle>
                  <CardDescription className="text-xs flex items-center justify-between">
                    <span>{job.message || "Procesando lote en segundo plano..."}</span>
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-2">
                  <Progress value={job.progress} className="h-2" />
                  <div className="text-[10px] text-muted-foreground flex justify-between">
                    <span>Completado: {job.progress}%</span>
                    <span>Podés navegar a otra sección</span>
                  </div>
                </CardContent>
              </Card>
            )}

            {!isProcessing && (completedFiles.length > 0 || errorFiles.length > 0) && (
              <Card className="border-slate-200 shadow-sm">
                <CardHeader className="pb-2">
                  <CardTitle className="text-base">Resumen del Lote</CardTitle>
                  <CardDescription className="text-xs">Resultado del triaje automático de calidad</CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-sm">
                  <div className="flex items-center justify-between text-green-700">
                    <span className="flex items-center gap-1.5">
                      <CheckCircle className="h-4 w-4" /> Auto-validadas
                    </span>
                    <span className="font-bold">{autoValidadasCount}</span>
                  </div>
                  <div className="flex items-center justify-between text-amber-700">
                    <span className="flex items-center gap-1.5">
                      <AlertTriangle className="h-4 w-4" /> Requieren revisión
                    </span>
                    <span className="font-bold">{requierenRevisionCount}</span>
                  </div>
                  {Object.keys(resumenAlertas).length > 0 && (
                    <div className="flex flex-wrap gap-1 pt-1">
                      {Object.entries(resumenAlertas).map(([label, count]) => (
                        <Badge
                          key={label}
                          variant="outline"
                          className="text-[11px] bg-amber-50 text-amber-800 border-amber-200"
                        >
                          {count} {label}
                        </Badge>
                      ))}
                    </div>
                  )}
                  {errorFiles.length > 0 && (
                    <div className="flex items-center justify-between text-destructive">
                      <span className="flex items-center gap-1.5">
                        <AlertCircle className="h-4 w-4" /> Omitidas / Error
                      </span>
                      <span className="font-bold">{errorFiles.length}</span>
                    </div>
                  )}
                  {requierenRevisionCount > 0 && (
                    <Button className="w-full mt-2 bg-amber-600 hover:bg-amber-700 text-white" size="sm" asChild>
                      <Link href="/historias?estado=pendiente">
                        Revisar solo las {requierenRevisionCount} incompletas
                      </Link>
                    </Button>
                  )}
                </CardContent>
              </Card>
            )}

            <Card className="sticky top-24">
              <CardHeader>
                <CardTitle>Acciones</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <Button
                  className="w-full"
                  onClick={processFiles}
                  disabled={files.length === 0 || isProcessing || files.every((f) => f.status !== "pending")}
                >
                  {isProcessing ? (
                    <>
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                      Procesando...
                    </>
                  ) : (
                    <>
                      <Upload className="mr-2 h-4 w-4" />
                      Procesar Archivos
                    </>
                  )}
                </Button>
                <Button variant="outline" className="w-full bg-transparent" asChild>
                  <Link href="/historias">Volver a Historias</Link>
                </Button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Instrucciones</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                <div className="flex items-start gap-2">
                  <div className="w-5 h-5 rounded-full bg-secondary text-secondary-foreground flex items-center justify-center text-xs font-bold mt-0.5">
                    1
                  </div>
                  <p>Selecciona o arrastra archivos .doc/.docx, .pdf o .zip con historias clínicas</p>
                </div>
                <div className="flex items-start gap-2">
                  <div className="w-5 h-5 rounded-full bg-secondary text-secondary-foreground flex items-center justify-center text-xs font-bold mt-0.5">
                    2
                  </div>
                  <p>Haz clic en "Procesar Archivos" para extraer los datos automáticamente</p>
                </div>
                <div className="flex items-start gap-2">
                  <div className="w-5 h-5 rounded-full bg-secondary text-secondary-foreground flex items-center justify-center text-xs font-bold mt-0.5">
                    3
                  </div>
                  <p>Revisa los datos extraídos y valida la información médica</p>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </MedicalLayout>
  )
}
