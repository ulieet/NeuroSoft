"use client"

import { useEffect, useState, Suspense } from "react"
import { useSearchParams, useRouter } from "next/navigation"
import { MedicalLayout } from "@/components/medical-layout"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Separator } from "@/components/ui/separator"
import { useToast } from "@/components/ui/use-toast"
import { useAppDialog } from "@/components/app-dialog-provider"
import { usePrivacy } from "@/components/privacy-provider"
import { 
  ArrowLeft, 
  Edit, 
  User, 
  RefreshCw, 
  Stethoscope, 
  ClipboardList, 
  Brain,          
  Pill,            
  FlaskConical,    
  TrendingUp,      
  Check,
  Trash,
  Calendar,
  ScanEye,
  History,
  Activity,
  Clock,
  ShieldCheck,
  Download,
  Users,
  Lock
} from "lucide-react"

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"

import {
  obtenerEdadPaciente,
  obtenerHistoriaClinicaPorId,
  obtenerPacientePorId,
  type HistoriaClinica,
  type Paciente,
} from "@/lib/almacen-datos"

import { BASE_URL, eliminarHistoriaRemota } from "@/lib/api-historias"
import {
  getPaciente as getPacienteAPI,
  getHistoriasDePaciente,
  eliminarPacienteRemoto,
  normalizarDni,
} from "@/lib/api-pacientes" // Importamos para buscar el perfil completo

// --- HELPERS DE FORMATO ---
const formatearFechaVista = (fechaStr?: string | null) => {
  if (!fechaStr || typeof fechaStr !== "string" || fechaStr.trim() === "") return "—";
  if (fechaStr.includes("-")) {
    const partes = fechaStr.split("T")[0].split("-");
    if (partes.length === 3) {
      const [anio, mes, dia] = partes;
      return `${dia}/${mes}/${anio}`;
    }
  }
  return fechaStr;
};

const mostrarDato = (dato: string | null | undefined) => {
  return dato && dato.trim() !== "" ? dato : "—";
}

function calcularEdadEntreFechas(fechaNacimientoStr?: string, fechaEventoStr?: string): number | null {
  if (!fechaNacimientoStr || !fechaEventoStr) return null;
  const nac = new Date(fechaNacimientoStr);
  const evento = new Date(fechaEventoStr);
  if (isNaN(nac.getTime()) || isNaN(evento.getTime())) return null;

  let anios = evento.getFullYear() - nac.getFullYear();
  const mes = evento.getMonth() - nac.getMonth();
  if (mes < 0 || (mes === 0 && evento.getDate() < nac.getDate())) {
    anios--;
  }
  return anios >= 0 ? anios : null;
}

function calcularAniosHastaHoy(fechaInicioStr?: string): number | null {
  if (!fechaInicioStr) return null;
  const inicio = new Date(fechaInicioStr);
  if (isNaN(inicio.getTime())) return null;
  const hoy = new Date();
  let anios = hoy.getFullYear() - inicio.getFullYear();
  const mes = hoy.getMonth() - inicio.getMonth();
  if (mes < 0 || (mes === 0 && hoy.getDate() < inicio.getDate())) {
    anios--;
  }
  return anios >= 0 ? anios : null;
}

const getEstadoBadge = (estado: string) => {
  switch (estado) {
    case "validada": 
      return <Badge className="bg-green-100 text-green-800 border-green-200 hover:bg-green-100"><Check className="w-3 h-3 mr-1" />Validada</Badge>
    case "pendiente": 
    case "pendiente_validacion": 
      return <Badge className="bg-blue-100 text-blue-800 border-blue-200 hover:bg-blue-100"><Clock className="w-3 h-3 mr-1" />Pendiente</Badge>
    default: 
      return <Badge variant="destructive">Error</Badge>
  }
}

const getCriticidadBadge = (nivel?: string) => {
  if (!nivel) return <Badge variant="outline">N/A</Badge>
  switch (nivel) {
    case "critico": return <Badge variant="destructive">Crítico</Badge>
    case "alto": return <Badge className="bg-orange-100 text-orange-800 border-orange-200 hover:bg-orange-100">Alto</Badge>
    case "medio": return <Badge className="bg-yellow-100 text-yellow-800 border-yellow-200 hover:bg-yellow-100">Medio</Badge>
    case "bajo": return <Badge variant="outline" className="bg-slate-100 text-slate-800 border-slate-200">Bajo</Badge>
    default: return <Badge variant="outline">{nivel}</Badge>
  }
}

