"use client";

import type React from "react";
import { useEffect, useState, useMemo } from "react";
import { useRouter } from "next/navigation";
import { MedicalLayout } from "@/components/medical-layout";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import {
  Search,
  CheckCircle,
  Clock,
  AlertCircle,
  RefreshCw,
  X,
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  CheckCheck,
  Filter,
  FileInput,
  Plus,
  ChevronDown,
  ChevronUp,
  Trash
} from "lucide-react";

import {
  listarHistorias,
  validarHistoriasMasivas,
  eliminarHistoriaRemota,
  eliminarTodasLasHistoriasRemotas,
  type HistoriaResumen,
} from "@/lib/api-historias";
import {
  getHistoriasDePaciente,
  getPaciente,
  eliminarPacienteRemoto,
  normalizarDni,
} from "@/lib/api-pacientes";

import { FiltrosAvanzados, type FiltrosHistoria } from "./components/filtros-avanzados"
import { useAppDialog } from "@/components/app-dialog-provider"
import { useToast } from "@/components/ui/use-toast"
import { usePrivacy } from "@/components/privacy-provider"

interface HistoriaLocal extends Omit<HistoriaResumen, "paciente"> {
  paciente: {
    id?: string;
    nombre: string;
    dni?: string;
    fecha_nacimiento?: string; 
    fechaNacimiento?: string;  
  };
  nivel_criticidad?: string;
  patologia?: string;
  medicamentos?: Array<{ droga: string; estado: string }>;
  [key: string]: any; 
}


const calcularEdad = (fechaNacimientoStr?: string) => {
  if (!fechaNacimientoStr) return null;
  const hoy = new Date();
  const nac = new Date(fechaNacimientoStr);
  if (isNaN(nac.getTime())) return null;
  
  let edad = hoy.getFullYear() - nac.getFullYear();
  const mes = hoy.getMonth() - nac.getMonth();
  if (mes < 0 || (mes === 0 && hoy.getDate() < nac.getDate())) {
    edad--;
  }
  return edad;
}

const coincideFecha = (storedDate: string | null | undefined, search: string) => {
  if (!storedDate) return false;
  if (!search) return true;
  const cleanSearch = search.trim();
  if (storedDate.includes(cleanSearch)) return true;
  const partesFecha = storedDate.split("T")[0].split("-"); 
  if (partesFecha.length < 3) return false;
  const sYear = parseInt(partesFecha[0], 10);
  const sMonth = parseInt(partesFecha[1], 10);
  const sDay = parseInt(partesFecha[2], 10);
  const parts = cleanSearch.split(/[\/\-\.\s]+/).map(p => parseInt(p, 10)).filter(n => !isNaN(n));
  if (parts.length === 0) return false;
  if (parts.length === 3) {
    let [d, m, y] = parts;
    if (y < 100) y += 2000; 
    return d === sDay && m === sMonth && y === sYear;
  }
  if (parts.length === 2) {
    const [p1, p2] = parts;
    if (p2 > 31) { 
       let y = p2;
       if (y < 100) y += 2000;
       return p1 === sMonth && y === sYear;
    }
    return p1 === sDay && p2 === sMonth;
  }
  if (parts.length === 1) {
    const p = parts[0];
    if (p > 31) return p === sYear; 
    return p === sDay || p === sMonth; 
  }
  return false;
};

const getEstadoBadge = (estado: string) => {
  switch (estado) {
    case "validada":
      return <Badge className="bg-green-100 text-green-800 border-green-200 hover:bg-green-100"><CheckCircle className="w-3 h-3 mr-1" /> Validada</Badge>;
    case "pendiente_validacion":
    case "pendiente":
      return <Badge className="bg-blue-100 text-blue-800 border-blue-200 hover:bg-blue-100"><Clock className="w-3 h-3 mr-1" /> Pendiente</Badge>;
    case "error":
      return <Badge variant="destructive"><AlertCircle className="w-3 h-3 mr-1" /> Error</Badge>;
    default:
      return <Badge variant="outline">{estado}</Badge>;
  }
};

