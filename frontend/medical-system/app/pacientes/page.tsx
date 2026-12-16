"use client"

import { Suspense } from "react"
import { useRouter } from "next/navigation"
import { MedicalLayout } from "@/components/medical-layout"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { UserPlus, FileText, RefreshCw, Clock } from "lucide-react"
import { BarraBusquedaFiltros } from "@/app/pacientes/components/filtros"

import { usePacientesListado } from "@/hooks/use-pacientes-listado"
import { normalizarObraSocial } from "@/lib/obras-sociales"
import { usePrivacy } from "@/components/privacy-provider"

export default function PaginaPacientesSuspense() {
  return (
    <Suspense fallback={
      <MedicalLayout currentPage="pacientes">
          <div className="flex items-center justify-center min-h-[400px]">
            <RefreshCw className="h-8 w-8 animate-spin text-muted-foreground" />
            <p className="ml-2">Cargando módulo de pacientes...</p>
          </div>
      </MedicalLayout>
    }>
      <PaginaPacientes />
    </Suspense>
  )
}

function PaginaPacientes() {
  const router = useRouter()
  const { privacyMode, formatNombre, formatDni, blurClass } = usePrivacy()
  
  const {
    pacientesFiltrados,
    estaCargando,
    obrasSocialesDisponibles,
    terminoBusqueda,
    setTerminoBusqueda,
    filtros,
    manejarCambioFiltro,
    sortOrder,
    setSortOrder,
    limpiarFiltros,
    cargarPacientes,
    obtenerConteoHistorias,
    pacientesSinGenero,
    hayFiltrosActivos
  } = usePacientesListado()

  const renderGeneroBadge = (sexo?: "F" | "M" | null, origen?: "confirmado" | "presunto" | null) => {
    if (!sexo) {
      return (
        <Badge
          variant="outline"
          className="font-normal bg-amber-50 text-amber-800 border-amber-300"
          title="No se pudo inferir el género a partir del nombre"
        >
          <Clock className="w-3 h-3 mr-1" /> Pendiente (sin género)
        </Badge>
      )
    }
    const label = sexo === "F" ? "Femenino" : "Masculino"
    if (origen === "presunto") {
      return (
        <Badge
          variant="outline"
          className="font-normal border-dashed border-slate-300 text-slate-600 bg-slate-50"
          title="Género presunto inferido por nombre (editable en la ficha)"
        >
          {label} <span className="ml-1 text-[10px] opacity-75">(presunto)</span>
        </Badge>
      )
    }
    return (
      <Badge variant="outline" className="font-normal border-slate-200 text-slate-700">
        {label}
      </Badge>
    )
  }

  return (
    <MedicalLayout currentPage="pacientes">
      <div className="space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold">Gestión de Pacientes</h1>
            <p className="text-muted-foreground text-sm">
              Base de datos centralizada ({pacientesFiltrados.length} registros)
            </p>
          </div>
          <div className="flex gap-2">
            <Button variant="outline" onClick={cargarPacientes} disabled={estaCargando}>
              <RefreshCw className={`mr-2 h-4 w-4 ${estaCargando ? "animate-spin" : ""}`} />
              Refrescar
            </Button>
            <Button className="bg-primary" onClick={() => router.push("/pacientes/nuevo")}>
              <UserPlus className="mr-2 h-4 w-4" /> Nuevo Paciente
            </Button>
          </div>
        </div>

        <BarraBusquedaFiltros
          terminoBusqueda={terminoBusqueda}
          onTerminoBusquedaChange={setTerminoBusqueda}
          filtros={filtros} 
          onFiltrosChange={(id: any, val: any) => manejarCambioFiltro(id, val)}
          obrasSocialesDisponibles={obrasSocialesDisponibles}
          onLimpiarFiltros={limpiarFiltros}
          sortOrder={sortOrder}
          onSortOrderChange={(val) => setSortOrder(val as "asc" | "desc")}
        />

        {pacientesSinGenero > 0 && filtros.genero !== "pendiente" && (
          <div className="flex items-center justify-between gap-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2.5 text-sm text-amber-900">
            <div className="flex items-center gap-2">
              <Clock className="h-4 w-4 text-amber-600 shrink-0" />
              <span>
                Hay <strong>{pacientesSinGenero}</strong> {pacientesSinGenero === 1 ? "paciente" : "pacientes"} con género pendiente de definir.
              </span>
            </div>
            <Button
              variant="outline"
              size="sm"
              className="border-amber-300 bg-white text-amber-900 hover:bg-amber-100"
              onClick={() => manejarCambioFiltro("genero", "pendiente")}
            >
              Ver pendientes
            </Button>
          </div>
        )}

        <Card>
          <CardHeader>
            <CardTitle>Lista de Pacientes</CardTitle>
            <CardDescription>Haz clic en una fila para ver el detalle completo</CardDescription>
          </CardHeader>
          <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>{privacyMode ? "Código de Paciente" : "Apellido y Nombre"}</TableHead>
                    <TableHead>DNI</TableHead>
                    <TableHead>Género</TableHead>
                    <TableHead>Obra Social</TableHead>
                    <TableHead className="text-center">Historias</TableHead> 
                    <TableHead className="text-right">Acciones</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {estaCargando && pacientesFiltrados.length === 0 ? (
                    <TableRow><TableCell colSpan={6} className="text-center py-8 text-muted-foreground italic">Cargando pacientes...</TableCell></TableRow>
                  ) : pacientesFiltrados.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={6} className="text-center text-muted-foreground py-8">
                        {hayFiltrosActivos ? "No se encontraron coincidencias" : "No hay pacientes registrados."}
                      </TableCell>
                    </TableRow>
                  ) : (
                    pacientesFiltrados.map((p) => (
                      <TableRow 
                        key={p.id} 
                        className="cursor-pointer hover:bg-muted/50 transition-colors" 
                        onClick={() => router.push(`/pacientes/detalle?id=${p.id}`)}
                      >
                        <TableCell className="font-medium">
                           {privacyMode
                             ? formatNombre(p.nombre, p.dni)
                             : (p.nombre || "Paciente Desconocido").replace(/,/g, '')}
                        </TableCell>
                        
                        <TableCell className="font-mono text-xs text-muted-foreground">
                          <span className={privacyMode ? blurClass : ""}>{formatDni(p.dni)}</span>
                        </TableCell>

                        <TableCell>
                          {renderGeneroBadge(p.sexo, p.sexo_origen)}
                        </TableCell>
                        
                        <TableCell>
                          <Badge
                            variant="outline"
                            className="font-normal border-slate-200"
                            title={p.obra_social || "Particular"}
                          >
                            {normalizarObraSocial(p.obra_social) || "Particular"}
                          </Badge>
                        </TableCell>

                        <TableCell className="text-center">
                          <div className="inline-flex items-center justify-center gap-1.5 px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700 text-xs font-bold">
                            <FileText className="h-3 w-3 opacity-50" />
                            {obtenerConteoHistorias(p.id)}
                          </div>
                        </TableCell>

                        <TableCell className="text-right">
                          <Badge variant="secondary" className="bg-slate-100 text-slate-600 hover:bg-slate-200">Ficha</Badge>
                        </TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
          </CardContent>
        </Card>
      </div>
    </MedicalLayout>
  )
}