const getBadgeSiNo = (valor?: boolean) => {
  if (valor === undefined) return <Badge variant="outline">N/A</Badge>
  return valor ? <Badge variant="secondary">Sí</Badge> : <Badge variant="outline">No</Badge>
}

const renderizarRMN = (textoJson?: string) => {
  if (!textoJson) return <p className="text-sm text-muted-foreground">Sin datos registrados.</p>;
  try {
    const datos = JSON.parse(textoJson);
    if (!Array.isArray(datos) || datos.length === 0) return <p className="text-sm text-muted-foreground">Sin datos estructurados.</p>;
    return (
      <div className="space-y-3">
        {datos.map((rmn: any, index: number) => (
          <div key={index} className="border rounded-md p-3 text-sm bg-card shadow-sm space-y-2">
            <div className="flex items-center justify-between border-b pb-1.5">
              <span className="font-semibold text-primary">{rmn.tipo_estudio || "RMN"}</span>
              {rmn.fecha && (
                <div className="flex items-center gap-1 text-xs text-muted-foreground font-medium">
                  <Calendar className="h-3.5 w-3.5" />
                  <span>{formatearFechaVista(rmn.fecha)}</span>
                </div>
              )}
            </div>
            {rmn.hallazgos && (
              <p className="text-xs text-foreground/90 leading-relaxed italic">{rmn.hallazgos}</p>
            )}
            <div className="flex flex-wrap gap-2 text-muted-foreground pt-1">
              {rmn.actividad && (
                <div className="flex items-center gap-1">
                  <span className="text-[11px] font-medium text-muted-foreground">Actividad:</span>
                  {rmn.actividad === "Activa" ? (
                    <Badge variant="destructive" className="h-5 px-1.5 text-[10px]">Activa</Badge>
                  ) : (
                    <Badge variant="outline" className="h-5 px-1.5 text-[10px]">{rmn.actividad}</Badge>
                  )}
                </div>
              )}
              {rmn.gd && (
                <div className="flex items-center gap-1">
                  <span className="text-[11px] font-medium text-muted-foreground">Gd:</span>
                  {rmn.gd === "Captante" || rmn.gd === "Positiva" ? (
                    <Badge variant="destructive" className="h-5 px-1.5 text-[10px]">Captante</Badge>
                  ) : (
                    <Badge variant="outline" className="h-5 px-1.5 text-[10px]">{rmn.gd}</Badge>
                  )}
                </div>
              )}
            </div>
            {rmn.regiones && rmn.regiones.length > 0 && (
              <div className="pt-1.5 border-t border-dashed">
                <span className="block text-[11px] font-semibold text-foreground mb-1">Regiones afectación:</span>
                <div className="flex flex-wrap gap-1">
                  {rmn.regiones.map((reg: string, i: number) => (
                    <Badge key={i} variant="outline" className="text-[10px] px-1.5 h-4 bg-muted/50">{reg}</Badge>
                  ))}
                </div>
              </div>
            )}
          </div>
        ))}
      </div>
    );
  } catch (e) { return <p className="text-sm text-muted-foreground whitespace-pre-wrap">{textoJson}</p>; }
};

