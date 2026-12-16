"use client"

import React from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { cn } from "@/lib/utils" 

import { BarraBusquedaFiltros } from "@/app/pacientes/components/filtros"
import { usePacientesListado } from "@/hooks/use-pacientes-listado"
import { normalizarObraSocial } from "@/lib/obras-sociales"
import { usePrivacy } from "@/components/privacy-provider"

interface PacienteListadoSelectorProps {
    onSelectPaciente: (pacienteId: string) => void; 
    selectedPacienteId: string | null; 
    mostrarFiltroEdss?: boolean;
}

function badgeClassEdss(edss: number) {
    if (edss <= 2.5) return "bg-emerald-100 text-emerald-800 border-emerald-200";
    if (edss <= 5.5) return "bg-amber-100 text-amber-800 border-amber-200";
    return "bg-rose-100 text-rose-800 border-rose-200";
}

export const PacienteListadoSelector: React.FC<PacienteListadoSelectorProps> = ({ 
    onSelectPaciente, 
    selectedPacienteId,
    mostrarFiltroEdss = false
}) => {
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
        obtenerConteoHistorias,
        obtenerResumenEdss,
        hayFiltrosActivos
    } = usePacientesListado()

    const totalColumnas = mostrarFiltroEdss ? 5 : 4

    return (
        <div className="space-y-6">
            <div className="flex justify-between items-center">
                <h3 className="text-lg font-semibold text-muted-foreground">
                    Búsqueda y Selección de Paciente
                </h3>
            </div>
            
            <BarraBusquedaFiltros
                terminoBusqueda={terminoBusqueda}
                onTerminoBusquedaChange={setTerminoBusqueda}
                filtros={filtros}

                onFiltrosChange={(id: any, value: any) => manejarCambioFiltro(id, value)}
                obrasSocialesDisponibles={obrasSocialesDisponibles}
                onLimpiarFiltros={limpiarFiltros}
                sortOrder={sortOrder}
                onSortOrderChange={setSortOrder}
                mostrarFiltroEdss={mostrarFiltroEdss}
            />

            <Card>
                <CardHeader>
                    <CardTitle>Lista de Pacientes</CardTitle>
                    <CardDescription>
                        {pacientesFiltrados.length} pacientes encontrados.
                    </CardDescription>
                </CardHeader>
                <CardContent>
                    <div className="overflow-x-auto">
                        <Table>
                            <TableHeader>
                                <TableRow>
                                    <TableHead>{privacyMode ? "Código de Paciente" : "Nombre y Apellido (DNI)"}</TableHead>
                                    <TableHead>Obra Social</TableHead>
                                    {mostrarFiltroEdss && <TableHead className="text-center">Último EDSS</TableHead>}
                                    <TableHead className="text-right">Historias</TableHead> 
                                    <TableHead className="text-right"></TableHead>
                                </TableRow>
                            </TableHeader>
                            <TableBody>
                                {estaCargando ? (
                                    <TableRow><TableCell colSpan={totalColumnas} className="text-center py-8">Cargando...</TableCell></TableRow>
                                ) : pacientesFiltrados.length === 0 ? (
                                    <TableRow>
                                        <TableCell colSpan={totalColumnas} className="text-center text-muted-foreground py-8">
                                            {hayFiltrosActivos ? "No se encontraron pacientes con esos filtros" : "No hay pacientes registrados"}
                                        </TableCell>
                                    </TableRow>
                                ) : (
                                    pacientesFiltrados.map((paciente) => {
                                        const edssInfo = obtenerResumenEdss(paciente.id)
                                        return (
                                        <TableRow 
                                            key={paciente.id}
                                            onClick={() => onSelectPaciente(paciente.id)}
                                            className={cn(
                                                "cursor-pointer transition-colors hover:bg-muted/50", 
                                                selectedPacienteId === paciente.id && "bg-secondary hover:bg-secondary/80" 
                                            )}
                                        >
                                            <TableCell>
                                                <div className="font-medium">
                                                    {privacyMode
                                                        ? formatNombre(paciente.nombre, paciente.dni)
                                                        : paciente.nombre.replace(/,/g, '')}
                                                </div>
                                                <div className="text-sm text-muted-foreground font-mono">
                                                    DNI: <span className={privacyMode ? blurClass : ""}>{formatDni(paciente.dni)}</span>
                                                </div>
                                            </TableCell>
                                            <TableCell>
                                                {/* Usamos obra_social que es el campo real del backend */}
                                                <Badge variant="outline" title={paciente.obra_social || "Particular"}>
                                                    {normalizarObraSocial(paciente.obra_social) || "Particular"}
                                                </Badge>
                                            </TableCell>
                                            {mostrarFiltroEdss && (
                                                <TableCell className="text-center">
                                                    {edssInfo.ultimoEdss !== null ? (
                                                        <div className="inline-flex items-center gap-1.5">
                                                            <Badge variant="outline" className={badgeClassEdss(edssInfo.ultimoEdss)}>
                                                                EDSS {edssInfo.ultimoEdss.toFixed(1)}
                                                            </Badge>
                                                            {edssInfo.tieneCambioEdss && (
                                                                <Badge variant="secondary" className="text-[10px] px-1.5">
                                                                    Cambio
                                                                </Badge>
                                                            )}
                                                        </div>
                                                    ) : (
                                                        <span className="text-xs text-muted-foreground italic">Sin EDSS</span>
                                                    )}
                                                </TableCell>
                                            )}
                                            <TableCell className="text-right">
                                                <Badge variant="secondary">
                                                    {obtenerConteoHistorias(paciente.id)} historias
                                                </Badge>
                                            </TableCell>
                                            <TableCell className="text-right">
                                                {selectedPacienteId === paciente.id && (
                                                    <span className="text-primary font-medium text-xs">Seleccionado</span>
                                                )}
                                            </TableCell>
                                        </TableRow>
                                        )
                                    })
                                )}
                            </TableBody>
                        </Table>
                    </div>
                </CardContent>
            </Card>
        </div>
    );
};