const parseFechaTimestamp = (fecha?: string | null): number | null => {
  if (!fecha) return null;
  const limpia = fecha.trim().split("T")[0];
  const isoMatch = limpia.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/);
  if (isoMatch) {
    const [, y, m, d] = isoMatch;
    return Date.UTC(Number(y), Number(m) - 1, Number(d));
  }
  const latamMatch = limpia.match(/^(\d{1,2})[\/\-](\d{1,2})[\/\-](\d{4})$/);
  if (latamMatch) {
    const [, d, m, y] = latamMatch;
    return Date.UTC(Number(y), Number(m) - 1, Number(d));
  }
  const parsed = new Date(fecha).getTime();
  return isNaN(parsed) ? null : parsed;
};

const formatearFechaConsulta = (fecha?: string | null): string => {
  const ts = parseFechaTimestamp(fecha);
  if (ts === null) return "-";
  return new Date(ts).toLocaleDateString("es-AR", { timeZone: "UTC" });
};

const obtenerDiagnosticoVisible = (h: HistoriaLocal): {
  texto: string | null;
  esPresunto: boolean;
  listaPresuntos: string[];
} => {
  const principal = h.diagnostico?.trim();
  if (principal) {
    return {
      texto: principal,
      esPresunto: false,
      listaPresuntos: h.diagnosticos_diferenciales ?? [],
    };
  }
  const presuntos = (h.diagnosticos_diferenciales ?? [])
    .map((d) => (typeof d === "string" ? d.trim() : ""))
    .filter(Boolean);
  const presunto =
    h.diagnostico_presunto?.trim() ||
    presuntos.find((d) => !d.endsWith(":")) ||
    presuntos[0] ||
    null;

  if (presunto) {
    return { texto: presunto, esPresunto: true, listaPresuntos: presuntos };
  }
  return { texto: null, esPresunto: false, listaPresuntos: [] };
};

type SortOrderHistorias =
  | "pendientes_primero"
  | "fecha_desc"
  | "fecha_asc"
  | "paciente_asc"
  | "paciente_desc"
  | "diagnostico_asc";