function PaginaDetalleHistoria() {
  const searchParams = useSearchParams()
  const router = useRouter()
  const historiaId = searchParams.get("id")
  const { toast } = useToast()
  const dialog = useAppDialog()
  const {
    privacyMode,
    formatNombre,
    formatDni,
    formatFechaNacimiento,
    formatAfiliado,
    sanitizeText,
    blurClass,
  } = usePrivacy() 

  const [historia, setHistoria] = useState<HistoriaClinica | null>(null)
  const [paciente, setPaciente] = useState<Paciente | null>(null)
  const [estaCargando, setEstaCargando] = useState(true)
  const [estaEliminando, setEstaEliminando] = useState(false) 
  const [estaValidando, setEstaValidando] = useState(false)
  
  const [datosBackendOriginales, setDatosBackendOriginales] = useState<any>(null)

  useEffect(() => {
    if (!historiaId) {
      setEstaCargando(false)
      return
    }
    
    const cargarDatos = async () => {
      setEstaCargando(true)
      try {
        // 1. INTENTAR BACKEND PARA LA HISTORIA
        const resH = await fetch(`${BASE_URL}/historias/${historiaId}/borrador`);
        
        if (resH.ok) {
          const dataH = await resH.json();
          setDatosBackendOriginales(dataH); 

          const fuenteDatos = dataH.validada || dataH.borrador || {};
          const pInfo = fuenteDatos.paciente || {};
          const enf = fuenteDatos.enfermedad || {};
          const cons = fuenteDatos.consulta || {};
          
          // Mapeo de nombre/apellido (El servidor suele mandar "Apellido, Nombre")
          let nombreComp = pInfo.nombre || "";
          let apellido = "";
          let nombre = "";
          if (nombreComp.includes(",")) {
            const partes = nombreComp.split(",");
            apellido = partes[0].trim();
            nombre = partes[1].trim();
          } else {
            apellido = nombreComp;
          }

          const dniPaciente = (pInfo.dni || "").trim();

          // --- CARGA DEL PERFIL COMPLETO DEL PACIENTE ---
          // Solo consultamos el maestro si la historia tiene DNI; si no, usamos los datos propios de la historia
          const perfilRemoto = dniPaciente ? await getPacienteAPI(dniPaciente) : null;
          
          if (perfilRemoto && perfilRemoto.id) {
            const pNombre = perfilRemoto.nombre || "Paciente Desconocido";
            setPaciente({
              id: String(perfilRemoto.id),
              nombre: pNombre.includes(",") ? (pNombre.split(",")[1]?.trim() || pNombre) : pNombre,
              apellido: pNombre.includes(",") ? (pNombre.split(",")[0]?.trim() || "") : "",
              dni: perfilRemoto.dni || "",
              fechaNacimiento: perfilRemoto.fecha_nacimiento || "",
              sexo: perfilRemoto.sexo || pInfo.sexo || "", telefono: "", email: "", direccion: "",
              obraSocial: perfilRemoto.obra_social || "",
              numeroAfiliado: perfilRemoto.nro_afiliado || "",
              fechaRegistro: "", observaciones: ""
            });
          } else {
            // Fallback: Buscar en LocalStorage si el servidor no tiene el perfil completo
            const pLocal = dniPaciente ? obtenerPacientePorId(dniPaciente) : null;
            if (pLocal) {
              setPaciente(pLocal);
            } else {
              // Si no existe perfil en ningún lado, usamos lo que trajo la historia
              setPaciente({
                id: dniPaciente || dataH.id,
                nombre,
                apellido: apellido || (!nombre ? "Paciente Desconocido" : ""),
                dni: dniPaciente,
                fechaNacimiento: pInfo.fecha_nacimiento || "", 
                sexo: "", telefono: "", email: "", direccion: "",
                obraSocial: pInfo.obra_social || "", 
                numeroAfiliado: pInfo.nro_afiliado || "",
                fechaRegistro: new Date().toISOString(), observaciones: ""
              });
            }
          }

          // Mapeo de Historia
          setHistoria({
            id: dataH.id,
            pacienteId: dniPaciente,
            fecha: cons.fecha || "",
            diagnostico: enf.diagnostico || "",
            codigoDiagnostico: enf.codigo,
            formaEvolutiva: enf.forma,
            fechaInicioEnfermedad: enf.fecha_inicio,
            escalaEDSS: enf.edss,
            estado: dataH.estado, 
            nivelCriticidad: dataH.nivel_criticidad || fuenteDatos.nivel_criticidad || "medio",
            medico: cons.medico || "",
            sintomasPrincipales: fuenteDatos.secciones_texto?.sintomas_principales || fuenteDatos.texto_original || "",
            antecedentes: fuenteDatos.secciones_texto?.antecedentes || "",
            agrupacionSindromica: fuenteDatos.secciones_texto?.agrupacion_sindromica || "",
            examenFisico: fuenteDatos.secciones_texto?.examen_fisico || "", 
            evolucion: fuenteDatos.secciones_texto?.evolucion || "", 
            fechaImportacion: new Date().toISOString(),
            medicamentos: (fuenteDatos.tratamientos || []).map((t: any) => ({
                droga: t.molecula || t.droga || "Sin nombre",
                molecula: t.molecula, dosis: t.dosis, frecuencia: t.frecuencia,
                estado: t.estado || "Activo", tolerancia: true 
            })),
            tratamiento: fuenteDatos.secciones_texto?.comentario || "", 
            estudiosComplementarios: {
              puncionLumbar: fuenteDatos.complementarios?.puncion_lumbar?.realizada || false,
              examenLCR: fuenteDatos.complementarios?.lcr?.realizado || false,
              texto: fuenteDatos.complementarios?.rmn ? JSON.stringify(fuenteDatos.complementarios.rmn) : ""
            },
            patologia: "Neurología" 
          });
        } else {
          // 2. FALLBACK TOTAL LOCAL STORAGE (Si falla el servidor)
          cargarDesdeLocalStorage();
        }
      } catch (error) { 
        console.warn("Error de conexión. Cargando datos locales.");
        cargarDesdeLocalStorage();
      }
      setEstaCargando(false)
    }

    const cargarDesdeLocalStorage = () => {
      const hLocal = obtenerHistoriaClinicaPorId(historiaId);
      if (hLocal) {
        setHistoria(hLocal);
        const pLocal = obtenerPacientePorId(hLocal.pacienteId);
        if (pLocal) setPaciente(pLocal);
      }
    }

    cargarDatos()
  }, [historiaId])

  const handleValidarHistoria = async () => {
    if (!historiaId || !datosBackendOriginales) return;
    setEstaValidando(true);

    try {
      const payloadOriginal = datosBackendOriginales.borrador || datosBackendOriginales.validada;
      
      const res = await fetch(`${BASE_URL}/historias/${historiaId}/validacion`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...payloadOriginal, 
          estado: "validada"
        })
      });

      if (res.ok) {
        toast({ title: "Historia validada", description: "El registro ha sido marcado como oficial." });
        setHistoria(prev => prev ? { ...prev, estado: "validada" } : null);
      } else { throw new Error(); }
    } catch (error) {
      toast({ title: "Error", description: "No se pudo validar la historia.", variant: "destructive" });
    } finally { setEstaValidando(false); }
  }

  const handleEliminarHistoria = async () => {
    if (!historiaId) return;
    setEstaEliminando(true);
    try {
      await eliminarHistoriaRemota(historiaId);

      const dniPaciente = normalizarDni(paciente?.dni || paciente?.id);
      let pacienteEliminado = false;
      if (dniPaciente) {
        try {
          const [restantes, pacienteMaestro] = await Promise.all([
            getHistoriasDePaciente(dniPaciente),
            getPacienteAPI(dniPaciente),
          ]);
          if (pacienteMaestro && restantes.length === 0) {
            const nombreMostrar = (pacienteMaestro.nombre || [paciente?.apellido, paciente?.nombre].filter(Boolean).join(", ") || "este paciente").replace(/,\s*$/, "");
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
        title: pacienteEliminado ? "Historia y paciente eliminados" : "Historia eliminada",
        description: pacienteEliminado
          ? "Se eliminaron la última historia clínica y el registro del paciente."
          : "Registro borrado correctamente.",
      });
      router.push(`/historias`);
    } catch (error) { toast({ title: "Error", description: "No se pudo eliminar.", variant: "destructive" }); }
    finally { setEstaEliminando(false); }
  }

  const descargarArchivo = () => {
    if (privacyMode) {
      toast({
        title: "Descarga bloqueada en Modo Privacidad",
        description: "Desactivá el Modo Privacidad en la barra superior para abrir el documento original.",
      });
      return;
    }
    const url = `${BASE_URL}/historias/${historiaId}/archivo`;
    window.open(url, '_blank');
  };

  if (estaCargando) return <div className="flex items-center justify-center min-h-[400px]"><RefreshCw className="h-8 w-8 animate-spin text-muted-foreground" /><p className="ml-2">Cargando...</p></div>
  if (!historia || !paciente) return <div className="p-10 text-center"><Button onClick={() => router.push("/historias")}><ArrowLeft className="mr-2 h-4 w-4" />Volver</Button></div>

  const edadInicioSintomas = calcularEdadEntreFechas(paciente.fechaNacimiento, historia.fechaInicioEnfermedad)
  const tiempoEvolucion = calcularAniosHastaHoy(historia.fechaInicioEnfermedad)

  return (
    <MedicalLayout currentPage="historias">
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="sm" onClick={() => router.push("/historias")} title="Volver al listado de historias">
              <ArrowLeft className="h-4 w-4" />
            </Button>
            <div className="flex-1">
              <h1 className="text-2xl font-bold text-balance">Resumen de Historia Clínica</h1>
              <p className="text-muted-foreground">
                Paciente: {formatNombre(paciente.nombre, paciente.dni, paciente.apellido)}
              </p>
              <p className="text-sm text-muted-foreground">Fecha de Consulta: {formatearFechaVista(historia.fecha)}</p>
            </div>
          </div>
          
          <div className="flex flex-wrap gap-2"> 
            
            <Button 
                variant="outline" 
                className="border-[#003e66] text-[#003e66] hover:bg-blue-50"
                onClick={descargarArchivo}
                title={privacyMode ? "Bloqueado mientras el Modo Privacidad está activo" : "Abrir documento original"}
            >
                <Download className="mr-2 h-4 w-4" />
                {privacyMode ? "Original bloqueado" : "Abrir Original"}
            </Button>

            {historia.estado !== "validada" && (
              <Button 
                className="bg-primary text-white shadow-sm"
                onClick={handleValidarHistoria}
                disabled={estaValidando}
              >
                {estaValidando ? <RefreshCw className="mr-2 h-4 w-4 animate-spin"/> : <ShieldCheck className="mr-2 h-4 w-4" />}
                Validar Historia
              </Button>
            )}

            {privacyMode ? (
              <Button
                variant="outline"
                onClick={() =>
                  toast({
                    title: "Edición bloqueada en Modo Privacidad",
                    description: "Desactivá el Modo Privacidad en la barra superior para editar esta historia clínica.",
                  })
                }
                title="Bloqueado mientras el Modo Privacidad está activo"
              >
                <Lock className="mr-2 h-4 w-4" />
                Editar bloqueado
              </Button>
            ) : (
              <Button variant="outline" asChild>
                <a href={`/historias/editar?id=${historia.id}`}><Edit className="mr-2 h-4 w-4" />Editar</a>
              </Button>
            )}
            
            <AlertDialog>
              <AlertDialogTrigger asChild><Button variant="destructive" size="sm" disabled={estaEliminando}>{estaEliminando ? <RefreshCw className="mr-2 h-4 w-4 animate-spin"/> : <Trash className="mr-2 h-4 w-4" />}Eliminar</Button></AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader><AlertDialogTitle>¿Eliminar historia?</AlertDialogTitle><AlertDialogDescription>Acción irreversible.</AlertDialogDescription></AlertDialogHeader>
                <AlertDialogFooter><AlertDialogCancel>Cancelar</AlertDialogCancel><AlertDialogAction onClick={handleEliminarHistoria} className="bg-destructive">Confirmar</AlertDialogAction></AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="lg:col-span-2 space-y-6">
            <Card>
              <CardHeader><CardTitle>Datos del Paciente</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <div className="font-semibold text-lg">
                  {formatNombre(paciente.nombre, paciente.dni, paciente.apellido)}
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                    <div>
                      <span className="font-bold text-foreground">DNI:</span>{" "}
                      <span className={`font-mono ml-1 ${privacyMode ? blurClass : ""}`}>{formatDni(paciente.dni)}</span>
                    </div>
                    <div>
                      <span className="font-bold text-foreground">Género:</span>{" "}
                      <span className="ml-1">
                        {paciente.sexo === "F" ? "Femenino" : paciente.sexo === "M" ? "Masculino" : "Sin definir"}
                      </span>
                    </div>
                    <div>
                      <span className="font-bold text-foreground">Nacimiento:</span>{" "}
                      <span className={`ml-1 ${privacyMode ? blurClass : ""}`}>
                        {formatFechaNacimiento(paciente.fechaNacimiento, formatearFechaVista(paciente.fechaNacimiento))}
                      </span>
                    </div>
                    <div><span className="font-bold text-foreground">Edad:</span> <span className="ml-1">{obtenerEdadPaciente(paciente.fechaNacimiento)} años</span></div>
                    <div><span className="font-bold text-foreground">Obra Social:</span> <span className="ml-1">{mostrarDato(paciente.obraSocial)}</span></div>
                    <div>
                      <span className="font-bold text-foreground">Nro. Afiliado:</span>{" "}
                      <span className={`ml-1 font-mono ${privacyMode ? blurClass : ""}`}>{formatAfiliado(paciente.numeroAfiliado)}</span>
                    </div>
                </div>
                <Separator className="my-2"/>
                {paciente.dni && (
                  <Button variant="outline" className="w-full sm:w-auto" onClick={() => router.push(`/pacientes/detalle?id=${paciente.dni}`)}><User className="mr-2 h-4 w-4" />Ver Perfil Completo</Button>
                )}
              </CardContent>
            </Card>

            {/* Resto del componente (Cuadro Clínico, Diagnóstico, etc.) se mantiene igual */}
            <Card>
              <CardHeader><CardTitle className="flex items-center gap-2"><ClipboardList className="h-5 w-5" />Cuadro Clínico</CardTitle></CardHeader>
              <CardContent className="space-y-4">
                  <div><h4 className="text-sm font-bold mb-1">Síntomas / Enfermedad Actual</h4><p className="text-sm text-muted-foreground whitespace-pre-wrap">{mostrarDato(sanitizeText(historia.sintomasPrincipales, paciente))}</p></div>
                  <Separator />
                  {historia.antecedentes && (
                    <>
                      <div>
                        <h4 className="text-sm font-bold mb-1 flex items-center gap-2"><History className="w-3 h-3" /> Antecedentes Personales</h4>
                        <p className="text-sm text-muted-foreground whitespace-pre-wrap">{sanitizeText(historia.antecedentes, paciente)}</p>
                      </div>
                      <Separator />
                    </>
                  )}
                  {datosBackendOriginales?.borrador?.secciones_texto?.antecedentes_familiares && (
                    <>
                      <div>
                        <h4 className="text-sm font-bold mb-1 flex items-center gap-2"><Users className="w-3 h-3" /> Antecedentes Familiares</h4>
                        <p className="text-sm text-muted-foreground whitespace-pre-wrap">{sanitizeText(datosBackendOriginales.borrador.secciones_texto.antecedentes_familiares, paciente)}</p>
                      </div>
                      <Separator />
                    </>
                  )}
                  {historia.agrupacionSindromica && (<><div><h4 className="text-sm font-bold mb-1 flex items-center gap-2"><Activity className="w-3 h-3" /> Agrupación Sindrómica</h4><p className="text-sm text-muted-foreground whitespace-pre-wrap">{sanitizeText(historia.agrupacionSindromica, paciente)}</p></div><Separator /></>)}
                  <div><h4 className="text-sm font-bold mb-1">Examen Físico</h4><p className="text-sm text-muted-foreground whitespace-pre-wrap">{mostrarDato(sanitizeText(historia.examenFisico, paciente))}</p></div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle className="flex items-center gap-2"><Brain className="h-5 w-5" />Diagnóstico</CardTitle></CardHeader>
              <CardContent className="space-y-5"> 
                  <div className="w-full">
                    <p className="text-sm font-medium text-muted-foreground mb-1">Diagnóstico Principal</p>
                    <p className="text-md font-semibold leading-relaxed text-balance">{mostrarDato(historia.diagnostico)}</p>
                  </div>
                  <Separator />
                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-6">
                    <div>
                      <p className="text-sm font-medium text-muted-foreground">Código (CIE-10)</p>
                      <p className="text-base font-mono mt-0.5">{mostrarDato(historia.codigoDiagnostico)}</p>
                    </div>
                    <div>
                      <p className="text-sm font-medium text-muted-foreground">Forma Evolutiva</p>
                      <p className="text-base mt-0.5">{mostrarDato(historia.formaEvolutiva)}</p>
                    </div>
                    <div>
                      <p className="text-sm font-medium text-muted-foreground">Categoría</p>
                      <p className="text-base mt-0.5">{mostrarDato(historia.patologia)}</p>
                    </div>
                  </div>
                  {datosBackendOriginales?.borrador?.enfermedad?.diagnosticos_diferenciales && datosBackendOriginales.borrador.enfermedad.diagnosticos_diferenciales.length > 0 && (
                    <>
                      <Separator className="my-2" />
                      <div>
                        <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-1.5">Diagnósticos Presuntivos / Diferenciales</p>
                        <div className="flex flex-wrap gap-1.5">
                          {datosBackendOriginales.borrador.enfermedad.diagnosticos_diferenciales.map((dif: string, index: number) => (
                            <Badge key={index} variant="outline" className="bg-slate-50 text-slate-700 border-slate-300 font-normal text-xs py-0.5">
                              {dif}
                            </Badge>
                          ))}
                        </div>
                      </div>
                    </>
                  )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle className="flex items-center gap-2"><Pill className="h-5 w-5" />Plan Terapéutico</CardTitle></CardHeader>
              <CardContent className="space-y-6">
                <div>
                  <h4 className="text-sm font-bold mb-2">Medicación Solicitada</h4>
                  {(!historia.medicamentos || historia.medicamentos.length === 0) ? (<p className="text-sm text-muted-foreground">No se registraron medicamentos.</p>) : (
                    <div className="overflow-x-auto border rounded-md"><Table><TableHeader><TableRow><TableHead>Droga</TableHead><TableHead>Dosis/Frecuencia</TableHead><TableHead>Estado</TableHead></TableRow></TableHeader>
                        <TableBody>{historia.medicamentos.map((med: any, index: number) => (
                            <TableRow key={index}><TableCell className="font-medium">{med.molecula || med.droga}</TableCell><TableCell>{med.dosis || ""}{med.frecuencia ? ` - ${med.frecuencia}` : ""}</TableCell>
                                <TableCell>{med.estado === "Activo" ? <Badge variant="secondary" className="bg-green-100 text-green-800">Activo</Badge> : <Badge variant="outline">{med.estado || "—"}</Badge>}</TableCell>
                            </TableRow>))}</TableBody></Table></div>)}
                </div>
                <Separator />
                <div><h4 className="text-sm font-bold mb-1">Comentario Médico</h4><p className="text-sm text-muted-foreground whitespace-pre-wrap border-l-2 border-primary/20 pl-3 italic">{mostrarDato(sanitizeText(historia.tratamiento, paciente))}</p></div>
              </CardContent>
            </Card>
          </div>

          <div className="space-y-6">
            <Card>
              <CardHeader><CardTitle className="flex items-center gap-2"><Stethoscope className="h-5 w-5" />Consulta</CardTitle></CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-2">
                  <p className="text-sm font-medium text-muted-foreground">Estado</p>
                  <div className="flex flex-wrap items-center gap-1.5">
                    {getEstadoBadge(historia.estado)}
                  </div>
                  {historia.estado !== "validada" &&
                    Array.isArray(datosBackendOriginales?.alertas_validacion) &&
                    datosBackendOriginales.alertas_validacion.length > 0 && (
                      <div className="pt-1 space-y-1.5">
                        <p className="text-xs font-medium text-amber-800">Datos faltantes para validar:</p>
                        <div className="flex flex-wrap gap-1.5">
                          {datosBackendOriginales.alertas_validacion.map((alerta: string) => (
                            <Badge
                              key={alerta}
                              variant="outline"
                              className="text-xs bg-amber-50 text-amber-800 border-amber-200 font-normal"
                            >
                              {alerta}
                            </Badge>
                          ))}
                        </div>
                      </div>
                    )}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle className="flex items-center gap-2"><TrendingUp className="h-5 w-5" />Índices Clave</CardTitle></CardHeader>
              <CardContent className="space-y-4">
                <div><p className="text-sm font-medium text-muted-foreground">Grado Discapacidad (EDSS)</p><p className="text-xl font-bold">{historia.escalaEDSS ?? <span className="text-sm font-normal text-muted-foreground italic">No reportado</span>}</p></div>
                <Separator />
                <div><p className="text-sm font-medium text-muted-foreground">Edad Inicio Síntomas</p><p className="text-base">{edadInicioSintomas !== null ? `${edadInicioSintomas} años` : <span className="text-sm font-normal text-muted-foreground italic">No reportado</span>}</p></div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle className="flex items-center gap-2"><FlaskConical className="h-5 w-5" />Estudios Complementarios</CardTitle></CardHeader>
              <CardContent className="space-y-5">
                {/* Punción Lumbar */}
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold">Punción Lumbar</span>
                    {getBadgeSiNo(historia.estudiosComplementarios?.puncionLumbar)}
                  </div>
                  {datosBackendOriginales?.borrador?.complementarios?.puncion_lumbar?.bandas && (
                    <div className="flex items-center justify-between text-xs text-muted-foreground">
                      <span>Bandas Oligoclonales (LCR):</span>
                      <Badge variant="outline" className="font-semibold text-foreground">
                        {datosBackendOriginales.borrador.complementarios.puncion_lumbar.bandas}
                      </Badge>
                    </div>
                  )}
                </div>

                <Separator />

                {/* Resonancia Magnética */}
                <div>
                  <p className="text-sm font-semibold mb-2 flex items-center gap-2"><ScanEye className="h-4 w-4"/> Resonancia Magnética</p>
                  <div className="max-h-80 overflow-y-auto">{renderizarRMN(historia.estudiosComplementarios?.texto)}</div>
                </div>

                {/* Potenciales Evocados */}
                {datosBackendOriginales?.borrador?.complementarios?.potenciales_evocados && datosBackendOriginales.borrador.complementarios.potenciales_evocados.length > 0 && (
                  <>
                    <Separator />
                    <div>
                      <p className="text-sm font-semibold mb-2">Potenciales Evocados (PEV / PESS / PEAT)</p>
                      <div className="space-y-2">
                        {datosBackendOriginales.borrador.complementarios.potenciales_evocados.map((pot: any, idx: number) => (
                          <div key={idx} className="border rounded p-2.5 text-xs bg-slate-50 space-y-1">
                            <div className="flex items-center justify-between font-medium text-slate-800">
                              <span>{pot.tipo_estudio || "Potenciales Evocados"}</span>
                              {pot.fecha && <span className="text-[11px] text-muted-foreground">{formatearFechaVista(pot.fecha)}</span>}
                            </div>
                            {pot.hallazgos && <p className="text-slate-600 italic leading-snug">{pot.hallazgos}</p>}
                          </div>
                        ))}
                      </div>
                    </div>
                  </>
                )}

                {/* Laboratorios y Serologías */}
                {datosBackendOriginales?.borrador?.complementarios?.laboratorios && datosBackendOriginales.borrador.complementarios.laboratorios.length > 0 && (
                  <>
                    <Separator />
                    <div>
                      <p className="text-sm font-semibold mb-2">Laboratorios y Serologías</p>
                      <div className="space-y-2">
                        {datosBackendOriginales.borrador.complementarios.laboratorios.map((lab: any, idx: number) => (
                          <div key={idx} className="border rounded p-2 text-xs bg-slate-50 space-y-1">
                            <span className="font-medium text-primary block">{lab.estudio}</span>
                            <p className="text-slate-600 leading-snug">{lab.resultado}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  </>
                )}

                {/* Otros Estudios (EEG / Ecocardiograma / TAC) */}
                {datosBackendOriginales?.borrador?.complementarios?.otros_estudios && datosBackendOriginales.borrador.complementarios.otros_estudios.length > 0 && (
                  <>
                    <Separator />
                    <div>
                      <p className="text-sm font-semibold mb-2">Otros Estudios (EEG / Eco)</p>
                      <div className="space-y-2">
                        {datosBackendOriginales.borrador.complementarios.otros_estudios.map((otro: any, idx: number) => (
                          <div key={idx} className="border rounded p-2 text-xs bg-slate-50 space-y-1">
                            <div className="flex items-center justify-between font-medium text-slate-800">
                              <span>{otro.tipo}</span>
                              {otro.fecha && <span className="text-[11px] text-muted-foreground">{formatearFechaVista(otro.fecha)}</span>}
                            </div>
                            {otro.hallazgos && <p className="text-slate-600 italic">{otro.hallazgos}</p>}
                          </div>
                        ))}
                      </div>
                    </div>
                  </>
                )}

              </CardContent>
            </Card>
            
             
          </div>
        </div>
      </div>
    </MedicalLayout>
  )
}

export default function PaginaDetalleHistoriaSuspenseWrapper() {
  return (
    <Suspense fallback={<div className="flex items-center justify-center min-h-screen"><RefreshCw className="animate-spin h-10 w-10 text-primary" /></div>}>
      <PaginaDetalleHistoria />
    </Suspense>
  )
}