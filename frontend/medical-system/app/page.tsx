"use client"

import { useEffect, useState, useCallback, useMemo } from "react"
import Link from "next/link"
import { MedicalLayout } from "@/components/medical-layout"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Upload, UserPlus, BarChart3, FileText, Users, Calendar, Clock, Loader2, RefreshCw } from "lucide-react"
import { BASE_URL, listarHistorias, type HistoriaResumen } from "@/lib/api-historias"
import { DashboardAlertasCard, type AlertaClinica } from "@/components/dashboard-alertas-card"

export default function Dashboard() {
  const [historias, setHistorias] = useState<HistoriaResumen[]>([])
  const [alertasClinicas, setAlertasClinicas] = useState<AlertaClinica[]>([])
  const [cargando, setCargando] = useState(true)
  const [actualizando, setActualizando] = useState(false)

  const cargarDashboard = useCallback(async (esRecarga = false) => {
    if (esRecarga) setActualizando(true)
    else setCargando(true)

    try {
      const [resHistorias, resReportes] = await Promise.allSettled([
        listarHistorias(10000),
        fetch(`${BASE_URL}/reportes/general`, { cache: "no-store" }).then(async (res) =>
          res.ok ? res.json() : null
        ),
      ])

      if (resHistorias.status === "fulfilled" && Array.isArray(resHistorias.value)) {
        setHistorias(resHistorias.value)
      }

      if (resReportes.status === "fulfilled" && Array.isArray(resReportes.value?.alertas_clinicas)) {
        setAlertasClinicas(resReportes.value.alertas_clinicas)
      }
    } catch (error) {
      console.error("Error cargando el dashboard:", error)
    } finally {
      setCargando(false)
      setActualizando(false)
    }
  }, [])

  useEffect(() => {
    void cargarDashboard(false)
  }, [cargarDashboard])

  const { totalHistorias, totalPendientes, totalHoy, pacientesUnicos } = useMemo(() => {
    const total = historias.length
    const pendientes = historias.filter(
      (h) => h.estado === "pendiente_validacion" || h.estado === "pendiente"
    ).length
    const hoyStr = new Date().toISOString().slice(0, 10).replace(/-/g, "")
    const hoy = historias.filter((h) => h.id.startsWith(hoyStr)).length

    const dnis = new Set<string>()
    historias.forEach((h) => {
      const dniLimpio = h.paciente?.dni?.toString().replace(/\D/g, "").trim()
      if (dniLimpio && dniLimpio.length >= 6 && dniLimpio.length <= 9) {
        dnis.add(dniLimpio)
      }
    })

    return {
      totalHistorias: total,
      totalPendientes: pendientes,
      totalHoy: hoy,
      pacientesUnicos: dnis.size,
    }
  }, [historias])

  if (cargando) {
    return (
      <MedicalLayout currentPage="dashboard">
        <div className="flex flex-col items-center justify-center py-40 gap-4">
          <Loader2 className="h-10 w-10 animate-spin text-[#003e66]" />
          <p className="text-base font-medium text-muted-foreground animate-pulse">
            Cargando dashboard y alertas clínicas...
          </p>
        </div>
      </MedicalLayout>
    )
  }

  return (
    <MedicalLayout currentPage="dashboard">
      <div className="space-y-8 animate-in fade-in duration-500">
        <Card className="relative overflow-hidden border-2 border-[#003e66]/20 bg-linear-to-r from-white to-slate-50 shadow-sm">
          <div className="pointer-events-none absolute top-0 right-0 p-4 opacity-5">
            <Upload size={120} />
          </div>
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div>
              <CardTitle className="text-2xl font-bold text-[#003e66]">Gestión NeuroDatAR</CardTitle>
              <CardDescription className="text-base text-slate-600">
                Procesamiento de historias clínicas y extracción de datos.
              </CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => cargarDashboard(true)}
              disabled={actualizando}
              className="shrink-0"
            >
              <RefreshCw className={`mr-2 h-4 w-4 ${actualizando ? "animate-spin" : ""}`} />
              {actualizando ? "Actualizando..." : "Actualizar"}
            </Button>
          </CardHeader>
          <CardContent>
            <Button size="lg" className="h-20 w-full gap-4 text-xl shadow-md transition-all hover:shadow-lg" asChild>
              <Link href="/historias/importar">
                <Upload className="h-10 w-10" />
                <div className="text-left">
                  <div className="font-bold">Importar Documentos .doc / .docx</div>
                  <div className="text-xs font-normal opacity-90">Extracción automática de diagnósticos y tratamientos</div>
                </div>
              </Link>
            </Button>
          </CardContent>
        </Card>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card className="border-l-4 border-l-[#003e66] shadow-sm">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-xs font-bold uppercase text-muted-foreground">Pacientes Registrados</CardTitle>
              <Users className="h-5 w-5 text-[#003e66]" />
            </CardHeader>
            <CardContent>
              <div className="text-3xl font-bold">{pacientesUnicos}</div>
              <p className="mt-1 text-[10px] text-muted-foreground">Registros únicos en cohorte</p>
            </CardContent>
          </Card>

          <Card className="shadow-sm">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-xs font-bold uppercase text-muted-foreground">Historias Totales</CardTitle>
              <FileText className="h-5 w-5 text-slate-400" />
            </CardHeader>
            <CardContent>
              <div className="text-3xl font-bold">{totalHistorias}</div>
              <p className="mt-1 text-[10px] text-muted-foreground">Registros procesados</p>
            </CardContent>
          </Card>

          <Card className="shadow-sm">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-xs font-bold uppercase text-muted-foreground">Historias Hoy</CardTitle>
              <Calendar className="h-5 w-5 text-slate-400" />
            </CardHeader>
            <CardContent>
              <div className="text-3xl font-bold">{totalHoy}</div>
              <p className="mt-1 text-[10px] text-muted-foreground">Cargas del día actual</p>
            </CardContent>
          </Card>

          <Link href="/historias?estado=pendiente" className="block">
            <Card className="border-2 border-dashed shadow-sm hover:border-amber-400 transition-colors h-full">
              <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                <CardTitle className="text-xs font-bold uppercase text-amber-600">Requieren Revisión</CardTitle>
                <Clock className="h-5 w-5 text-amber-500" />
              </CardHeader>
              <CardContent>
                <div className="text-3xl font-bold text-amber-600">{totalPendientes}</div>
                <p className="mt-1 text-xs font-medium text-amber-600/80">Historias con datos faltantes</p>
              </CardContent>
            </Card>
          </Link>
        </div>

        <DashboardAlertasCard alertas={alertasClinicas} />

        <div className="grid grid-cols-1 gap-6">
          <Card className="shadow-sm">
            <CardHeader>
              <CardTitle className="text-lg">Acciones de Navegación</CardTitle>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <Button variant="outline" size="lg" className="flex h-24 flex-col gap-2 border-slate-200 transition-colors hover:bg-slate-50" asChild>
                <Link href="/pacientes/nuevo">
                  <UserPlus className="h-8 w-8 text-[#003e66]" />
                  <span className="font-semibold text-slate-700">Nuevo Paciente</span>
                </Link>
              </Button>

              <Button variant="outline" size="lg" className="flex h-24 flex-col gap-2 border-slate-200 transition-colors hover:bg-slate-50" asChild>
                <Link href="/reportes">
                  <BarChart3 className="h-8 w-8 text-[#003e66]" />
                  <span className="font-semibold text-slate-700">Ver Analítica</span>
                </Link>
              </Button>

              <Button variant="outline" size="lg" className="flex h-24 flex-col gap-2 border-slate-200 transition-colors hover:bg-slate-50" asChild>
                <Link href="/historias">
                  <FileText className="h-8 w-8 text-[#003e66]" />
                  <span className="font-semibold text-slate-700">Explorar Archivos</span>
                </Link>
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </MedicalLayout>
  )
}
