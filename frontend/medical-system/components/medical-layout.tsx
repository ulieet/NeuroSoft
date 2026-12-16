"use client"

import type React from "react"

import { useEffect, useState } from "react"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { FileText, Users, BarChart3, Menu, X, TrendingUp, ShieldCheck, EyeOff, Loader2, CheckCircle, AlertCircle } from "lucide-react"
import { usePrivacy } from "@/components/privacy-provider"
import { useImportJob } from "@/components/import-job-provider"

interface MedicalLayoutProps {
  children: React.ReactNode
  currentPage?: string
}

export function MedicalLayout({ children, currentPage = "dashboard" }: MedicalLayoutProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [navigatingTo, setNavigatingTo] = useState<string | null>(null)
  const pathname = usePathname()
  const { privacyMode, togglePrivacyMode } = usePrivacy()
  const { job, isProcessing: isImportProcessing, dismissJobIndicator } = useImportJob()

  const showImportWidget = job.status !== "idle" && !job.dismissed

  const renderSidebarImportStatus = () => {
    if (!showImportWidget) return null

    if (isImportProcessing) {
      return (
        <div className="mx-3 mb-4 rounded-lg border border-blue-200 bg-blue-50/70 p-3 shadow-xs">
          <Link
            href="/historias/importar"
            onClick={() => handleNavClick("/historias/importar")}
            className="block space-y-2"
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                <Loader2 className="h-4 w-4 shrink-0 animate-spin text-[#003e66]" />
                <span className="truncate text-xs font-semibold text-[#003e66]">
                  {job.status === "uploading" ? "Subiendo lote..." : "Procesando historias..."}
                </span>
              </div>
              {job.total > 0 && (
                <span className="shrink-0 font-mono text-[11px] font-bold text-[#003e66]">
                  {job.processed}/{job.total}
                </span>
              )}
            </div>
            <Progress value={job.progress} className="h-1.5" />
            <p className="text-[10px] text-slate-600">
              {job.total > 0 ? `${job.progress}% completado · Clic para ver` : "Preparando documentos..."}
            </p>
          </Link>
        </div>
      )
    }

    if (job.status === "completed") {
      return (
        <div className="mx-3 mb-4 rounded-lg border border-emerald-200 bg-emerald-50/90 p-3 shadow-xs">
          <div className="flex items-start justify-between gap-2">
            <Link
              href="/historias/importar"
              onClick={() => handleNavClick("/historias/importar")}
              className="flex items-start gap-2 min-w-0 flex-1"
            >
              <CheckCircle className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
              <div className="min-w-0">
                <p className="text-xs font-semibold text-emerald-900">Importación finalizada</p>
                <p className="text-[11px] text-emerald-800/90">
                  {job.successful} cargadas{job.failed > 0 ? ` · ${job.failed} omitidas` : ""}
                </p>
              </div>
            </Link>
            <button
              type="button"
              onClick={dismissJobIndicator}
              className="rounded p-0.5 text-emerald-700 hover:bg-emerald-200/60 cursor-pointer"
              title="Ocultar aviso"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )
    }

    if (job.status === "error") {
      return (
        <div className="mx-3 mb-4 rounded-lg border border-red-200 bg-red-50/90 p-3 shadow-xs">
          <div className="flex items-start justify-between gap-2">
            <Link
              href="/historias/importar"
              onClick={() => handleNavClick("/historias/importar")}
              className="flex items-start gap-2 min-w-0 flex-1"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
              <div className="min-w-0">
                <p className="text-xs font-semibold text-red-900">Error en importación</p>
                <p className="text-[11px] text-red-700">Clic para ver detalle</p>
              </div>
            </Link>
            <button
              type="button"
              onClick={dismissJobIndicator}
              className="rounded p-0.5 text-red-700 hover:bg-red-200/60 cursor-pointer"
              title="Ocultar aviso"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )
    }

    return null
  }

  useEffect(() => {
    setNavigatingTo(null)
    setSidebarOpen(false)
  }, [pathname])

  const handleNavClick = (href: string) => {
    if (pathname !== href) {
      setNavigatingTo(href)
    }
    setSidebarOpen(false)
  }

  const navigation = [
    { name: "Dashboard", href: "/", icon: BarChart3, current: currentPage === "dashboard" },
    { name: "Pacientes", href: "/pacientes", icon: Users, current: currentPage === "pacientes" },
    { name: "Historias Clínicas", href: "/historias", icon: FileText, current: currentPage === "historias" },
    { name: "Análisis por paciente", href: "/analisis", icon: TrendingUp, current: currentPage === "analisis" },
    { name: "Reportes Generales", href: "/reportes", icon: BarChart3, current: currentPage === "reportes" },
  ]

  return (
    <div className="min-h-screen bg-background">
      <div className={`fixed inset-0 z-50 lg:hidden ${sidebarOpen ? "block" : "hidden"}`}>
        <div className="fixed inset-0 bg-gray-600 bg-opacity-75" onClick={() => setSidebarOpen(false)} />
        <div className="fixed inset-y-0 left-0 flex w-64 flex-col bg-card border-r border-border">
          <div className="flex h-16 items-center justify-between px-4">
            <Link href="/" onClick={() => handleNavClick("/")} className="flex items-center gap-2.5">
              <img src="/icono.png" alt="NeuroDatAR" className="h-9 w-9 object-contain shrink-0" />
              <span className="text-xl font-bold tracking-tight">
                <span className="text-[#114668]">Neuro</span>
                <span className="text-[#0A87C7]">DatAR</span>
              </span>
            </Link>
            <Button variant="ghost" size="sm" onClick={() => setSidebarOpen(false)}>
              <X className="h-5 w-5" />
            </Button>
          </div>
          <nav className="flex-1 space-y-1 px-2 py-4">
            {navigation.map((item) => {
              const isLoadingItem = navigatingTo === item.href
              return (
                <Link
                  key={item.name}
                  href={item.href}
                  onClick={() => handleNavClick(item.href)}
                  className={`group flex items-center justify-between px-2 py-2 text-sm font-medium rounded-md ${
                    item.current
                      ? "bg-secondary text-secondary-foreground"
                      : "text-muted-foreground hover:bg-muted hover:text-foreground"
                  }`}
                >
                  <span className="flex items-center">
                    <item.icon className="mr-3 h-5 w-5" />
                    {item.name}
                  </span>
                  {isLoadingItem && <Loader2 className="h-4 w-4 animate-spin text-[#003e66]" />}
                </Link>
              )
            })}
          </nav>
          {renderSidebarImportStatus()}
        </div>
      </div>

      <div className="hidden lg:fixed lg:inset-y-0 lg:flex lg:w-64 lg:flex-col">
        <div className="flex flex-col grow bg-card border-r border-border">
          <div className="flex h-16 items-center px-4">
            <Link href="/" onClick={() => handleNavClick("/")} className="flex items-center gap-2.5">
              <img src="/icono.png" alt="NeuroDatAR" className="h-9 w-9 object-contain shrink-0" />
              <span className="text-xl font-bold tracking-tight">
                <span className="text-[#114668]">Neuro</span>
                <span className="text-[#0A87C7]">DatAR</span>
              </span>
            </Link>
          </div>
          <nav className="flex-1 space-y-1 px-2 py-4">
            {navigation.map((item) => {
              const isLoadingItem = navigatingTo === item.href
              return (
                <Link
                  key={item.name}
                  href={item.href}
                  onClick={() => handleNavClick(item.href)}
                  className={`group flex items-center justify-between px-2 py-2 text-sm font-medium rounded-md ${
                    item.current
                      ? "bg-secondary text-secondary-foreground"
                      : "text-muted-foreground hover:bg-muted hover:text-foreground"
                  }`}
                >
                  <span className="flex items-center">
                    <item.icon className="mr-3 h-5 w-5" />
                    {item.name}
                  </span>
                  {isLoadingItem && <Loader2 className="h-4 w-4 animate-spin text-[#003e66]" />}
                </Link>
              )
            })}
          </nav>
          {renderSidebarImportStatus()}
        </div>
      </div>

      <div className="lg:pl-64">
        <div className="sticky top-0 z-40 flex h-16 items-center gap-x-4 border-b border-border bg-card px-4 shadow-sm sm:gap-x-6 sm:px-6 lg:px-8">
          <Button variant="ghost" size="sm" className="lg:hidden" onClick={() => setSidebarOpen(true)}>
            <Menu className="h-5 w-5" />
          </Button>
          <div className="flex flex-1 gap-x-4 self-stretch lg:gap-x-6">
            <div className="flex flex-1 items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <h1 className="text-lg font-semibold text-foreground">
                  {navigation.find((item) => item.current)?.name || "Dashboard"}
                </h1>
                {navigatingTo && (
                  <span className="inline-flex items-center gap-1.5 text-xs font-medium text-[#003e66]">
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    <span className="hidden sm:inline">Cargando...</span>
                  </span>
                )}
              </div>
              <div className="flex items-center gap-2">
                {showImportWidget && isImportProcessing && (
                  <Link
                    href="/historias/importar"
                    onClick={() => handleNavClick("/historias/importar")}
                    className="inline-flex items-center gap-1.5 rounded-md border border-blue-200 bg-blue-50 px-2.5 py-1 text-xs font-medium text-[#003e66] hover:bg-blue-100 transition-colors"
                    title="Importación de historias en curso"
                  >
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    <span className="hidden md:inline">Importando</span>
                    {job.total > 0 && (
                      <span className="font-mono font-bold">
                        {job.processed}/{job.total}
                      </span>
                    )}
                  </Link>
                )}
                {showImportWidget && job.status === "completed" && (
                  <Link
                    href="/historias/importar"
                    onClick={() => handleNavClick("/historias/importar")}
                    className="inline-flex items-center gap-1.5 rounded-md border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-800 hover:bg-emerald-100 transition-colors"
                    title="La importación de historias ha finalizado"
                  >
                    <CheckCircle className="h-3.5 w-3.5 text-emerald-700" />
                    <span className="hidden md:inline">Importación lista</span>
                  </Link>
                )}
                <Button
                  type="button"
                  variant={privacyMode ? "default" : "outline"}
                  size="sm"
                  onClick={togglePrivacyMode}
                  className={
                    privacyMode
                      ? "bg-emerald-700 hover:bg-emerald-800 text-white shadow-sm gap-2"
                      : "border-slate-300 text-slate-700 hover:bg-slate-100 gap-2"
                  }
                  title={
                    privacyMode
                      ? "Desactivar anonimización de datos sensibles"
                      : "Anonimizar nombres, DNI y datos personales en pantalla"
                  }
                >
                  {privacyMode ? (
                    <>
                      <ShieldCheck className="h-4 w-4" />
                      <span className="hidden sm:inline">Privacidad Activa</span>
                      <span className="sm:hidden">Privado</span>
                    </>
                  ) : (
                    <>
                      <EyeOff className="h-4 w-4" />
                      <span className="hidden sm:inline">Modo Privacidad</span>
                      <span className="sm:hidden">Anonimizar</span>
                    </>
                  )}
                </Button>
              </div>
            </div>
          </div>
        </div>

        {privacyMode && (
          <div className="border-b border-emerald-200 bg-emerald-50/90 px-4 py-2 text-xs text-emerald-900 sm:px-6 lg:px-8">
            <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-700" />
                <span>
                  <strong>Modo Privacidad activo:</strong> nombres reemplazados por códigos anónimos, datos identificatorios enmascarados y descargas de archivos originales bloqueadas.
                </span>
              </div>
              <button
                type="button"
                onClick={togglePrivacyMode}
                className="font-semibold underline underline-offset-2 hover:text-emerald-700 cursor-pointer"
              >
                Desactivar
              </button>
            </div>
          </div>
        )}

        <main className="py-6">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">{children}</div>
        </main>
      </div>
    </div>
  )
}