export default function PaginaHistorias() {
  const router = useRouter();
  const dialog = useAppDialog();
  const { toast } = useToast();
  const { privacyMode, formatNombre, formatDni, blurClass } = usePrivacy();
  const [mounted, setMounted] = useState(false);
  const [historias, setHistorias] = useState<HistoriaLocal[]>([]);
  const [estaCargando, setEstaCargando] = useState(true);
  const [procesandoValidacion, setProcesandoValidacion] = useState(false);
  const [mostrarAvanzados, setMostrarAvanzados] = useState(true);

  const [filtros, setFiltros] = useState<FiltrosHistoria>({
    texto: "",
    estado: "todos",
    edad: ""
  })
  
  const [sortOrder, setSortOrder] = useState<SortOrderHistorias>("pendientes_primero");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setMounted(true);
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      const estadoParam = params.get("estado");
      if (estadoParam && ["validada", "pendiente", "error", "todos"].includes(estadoParam)) {
        setFiltros((prev) => ({ ...prev, estado: estadoParam }));
      }
    }
  }, []);

  const cargarHistorias = async () => {
    try {
      setEstaCargando(true);
      setError(null);
      const respuesta: any = await listarHistorias();
      const listaItems = respuesta.items || respuesta;
      if (Array.isArray(listaItems)) {
        setHistorias(listaItems as HistoriaLocal[]);
      } else {
        setHistorias([]);
      }
    } catch (err: any) {
      setError(err.message ?? "Error inesperado al cargar historias");
    } finally {
      setEstaCargando(false);
    }
  };

  useEffect(() => {
    if (!mounted) return;
    void cargarHistorias();
  }, [mounted]);

  const handleFiltrosChange = (id: keyof FiltrosHistoria, value: string | number) => {
    setFiltros(prev => ({ ...prev, [id]: value }))
  }

  const historiasFiltradas = useMemo(() => {
    let resultados = [...historias];

    if (filtros.texto) {
      const busq = filtros.texto.toLowerCase();
      resultados = resultados.filter((h) => {
        const diag = (obtenerDiagnosticoVisible(h).texto ?? "").toLowerCase();
        const id = (h.id ?? "").toLowerCase();
        const paciente = formatNombre(h.paciente?.nombre, h.paciente?.dni).toLowerCase();
        const dni = privacyMode ? "" : (h.paciente?.dni ?? "").toLowerCase();
        return (
          diag.includes(busq) ||
          id.includes(busq) ||
          paciente.includes(busq) ||
          dni.includes(busq)
        );
      });
    }

    if (filtros.estado && filtros.estado !== "todos") {
        if (filtros.estado === "pendiente") {
            resultados = resultados.filter(h => h.estado === "pendiente" || h.estado === "pendiente_validacion");
        } else {
            resultados = resultados.filter((h) => h.estado === filtros.estado);
        }
    }

    if (filtros.patologia) {
        const seleccionadas = filtros.patologia.split("|");
        resultados = resultados.filter(h => {
             const pat = h.patologia || obtenerDiagnosticoVisible(h).texto; 
             return pat && seleccionadas.includes(pat);
        });
    }

    if (filtros.edad && filtros.edad.trim() !== "") {
        const edadBuscada = parseInt(filtros.edad);
        if (!isNaN(edadBuscada)) {
            resultados = resultados.filter(h => {
                const fechaNac = h.paciente?.fecha_nacimiento || h.paciente?.fechaNacimiento;
                
                const edadReal = calcularEdad(fechaNac);
                
                if (edadReal === null) return false;
                
                return edadReal === edadBuscada;
            });
        }
    }

    const compararFechas = (a: HistoriaLocal, b: HistoriaLocal, desc: boolean): number => {
      const fechaA = parseFechaTimestamp(a.fecha_consulta);
      const fechaB = parseFechaTimestamp(b.fecha_consulta);
      if (fechaA === null && fechaB === null) return 0;
      if (fechaA === null) return 1;
      if (fechaB === null) return -1;
      return desc ? fechaB - fechaA : fechaA - fechaB;
    };

    resultados.sort((a, b) => {
      if (sortOrder === "pendientes_primero") {
        const aPend = a.estado !== "validada" ? 0 : 1;
        const bPend = b.estado !== "validada" ? 0 : 1;
        if (aPend !== bPend) return aPend - bPend;
        const cmpFecha = compararFechas(a, b, true);
        if (cmpFecha !== 0) return cmpFecha;
        const pacA = formatNombre(a.paciente?.nombre, a.paciente?.dni).toLowerCase();
        const pacB = formatNombre(b.paciente?.nombre, b.paciente?.dni).toLowerCase();
        return pacA.localeCompare(pacB, "es");
      }

      if (sortOrder === "fecha_desc" || sortOrder === "fecha_asc") {
        const cmpFecha = compararFechas(a, b, sortOrder === "fecha_desc");
        if (cmpFecha !== 0) return cmpFecha;
        const pacA = formatNombre(a.paciente?.nombre, a.paciente?.dni).toLowerCase();
        const pacB = formatNombre(b.paciente?.nombre, b.paciente?.dni).toLowerCase();
        return pacA.localeCompare(pacB, "es");
      }

      if (sortOrder === "paciente_asc" || sortOrder === "paciente_desc") {
        const pacA = formatNombre(a.paciente?.nombre, a.paciente?.dni).toLowerCase();
        const pacB = formatNombre(b.paciente?.nombre, b.paciente?.dni).toLowerCase();
        const cmpPac = pacA.localeCompare(pacB, "es");
        if (cmpPac !== 0) return sortOrder === "paciente_asc" ? cmpPac : -cmpPac;
        return compararFechas(a, b, true);
      }

      const diagA = (obtenerDiagnosticoVisible(a).texto ?? "").toLowerCase();
      const diagB = (obtenerDiagnosticoVisible(b).texto ?? "").toLowerCase();
      if (!diagA && diagB) return 1;
      if (diagA && !diagB) return -1;
      const cmpDiag = diagA.localeCompare(diagB, "es");
      if (cmpDiag !== 0) return cmpDiag;
      return compararFechas(a, b, true);
    });

    return resultados;
  }, [historias, filtros, sortOrder, privacyMode, formatNombre]);

  const totalPendientes = useMemo(
    () => historias.filter((h) => h.estado === "pendiente_validacion" || h.estado === "pendiente").length,
    [historias]
  );

  const totalValidadas = useMemo(
    () => historias.filter((h) => h.estado === "validada").length,
    [historias]
  );

  const hayFiltrosAvanzadosActivos = Boolean(filtros.patologia || filtros.edad);
  
  const limpiarFiltros = () => {
    setFiltros({
        texto: "",
        estado: "todos",
        patologia: "",
        edad: ""
    });
  };

  const manejarValidarTodas = async () => {
    if (totalPendientes === 0) {
      toast({ title: "Sin pendientes", description: "No hay historias pendientes para validar." });
      return;
    }
    const ok = await dialog.confirm({
      title: "Validación masiva",
      description: `¿Confirmas la validación automática de todas las historias pendientes (${totalPendientes})?`,
      confirmLabel: "Validar todas",
    });
    if (!ok) return;

    try {
      setProcesandoValidacion(true);
      const respuesta = await validarHistoriasMasivas();
      toast({ title: "Validación completada", description: respuesta.mensaje || "Todas las historias fueron validadas." });
      await cargarHistorias();
    } catch (error) {
      console.error(error);
      toast({
        title: "Error de conexión",
        description: "Hubo un problema al conectar con el servidor para la validación masiva.",
        variant: "destructive",
      });
    } finally {
      setProcesandoValidacion(false);
    }
  };

  const manejarEliminarHistoria = async (id: string) => {
    const ok = await dialog.confirm({
      title: "Eliminar historia clínica",
      description: "¿Estás seguro de que deseas eliminar esta historia clínica de forma permanente?",
      confirmLabel: "Eliminar",
      variant: "destructive",
    });
    if (!ok) return;
    const historiaObjetivo = historias.find((h) => h.id === id);
    const dniPaciente = normalizarDni(historiaObjetivo?.paciente?.dni || historiaObjetivo?.paciente?.id);

    try {
      setEstaCargando(true);
      try {
        await eliminarHistoriaRemota(id);
      } catch (err) {
        console.warn("No se pudo eliminar en el servidor, intentando local:", err);
      }
      
      if (typeof window !== "undefined") {
        const { eliminarHistoriaClinica } = await import("@/lib/almacen-datos");
        eliminarHistoriaClinica(id);
      }

      let pacienteEliminado = false;
      if (dniPaciente) {
        try {
          const [restantes, pacienteMaestro] = await Promise.all([
            getHistoriasDePaciente(dniPaciente),
            getPaciente(dniPaciente),
          ]);
          if (pacienteMaestro && restantes.length === 0) {
            const nombreMostrar = (pacienteMaestro.nombre || historiaObjetivo?.paciente?.nombre || "este paciente").replace(/,\s*$/, "");
            const borrarPac = await dialog.confirm({
              title: "Paciente sin historias clínicas",
              description: `El paciente ${nombreMostrar} (DNI ${pacienteMaestro.dni || dniPaciente}) se quedó sin historias clínicas.\n\n¿Deseas eliminar también al paciente?`,
              confirmLabel: "Eliminar paciente",
              cancelLabel: "Conservar paciente",
              variant: "destructive",
            });
            if (borrarPac) {
              pacienteEliminado = await eliminarPacienteRemoto(pacienteMaestro.id || dniPaciente);
            }
          }
        } catch (err) {
          console.warn("No se pudo verificar historias restantes del paciente:", err);
        }
      }
      
      toast({
        title: pacienteEliminado ? "Historia y paciente eliminados" : "Historia clínica eliminada",
        description: pacienteEliminado
          ? "Se eliminaron la última historia clínica y el registro del paciente."
          : "La historia clínica se eliminó correctamente.",
      });
      await cargarHistorias();
    } catch (err: any) {
      toast({
        title: "Error al eliminar",
        description: String(err?.message || err || "No se pudo eliminar la historia clínica."),
        variant: "destructive",
      });
    } finally {
      setEstaCargando(false);
    }
  };

  const manejarEliminarTodas = async () => {
    if (historias.length === 0) {
      toast({ title: "Sin historias", description: "No hay historias clínicas para eliminar." });
      return;
    }
    const confirmacion = await dialog.confirm({
      title: "Reiniciar base de datos",
      description:
        "¿Estás ABSOLUTAMENTE seguro de que deseas eliminar TODAS las historias clínicas, pacientes y borradores del sistema?\n\nEsta acción es irreversible y reiniciará la base de datos.",
      confirmLabel: "Eliminar todo",
      variant: "destructive",
    });
    if (!confirmacion) return;

    try {
      setEstaCargando(true);
      try {
        await eliminarTodasLasHistoriasRemotas();
      } catch (err) {
        console.warn("No se pudo eliminar masivamente en el servidor, intentando local:", err);
      }

      if (typeof window !== "undefined") {
        localStorage.removeItem("neuroclinic_pacientes");
        localStorage.removeItem("neuroclinic_historias");
      }

      toast({
        title: "Sistema reiniciado",
        description: "Se eliminaron todos los datos correctamente.",
      });
      await cargarHistorias();
    } catch (err: any) {
      toast({
        title: "Error al reiniciar",
        description: String(err?.message || err || "No se pudo reiniciar el sistema."),
        variant: "destructive",
      });
    } finally {
      setEstaCargando(false);
    }
  };

  const manejarRefrescar = () => { void cargarHistorias(); };

  if (!mounted) return <div className="p-6 text-muted-foreground">Cargando...</div>;

  return (
    <MedicalLayout currentPage="historias">
      <div className="space-y-6">
        
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold">Historias Clínicas</h1>
            <p className="text-muted-foreground">Gestiona las historias clínicas registradas</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" size="sm" onClick={manejarRefrescar} disabled={estaCargando}>
              <RefreshCw className={`mr-2 h-4 w-4 ${estaCargando ? "animate-spin" : ""}`} />
              Refrescar
            </Button>
            <Button variant="destructive" size="sm" onClick={manejarEliminarTodas} disabled={estaCargando || historias.length === 0}>
              <Trash className="mr-2 h-4 w-4" />
              Borrar Todas
            </Button>
            <Button asChild variant="secondary" size="sm">
                <a href="/pacientes?redirect_to=nueva_historia"><Plus className="mr-2 h-4 w-4"/>Nueva Manual</a>
            </Button>
            <Button asChild variant="default" size="sm">
              <a href="/historias/importar"><FileInput className="mr-2 h-4 w-4" /> Importar</a>
            </Button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <Card><CardHeader className="py-4"><CardTitle className="text-sm font-medium">Total Historias</CardTitle></CardHeader><CardContent className="py-2 text-2xl font-bold">{historias.length}</CardContent></Card>
          <Card><CardHeader className="py-4"><CardTitle className="text-sm font-medium">Requieren Revisión</CardTitle></CardHeader><CardContent className="py-2 text-2xl font-bold text-amber-600">{totalPendientes}</CardContent></Card>
          <Card><CardHeader className="py-4"><CardTitle className="text-sm font-medium">Validadas</CardTitle></CardHeader><CardContent className="py-2 text-2xl font-bold text-green-600">{totalValidadas}</CardContent></Card>
        </div>

        <div className="flex flex-col md:flex-row gap-3 items-center">
            <div className="relative flex-1 w-full">
                <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                <Input 
                    placeholder={privacyMode ? "Buscar por código de paciente, diagnóstico..." : "Buscar por paciente, DNI, diagnóstico..."} 
                    className="pl-9" 
                    value={filtros.texto || ""} 
                    onChange={(e) => handleFiltrosChange("texto", e.target.value)} 
                />
            </div>
            
            <Select value={filtros.estado || "todos"} onValueChange={(v) => handleFiltrosChange("estado", v)}>
                <SelectTrigger className="w-full md:w-[180px]">
                    <SelectValue placeholder="Estado" />
                </SelectTrigger>
                <SelectContent>
                    <SelectItem value="todos">Todos los estados</SelectItem>
                    <SelectItem value="validada">Validada</SelectItem>
                    <SelectItem value="pendiente">Pendiente</SelectItem>
                    <SelectItem value="error">Error</SelectItem>
                </SelectContent>
            </Select>

            <Button 
                variant={hayFiltrosAvanzadosActivos ? "secondary" : "outline"} 
                onClick={() => setMostrarAvanzados(!mostrarAvanzados)}
                className="whitespace-nowrap w-full md:w-auto"
            >
                <Filter className="mr-2 h-4 w-4" />
                Más Filtros
                {mostrarAvanzados ? <ChevronUp className="ml-2 h-4 w-4" /> : <ChevronDown className="ml-2 h-4 w-4" />}
            </Button>
             
             {(filtros.texto || filtros.estado !== "todos" || hayFiltrosAvanzadosActivos) && (
                 <Button variant="ghost" size="icon" onClick={limpiarFiltros} title="Limpiar todo">
                     <X className="h-4 w-4" />
                 </Button>
             )}
        </div>

        {mostrarAvanzados && (
            <FiltrosAvanzados 
                filtros={filtros} 
                onFiltrosChange={handleFiltrosChange} 
                historias={historias} 
            />
        )}

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-4">
            <div className="space-y-1">
              <CardTitle>Listado</CardTitle>
              <CardDescription>{historiasFiltradas.length} resultados</CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
                <Select value={sortOrder} onValueChange={(v) => setSortOrder(v as SortOrderHistorias)}>
                  <SelectTrigger className="h-9 w-[200px]">
                    <div className="flex items-center gap-2">
                      <ArrowUpDown className="h-3.5 w-3.5 text-muted-foreground" />
                      <SelectValue placeholder="Ordenar por..." />
                    </div>
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="pendientes_primero">Por validar primero</SelectItem>
                    <SelectItem value="fecha_desc">Más recientes primero</SelectItem>
                    <SelectItem value="fecha_asc">Más antiguas primero</SelectItem>
                    <SelectItem value="paciente_asc">Paciente (A–Z)</SelectItem>
                    <SelectItem value="paciente_desc">Paciente (Z–A)</SelectItem>
                    <SelectItem value="diagnostico_asc">Diagnóstico (A–Z)</SelectItem>
                  </SelectContent>
                </Select>
                <Button variant="default" size="sm" onClick={manejarValidarTodas} disabled={estaCargando || procesandoValidacion || totalPendientes === 0}>
                  <CheckCheck className={`mr-2 h-4 w-4 ${procesandoValidacion ? "animate-spin" : ""}`} />
                  Validar Todo
                </Button>
            </div>
          </CardHeader>
          <CardContent>
            {error && <div className="mb-4 text-sm text-red-600">{error}</div>}
            {estaCargando ? (
              <div className="text-center py-8 text-muted-foreground">Cargando datos...</div>
            ) : historiasFiltradas.length === 0 ? (
              <div className="text-center py-12 text-muted-foreground">
                 <p>No se encontraron historias.</p>
                 <Button variant="link" onClick={limpiarFiltros}>Limpiar filtros</Button>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <Table className="table-fixed w-full"> 
                  <TableHeader>
                    <TableRow>
                      <TableHead className="w-[250px]">Paciente</TableHead>
                      <TableHead className="w-[130px]">
                        <button
                          type="button"
                          onClick={() => setSortOrder(sortOrder === "fecha_desc" ? "fecha_asc" : "fecha_desc")}
                          className="inline-flex items-center gap-1 hover:text-foreground transition-colors cursor-pointer"
                          title="Ordenar por fecha"
                        >
                          Fecha
                          {sortOrder === "fecha_desc" ? (
                            <ArrowDown className="h-3.5 w-3.5" />
                          ) : sortOrder === "fecha_asc" ? (
                            <ArrowUp className="h-3.5 w-3.5" />
                          ) : (
                            <ArrowUpDown className="h-3.5 w-3.5 opacity-50" />
                          )}
                        </button>
                      </TableHead>
                      <TableHead className="w-[320px]">Diagnóstico</TableHead>
                      <TableHead className="w-[130px]">Estado</TableHead>
                      <TableHead className="w-[80px] text-right">Acciones</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {historiasFiltradas.map((h) => {
                      const dx = obtenerDiagnosticoVisible(h);
                      const tooltipDx = dx.esPresunto
                        ? `Presuntivo: ${dx.listaPresuntos.join(" / ") || dx.texto}`
                        : dx.texto ?? "";

                      return (
                      <TableRow key={h.id} className="cursor-pointer hover:bg-muted/50 transition-colors" onClick={() => router.push(`/historias/detalle?id=${h.id}`)}>
                        <TableCell className="truncate max-w-[250px]">
                          <div className="font-medium truncate" title={formatNombre(h.paciente?.nombre, h.paciente?.dni)}>
                            {formatNombre(h.paciente?.nombre, h.paciente?.dni)}
                          </div>
                          {h.paciente?.dni && (
                            <div className="text-xs text-muted-foreground">
                              DNI: <span className={privacyMode ? blurClass : ""}>{formatDni(h.paciente.dni)}</span>
                            </div>
                          )}
                        </TableCell>
                        
                        <TableCell className="truncate text-xs">
                          {formatearFechaConsulta(h.fecha_consulta)}
                        </TableCell>
                        
                        <TableCell className="max-w-[320px]" title={tooltipDx}>
                          {dx.texto ? (
                            <div className="flex items-center gap-1.5 min-w-0">
                              <span className="truncate">{dx.texto}</span>
                              {dx.esPresunto && (
                                <Badge variant="outline" className="shrink-0 text-[10px] px-1.5 py-0 font-normal bg-amber-50 text-amber-700 border-amber-200">
                                  Presunto
                                </Badge>
                              )}
                            </div>
                          ) : (
                            <span className="text-muted-foreground italic">Sin dx</span>
                          )}
                        </TableCell>
                        
                        <TableCell>
                          <div className="flex flex-col gap-1 items-start">
                            {getEstadoBadge(h.estado)}
                            {h.estado !== "validada" && Array.isArray(h.alertas_validacion) && h.alertas_validacion.length > 0 && (
                              <div className="flex flex-wrap gap-1">
                                {h.alertas_validacion.map((alerta) => (
                                  <Badge
                                    key={alerta}
                                    variant="outline"
                                    className="text-[10px] px-1.5 py-0 font-normal bg-amber-50 text-amber-800 border-amber-200"
                                  >
                                    {alerta}
                                  </Badge>
                                ))}
                              </div>
                            )}
                          </div>
                        </TableCell>
                        
                        <TableCell className="text-right" onClick={(e) => e.stopPropagation()}>
                          <Button 
                            variant="ghost" 
                            size="icon" 
                            className="h-8 w-8 text-destructive hover:text-destructive hover:bg-destructive/10"
                            onClick={() => manejarEliminarHistoria(h.id)}
                            title="Eliminar Historia"
                          >
                            <Trash className="h-4 w-4" />
                          </Button>
                        </TableCell>
                      </TableRow>
                      );
                    })}
                  </TableBody>
                </Table>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </MedicalLayout>
  );
}