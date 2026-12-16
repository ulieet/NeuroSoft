"use client"

import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Search, X, Filter, ArrowUpDown, Activity } from "lucide-react"
import { type FiltrosPaciente, type SortOrderPacientes } from "@/hooks/use-pacientes-listado"
import { usePrivacy } from "@/components/privacy-provider"

interface BarraBusquedaFiltrosProps {
  terminoBusqueda: string
  onTerminoBusquedaChange: (value: string) => void
  filtros: FiltrosPaciente
  onFiltrosChange: (id: keyof FiltrosPaciente, value: string) => void
  obrasSocialesDisponibles: string[]
  onLimpiarFiltros: () => void
  sortOrder: SortOrderPacientes
  onSortOrderChange: (value: SortOrderPacientes) => void
  mostrarFiltroEdss?: boolean
}

export function BarraBusquedaFiltros({
  terminoBusqueda,
  onTerminoBusquedaChange,
  filtros,
  onFiltrosChange,
  obrasSocialesDisponibles,
  onLimpiarFiltros,
  sortOrder,
  onSortOrderChange,
  mostrarFiltroEdss = false
}: BarraBusquedaFiltrosProps) {
  const { privacyMode } = usePrivacy()
  const hayFiltros = terminoBusqueda !== "" || filtros.obra_social !== "todas" || filtros.genero !== "todos" || (mostrarFiltroEdss && filtros.edss !== "todas")

  return (
    <div className="p-4 flex flex-wrap items-center gap-3">
      
      <div className="relative flex-1 min-w-[220px]">
        <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
        <Input
          placeholder={privacyMode ? "Buscar por código de paciente..." : "Buscar por paciente o DNI..."}
          value={terminoBusqueda}
          onChange={(e) => onTerminoBusquedaChange(e.target.value)}
          className="pl-9 h-10 border-slate-200 focus-visible:ring-[#003e66]"
        />
      </div>

      <div className="w-full sm:w-56">
        <Select
          value={filtros.obra_social}
          onValueChange={(val) => onFiltrosChange("obra_social", val)}
        >
          <SelectTrigger className="h-10 w-full border-slate-200 text-slate-600 focus:ring-[#003e66]">
            <div className="flex items-center gap-2 min-w-0 truncate">
               <Filter className="h-4 w-4 shrink-0 text-[#003e66]" />
               <span className="truncate"><SelectValue placeholder="Obra Social" /></span>
            </div>
          </SelectTrigger>
          <SelectContent className="border-slate-200 shadow-xl">
            <SelectItem value="todas" className="text-[#003e66] font-semibold border-b border-slate-100 rounded-none mb-1">
              Todas las Obras Sociales
            </SelectItem>
            {[...obrasSocialesDisponibles].sort().map((os) => (
              <SelectItem key={os} value={os}>{os}</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="w-full sm:w-48">
        <Select
          value={filtros.genero || "todos"}
          onValueChange={(val) => onFiltrosChange("genero", val)}
        >
          <SelectTrigger className="h-10 w-full border-slate-200 text-slate-600 focus:ring-[#003e66]">
            <div className="flex items-center gap-2 min-w-0 truncate">
              <Filter className="h-4 w-4 shrink-0 text-[#003e66]" />
              <span className="truncate"><SelectValue placeholder="Género" /></span>
            </div>
          </SelectTrigger>
          <SelectContent className="border-slate-200 shadow-xl">
            <SelectItem value="todos" className="text-[#003e66] font-semibold border-b border-slate-100 rounded-none mb-1">
              Todos los géneros
            </SelectItem>
            <SelectItem value="F">Femenino</SelectItem>
            <SelectItem value="M">Masculino</SelectItem>
            <SelectItem value="presunto">Solo presuntos</SelectItem>
            <SelectItem value="pendiente">Pendientes (sin definir)</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {mostrarFiltroEdss && (
        <div className="w-full sm:w-52">
          <Select
            value={filtros.edss}
            onValueChange={(val) => onFiltrosChange("edss", val)}
          >
            <SelectTrigger className="h-10 w-full border-slate-200 text-slate-600 focus:ring-[#003e66]">
              <div className="flex items-center gap-2 min-w-0 truncate">
                <Activity className="h-4 w-4 shrink-0 text-[#003e66]" />
                <span className="truncate"><SelectValue placeholder="Clasificación EDSS" /></span>
              </div>
            </SelectTrigger>
            <SelectContent className="border-slate-200 shadow-xl">
              <SelectItem value="todas" className="text-[#003e66] font-semibold border-b border-slate-100 rounded-none mb-1">
                Todos los EDSS
              </SelectItem>
              <SelectItem value="con_edss">Con EDSS registrado</SelectItem>
              <SelectItem value="sin_edss">Sin EDSS registrado</SelectItem>
              <SelectItem value="con_cambio">Con cambio EDSS</SelectItem>
              <SelectItem value="leve">Leve (0.0 – 2.5)</SelectItem>
              <SelectItem value="moderado">Moderado (3.0 – 5.5)</SelectItem>
              <SelectItem value="severo">Severo (6.0 – 7.5)</SelectItem>
              <SelectItem value="avanzado">Avanzado (8.0 – 10.0)</SelectItem>
            </SelectContent>
          </Select>
        </div>
      )}

      <div className="flex items-center gap-2 w-full sm:w-auto">
        {mostrarFiltroEdss ? (
          <div className="flex-1 sm:w-48 sm:flex-none">
            <Select value={sortOrder} onValueChange={(val) => onSortOrderChange(val as SortOrderPacientes)}>
              <SelectTrigger className="h-10 w-full border-slate-200 text-slate-600 focus:ring-[#003e66]">
                <div className="flex items-center gap-2 min-w-0 truncate">
                  <ArrowUpDown className="h-4 w-4 shrink-0 text-[#003e66]" />
                  <span className="truncate"><SelectValue placeholder="Ordenar" /></span>
                </div>
              </SelectTrigger>
              <SelectContent className="border-slate-200 shadow-xl">
                <SelectItem value="asc">Nombre (A–Z)</SelectItem>
                <SelectItem value="desc">Nombre (Z–A)</SelectItem>
                <SelectItem value="edss_desc">Mayor EDSS primero</SelectItem>
                <SelectItem value="edss_asc">Menor EDSS primero</SelectItem>
              </SelectContent>
            </Select>
          </div>
        ) : (
          <Button 
            variant="outline" 
            size="icon"
            className="h-10 w-10 shrink-0 border-slate-200 text-slate-400 hover:text-[#003e66]"
            onClick={() => onSortOrderChange(sortOrder === "asc" ? "desc" : "asc")}
          >
            <ArrowUpDown className="h-4 w-4" />
          </Button>
        )}
        
        {hayFiltros && (
          <Button variant="ghost" size="icon" onClick={onLimpiarFiltros} className="h-10 w-10 shrink-0 text-slate-400 hover:text-red-500">
            <X className="h-4 w-4" />
          </Button>
        )}
      </div>
    </div>
  )
}