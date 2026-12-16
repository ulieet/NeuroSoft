"use client"

import { useEffect, useState, Suspense } from "react"
import { useRouter, useSearchParams } from "next/navigation"
import { MedicalLayout } from "@/components/medical-layout"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { useToast } from "@/components/ui/use-toast"
import { 
  ArrowLeft, 
  Save, 
  RefreshCw, 
  Brain, 
  Pill, 
  ClipboardList, 
  TrendingUp, 
  User,
  Edit,
  Trash, 
  Plus,
  Activity,
  History,
  Stethoscope,
  AlertTriangle,
  Info,
  Lock
} from "lucide-react"

import {
  obtenerHistoriaClinicaPorId,
  obtenerPacientePorId,
  obtenerHistoriasClinicas, 
  guardarHistoriasClinicas, 
  type HistoriaClinica,
  type Paciente,
  type Medicamento,
} from "@/lib/almacen-datos"

import { BASE_URL } from "@/lib/api-historias"
import { getPaciente, normalizarDni, type PacienteBackend } from "@/lib/api-pacientes"
import { useAppDialog } from "@/components/app-dialog-provider"
import { usePrivacy } from "@/components/privacy-provider"
import {
  getHoyIso,
  normalizarFechaAInputDate,
  validarCoherenciaFechasClinicas,
  validarDni,
  validarFechaIso,
} from "@/lib/validaciones"

function nombresSonCompatibles(nombreA?: string | null, nombreB?: string | null): boolean {
  const tokenizar = (s?: string | null) =>
    (s || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .replace(/[^a-z\s]/g, " ")
      .split(/\s+/)
      .filter((t) => t.length >= 2 && t !== "desconocido" && t !== "paciente")

  const toksA = tokenizar(nombreA)
  const toksB = tokenizar(nombreB)
  if (toksA.length === 0 || toksB.length === 0) return true
  const setB = new Set(toksB)
  return toksA.some((t) => setB.has(t))
}

const generarOpcionesEDSS = () => {
  const opciones = []
  for (let i = 0; i <= 10; i += 0.5) {
    opciones.push({ valor: i, etiqueta: i.toFixed(1) })
  }
  return opciones
}
const opcionesEDSS = generarOpcionesEDSS()

function PaginaEditarHistoria() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const historiaId = searchParams.get("id") 
  const { toast } = useToast()
  const dialog = useAppDialog()
  const { privacyMode, setPrivacyMode, formatNombre, formatDni, blurClass } = usePrivacy()

  const [paciente, setPaciente] = useState<Paciente | null>(null)
  const [datosFuenteOriginales, setDatosFuenteOriginales] = useState<any>(null)
  const [dniPersistido, setDniPersistido] = useState<string>("")
  const [pacienteExistenteDni, setPacienteExistenteDni] = useState<PacienteBackend | null>(null)
  const [verificandoDni, setVerificandoDni] = useState(false)
  const [estaCargando, setEstaCargando] = useState(true)
  const [estaGuardando, setEstaGuardando] = useState(false);
  const [formData, setFormData] = useState<Partial<HistoriaClinica>>({})

  useEffect(() => {
    if (!historiaId) {
      setEstaCargando(false)
      return
    }

    const cargarDatos = async () => {
      setEstaCargando(true)

      try {
        const res = await fetch(`${BASE_URL}/historias/${historiaId}/borrador`)
        
        if (res.ok) {
          const data = await res.json()
          
          const fuenteDatos = data.validada || data.borrador || {}
          setDatosFuenteOriginales(fuenteDatos)
          
          const pInfo = fuenteDatos.paciente || {}
          const enf = fuenteDatos.enfermedad || {}
          const cons = fuenteDatos.consulta || {}

          let nombre = pInfo.nombre || ""
          let apellido = ""
          if (nombre && nombre.includes(",")) {
            const partes = nombre.split(",")
            apellido = partes[0].trim()
            nombre = partes[1].trim()
          } else if (nombre) {
            apellido = nombre
            nombre = ""
          }

          const pBorrador = data.borrador?.paciente || {}
          const dniInicial = (pInfo.dni || pBorrador.dni || "").trim()
          const dniInicialLimpio = dniInicial.replace(/\D/g, "")
          setDniPersistido(dniInicialLimpio.length >= 6 ? dniInicialLimpio : "")
          setPaciente({
            id: historiaId,
            nombre,
            apellido,
            dni: dniInicial,
            fechaNacimiento: pInfo.fecha_nacimiento || pBorrador.fecha_nacimiento || "",
            sexo: pInfo.sexo || pBorrador.sexo || "", telefono: "", email: "", direccion: "", 
            obraSocial: pInfo.obra_social || pBorrador.obra_social || "", 
            numeroAfiliado: pInfo.nro_afiliado || pBorrador.nro_afiliado || "", 
            fechaRegistro: "", observaciones: ""
          })

          setFormData({
            id: data.id,
            pacienteId: historiaId,
            fecha: normalizarFechaAInputDate(cons.fecha), 
            
            diagnostico: enf.diagnostico || "",
            codigoDiagnostico: enf.codigo || "",
            formaEvolutiva: enf.forma || "",
            patologia: "Neurología", 
            
            fechaInicioEnfermedad: normalizarFechaAInputDate(enf.fecha_inicio),
            escalaEDSS: enf.edss,
            
           
            estado: data.estado === "pendiente" ? "pendiente_validacion" : data.estado,
            nivelCriticidad: data.nivel_criticidad || fuenteDatos.nivel_criticidad || "medio",

            sintomasPrincipales: fuenteDatos.secciones_texto?.sintomas_principales || fuenteDatos.texto_original || "",
            antecedentes: fuenteDatos.secciones_texto?.antecedentes || "",
            agrupacionSindromica: fuenteDatos.secciones_texto?.agrupacion_sindromica || "",
            examenFisico: fuenteDatos.secciones_texto?.examen_fisico || "",
        
            tratamiento: fuenteDatos.secciones_texto?.comentario || "", 

            medicamentos: (fuenteDatos.tratamientos || []).map((t: any) => ({
              droga: t.molecula || t.droga || "",
              dosis: t.dosis || "",
              frecuencia: t.frecuencia || "",
              estado: "Activo"
            })),

            estudiosComplementarios: {
              puncionLumbar: fuenteDatos.complementarios?.puncion_lumbar?.realizada || false,
              examenLCR: false,
              texto: fuenteDatos.complementarios?.rmn ? JSON.stringify(fuenteDatos.complementarios.rmn) : ""
            }
          })

          setEstaCargando(false)
          return 
        }
      } catch (error) {
        console.warn("Backend error, local fallback...", error)
      }

      const hist = obtenerHistoriaClinicaPorId(historiaId)
      if (hist) {
        setFormData({
          ...hist,
          medicamentos: hist.medicamentos || [],
          estudiosComplementarios: hist.estudiosComplementarios || { puncionLumbar: false, examenLCR: false, texto: "" },
          codigoDiagnostico: hist.codigoDiagnostico || "",
          formaEvolutiva: hist.formaEvolutiva || "",
          nivelCriticidad: hist.nivelCriticidad || "medio"
        });

        const pac = obtenerPacientePorId(hist.pacienteId)
        const dniLocalLimpio = (pac?.dni || "").replace(/\D/g, "")
        setDniPersistido(dniLocalLimpio.length >= 6 ? dniLocalLimpio : "")
        setPaciente(pac || null)
      }
      
      setEstaCargando(false)
    }

    cargarDatos()
  }, [historiaId])

  // Verificación en vivo de existencia de DNI cuando la historia aún no tiene DNI persistido
  useEffect(() => {
    if (dniPersistido) {
      setPacienteExistenteDni(null)
      setVerificandoDni(false)
      return
    }
    const dniLimpio = normalizarDni(paciente?.dni)
    if (dniLimpio.length < 6) {
      setPacienteExistenteDni(null)
      setVerificandoDni(false)
      return
    }

    let cancelado = false
    setVerificandoDni(true)
    const timer = setTimeout(async () => {
      try {
        const encontrado = await getPaciente(dniLimpio)
        if (!cancelado) {
          setPacienteExistenteDni(encontrado)
        }
      } finally {
        if (!cancelado) setVerificandoDni(false)
      }
    }, 350)

    return () => {
      cancelado = true
      clearTimeout(timer)
    }
  }, [paciente?.dni, dniPersistido])

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    const { id, value } = e.target
    setFormData((prev) => ({ ...prev, [id]: value }))
  }

  const handleSelectChange = (id: string, value: string) => {
    if (id === "escalaEDSS" && value === "na") {
      setFormData((prev) => ({ ...prev, escalaEDSS: undefined }))
      return
    }
    const valorNumerico = ["escalaEDSS"]
    if (valorNumerico.includes(id)) {
      setFormData((prev) => ({ ...prev, [id]: Number(value) }))
    } else {
      setFormData((prev) => ({ ...prev, [id]: value }))
    }
  }

  const handleMedicamentoChange = (index: number, field: keyof Medicamento, value: string) => {
    setFormData(prev => {
      if (!prev || !prev.medicamentos) return prev;
      const nuevosMedicamentos = [...prev.medicamentos];
      nuevosMedicamentos[index] = { ...nuevosMedicamentos[index], [field]: value };
      return { ...prev, medicamentos: nuevosMedicamentos };
    });
  };

  const addMedicamento = () => {
    setFormData(prev => ({
      ...prev,
      medicamentos: [...(prev?.medicamentos || []), { droga: "", dosis: "", estado: "Activo" }]
    }));
  };

  const removeMedicamento = (index: number) => {
    setFormData(prev => ({
      ...prev,
      medicamentos: prev?.medicamentos?.filter((_, i) => i !== index) || []
    }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!historiaId) return;

    // 1. Validaciones de campos obligatorios, fechas y formato de DNI
    const dxLimpio = (formData.diagnostico || "").trim()
    if (!dxLimpio) {
      toast({
        title: "Diagnóstico requerido",
        description: "Ingresá un diagnóstico principal válido (no puede estar vacío).",
        variant: "destructive",
      })
      return
    }

    const errFecha = validarFechaIso(formData.fecha, "Fecha de Consulta", { obligatoria: true })
    if (errFecha) {
      toast({ title: "Fecha inválida", description: errFecha, variant: "destructive" })
      return
    }

    const errInicio = validarFechaIso(formData.fechaInicioEnfermedad, "Fecha Inicio Síntomas", { obligatoria: false })
    if (errInicio) {
      toast({ title: "Fecha inválida", description: errInicio, variant: "destructive" })
      return
    }

    const errCoherencia = validarCoherenciaFechasClinicas({
      fechaNacimiento: paciente?.fechaNacimiento,
      fechaInicio: formData.fechaInicioEnfermedad,
      fechaConsulta: formData.fecha,
    })
    if (errCoherencia) {
      toast({ title: "Inconsistencia de fechas", description: errCoherencia, variant: "destructive" })
      return
    }

    if (!dniPersistido && (paciente?.dni || "").trim() !== "") {
      const errDni = validarDni(paciente?.dni, false)
      if (errDni) {
        toast({ title: "DNI incompleto o inválido", description: errDni, variant: "destructive" })
        return
      }
    }

    const dniLimpio = normalizarDni(paciente?.dni)
    const nombreHistoriaActual = paciente
      ? (paciente.apellido && paciente.nombre
          ? `${paciente.apellido}, ${paciente.nombre}`
          : (paciente.apellido || paciente.nombre || ""))
      : ""

    let forzarVinculacionDni = false
    let nombreFinalPayload = nombreHistoriaActual

    // Comprobar si el DNI ingresado ya pertenece a un paciente existente en el servidor
    if (!dniPersistido && dniLimpio.length >= 6) {
      const existente = await getPaciente(dniLimpio)
      if (existente) {
        const nombreExistenteVisible = formatNombre(existente.nombre, existente.dni)
        const nombreHistoriaVisible = formatNombre(paciente?.nombre, undefined, paciente?.apellido)
        const dniVisible = formatDni(dniLimpio)
        const compatible = nombresSonCompatibles(existente.nombre, nombreHistoriaActual)

        if (!compatible) {
          const confirmarConflicto = await dialog.confirm({
            title: "Conflicto de DNI detectado",
            description:
              `El DNI ${dniVisible} ya pertenece a otro paciente registrado (${nombreExistenteVisible}), ` +
              `mientras que esta historia figura a nombre de ${nombreHistoriaVisible}.\n\n` +
              `Si hubo un error al escribir el DNI, cancelá y corregilo.\n` +
              `¿Seguro que deseás vincular esta historia clínica a ${nombreExistenteVisible}?`,
            confirmLabel: "Vincular igualmente",
            cancelLabel: "Corregir DNI",
            variant: "destructive",
          })
          if (!confirmarConflicto) return
          forzarVinculacionDni = true
          nombreFinalPayload = existente.nombre || nombreHistoriaActual
        } else {
          const confirmarVinculo = await dialog.confirm({
            title: "Paciente existente encontrado",
            description:
              `Ya existe una ficha registrada con el DNI ${dniVisible} (${nombreExistenteVisible}).\n\n` +
              `¿Deseás vincular esta historia clínica a esa ficha?`,
            confirmLabel: "Vincular historia",
            cancelLabel: "Cancelar",
          })
          if (!confirmarVinculo) return
          forzarVinculacionDni = true
          nombreFinalPayload = existente.nombre || nombreHistoriaActual
        }
      }
    }

    setEstaGuardando(true)

    // Preservar todos los bloques originales (RMN, BOC, laboratorios, evolución, diferenciales, estado de DMT)
    const orig = datosFuenteOriginales && typeof datosFuenteOriginales === "object" ? datosFuenteOriginales : {}
    const origPaciente = orig.paciente && typeof orig.paciente === "object" ? orig.paciente : {}
    const origEnfermedad = orig.enfermedad && typeof orig.enfermedad === "object" ? orig.enfermedad : {}
    const origConsulta = orig.consulta && typeof orig.consulta === "object" ? orig.consulta : {}
    const origTexto = orig.secciones_texto && typeof orig.secciones_texto === "object" ? orig.secciones_texto : {}
    const origCompl = orig.complementarios && typeof orig.complementarios === "object" ? orig.complementarios : {}
    const origPl = origCompl.puncion_lumbar && typeof origCompl.puncion_lumbar === "object" ? origCompl.puncion_lumbar : {}

    const medicamentosLimpios = (formData.medicamentos || [])
      .filter((m) => (m.droga || m.molecula || "").trim() !== "")
      .map((m) => ({
        ...m,
        droga: (m.droga || m.molecula || "").trim(),
        molecula: (m.molecula || m.droga || "").trim(),
        dosis: (m.dosis || "").trim(),
        frecuencia: (m.frecuencia || "").trim(),
        estado: m.estado || "Activo",
      }))

    const payloadBackend = {
      ...orig,
      estado: formData.estado, 
      nivel_criticidad: formData.nivelCriticidad,
      forzar_vinculacion_dni: forzarVinculacionDni,
      
      paciente: {
        ...origPaciente,
        nombre: nombreFinalPayload,
        dni: dniLimpio || paciente?.dni || null,
        sexo: paciente?.sexo || origPaciente.sexo || null,
        obra_social: paciente?.obraSocial || origPaciente.obra_social || null,
        nro_afiliado: paciente?.numeroAfiliado || origPaciente.nro_afiliado || null,
        fecha_nacimiento: paciente?.fechaNacimiento || origPaciente.fecha_nacimiento || null,
      },
      enfermedad: {
        ...origEnfermedad,
        diagnostico: dxLimpio,
        codigo: (formData.codigoDiagnostico || "").trim() || null,
        forma: (formData.formaEvolutiva || "").trim() || null,
        fecha_inicio: formData.fechaInicioEnfermedad || null,
        edss: formData.escalaEDSS ?? null,
      },
      consulta: {
        ...origConsulta,
        fecha: formData.fecha,
      },
      secciones_texto: {
        ...origTexto,
        sintomas_principales: formData.sintomasPrincipales || "",
        antecedentes: formData.antecedentes || "",
        agrupacion_sindromica: formData.agrupacionSindromica || "",
        examen_fisico: formData.examenFisico || "",
        comentario: formData.tratamiento || "",
      },
      tratamientos: medicamentosLimpios,
      complementarios: {
        ...origCompl,
        puncion_lumbar: {
          ...origPl,
          realizada: Boolean(formData.estudiosComplementarios?.puncionLumbar ?? origPl.realizada),
        },
      },
    };

    try {
      const res = await fetch(`${BASE_URL}/historias/${historiaId}/validacion`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payloadBackend),
      });

      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}))
        if (res.status === 409) {
          toast({
            title: "Conflicto de DNI",
            description: errBody?.detail || "El DNI ingresado ya pertenece a otro paciente.",
            variant: "destructive",
          })
          setEstaGuardando(false)
          return
        }
        throw new Error(errBody?.detail || "Error al guardar en el servidor")
      }

      const historiasLocales = obtenerHistoriasClinicas();
      const index = historiasLocales.findIndex(h => h.id === historiaId);
      const historiaA_Guardar = { ...formData, id: historiaId } as HistoriaClinica;

      if (index >= 0) {
        historiasLocales[index] = historiaA_Guardar;
      } else {
        historiasLocales.push(historiaA_Guardar);
      }
      guardarHistoriasClinicas(historiasLocales);

      toast({
        title: "Guardado Exitoso",
        description: "La historia clínica ha sido validada en el servidor.",
      })
      
      setTimeout(() => {
        router.push(`/historias/detalle?id=${historiaId}`)
      }, 500)

    } catch (error) {
      console.error(error)
      toast({
        title: "Error de Conexión",
        description: "Se guardó una copia localmente, pero falló el servidor.",
        variant: "destructive"
      })
      
      const historiasLocales = obtenerHistoriasClinicas();
      const index = historiasLocales.findIndex(h => h.id === historiaId);
      const historiaA_Guardar = { ...formData, id: historiaId } as HistoriaClinica;
      if (index >= 0) historiasLocales[index] = historiaA_Guardar;
      else historiasLocales.push(historiaA_Guardar);
      guardarHistoriasClinicas(historiasLocales);
      
      setEstaGuardando(false)
    }
  }


  if (privacyMode) {
    return (
      <MedicalLayout currentPage="historias">
        <div className="flex flex-col items-center justify-center min-h-[420px]">
          <Card className="max-w-md w-full border-emerald-200 shadow-sm">
            <CardHeader className="text-center space-y-2">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
                <Lock className="h-6 w-6" />
              </div>
              <CardTitle>Edición bloqueada en Modo Privacidad</CardTitle>
              <CardDescription>
                La edición de historias clínicas está deshabilitada mientras el Modo Privacidad está activo para no exponer textos ni datos personales sin anonimizar.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => router.push(historiaId ? `/historias/detalle?id=${historiaId}` : "/historias")}
              >
                <ArrowLeft className="mr-2 h-4 w-4" /> Volver a la historia
              </Button>
              <Button
                type="button"
                className="bg-emerald-700 hover:bg-emerald-800 text-white"
                onClick={() => setPrivacyMode(false)}
              >
                Desactivar Modo Privacidad
              </Button>
            </CardContent>
          </Card>
        </div>
      </MedicalLayout>
    )
  }

  if (estaCargando) {
    return (
      <MedicalLayout currentPage="historias">
        <div className="flex items-center justify-center min-h-[400px]">
          <RefreshCw className="h-8 w-8 animate-spin text-muted-foreground" />
          <p className="ml-2">Cargando historia...</p>
        </div>
      </MedicalLayout>
    )
  }

  if (!formData.id || !paciente) {
    return (
      <MedicalLayout currentPage="historias">
        <div className="flex items-center justify-center min-h-[400px]">
          <Card>
            <CardHeader><CardTitle>Historia no encontrada</CardTitle></CardHeader>
            <CardContent>
              <Button asChild>
                <a href="/historias"><ArrowLeft className="mr-2 h-4 w-4" />Volver</a>
              </Button>
            </CardContent>
          </Card>
        </div>
      </MedicalLayout>
    )
  }

  return (
    <MedicalLayout currentPage="historias">
      <form onSubmit={handleSubmit}>
        <div className="space-y-6">
          
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="sm" asChild>
              <a href={`/historias/detalle?id=${historiaId}`}><ArrowLeft className="h-4 w-4" /></a>
            </Button>
            <div>
              <h1 className="text-2xl font-bold">Editar Historia Clínica</h1>
              <p className="text-muted-foreground">
                Paciente: {formatNombre(paciente.nombre, paciente.dni, paciente.apellido)}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            
            <div className="lg:col-span-2 space-y-6">
              
              <Card>
                <CardHeader className="flex flex-row items-center justify-between gap-2 space-y-0">
                  <CardTitle className="flex items-center gap-2"><User className="h-5 w-5" />Datos Generales</CardTitle>
                  {dniPersistido ? (
                    <Button variant="outline" size="sm" type="button" asChild>
                      <a href={`/pacientes/editar?id=${encodeURIComponent(dniPersistido)}`}>
                        <Edit className="mr-2 h-4 w-4" /> Editar datos del paciente
                      </a>
                    </Button>
                  ) : (
                    <Button variant="outline" size="sm" type="button" asChild>
                      <a href="/pacientes/nuevo">
                        <Plus className="mr-2 h-4 w-4" /> Crear ficha de paciente
                      </a>
                    </Button>
                  )}
                </CardHeader>
                <CardContent className="grid grid-cols-1 sm:grid-cols-2 gap-6">
                  <div className="space-y-2">
                    <Label htmlFor="fecha">Fecha de Consulta / Emisión *</Label>
                    <Input id="fecha" type="date" min="1900-01-01" max={getHoyIso()} value={formData.fecha || ""} onChange={handleChange} required />
                  </div>
                  <div className="space-y-2 rounded-md border bg-muted/30 px-3 py-2 text-sm">
                    <p className="font-medium text-foreground">
                      {formatNombre(paciente.nombre, paciente.dni, paciente.apellido)}
                    </p>
                    {dniPersistido ? (
                      <p className="text-xs text-muted-foreground font-mono">
                        DNI: <span className={privacyMode ? blurClass : ""}>{formatDni(paciente.dni)}</span> {paciente.obraSocial ? `· ${paciente.obraSocial}` : ""}
                      </p>
                    ) : (
                      <div className="pt-1 space-y-1.5">
                        <Label htmlFor="pac_dni_link" className="text-xs text-amber-800">
                          Sin DNI asignado (ingresalo y guardá los cambios para vincular la ficha)
                        </Label>
                        <Input
                          id="pac_dni_link"
                          inputMode="numeric"
                          maxLength={10}
                          className="h-8 bg-white font-mono text-xs"
                          value={paciente.dni || ""}
                          onChange={(e) => {
                            const soloDigitos = e.target.value.replace(/[^\d.]/g, "")
                            setPaciente((prev) => (prev ? { ...prev, dni: soloDigitos } : prev))
                          }}
                          placeholder="Ej: 30123456"
                        />
                        <p className="text-[11px] text-muted-foreground">
                          Al pulsar <strong>Guardar Cambios</strong> se crea o vincula automáticamente el paciente con este DNI.
                        </p>
                        {verificandoDni && (
                          <p className="text-[11px] text-slate-500 italic">Comprobando DNI...</p>
                        )}
                        {!verificandoDni && pacienteExistenteDni && (() => {
                          const nombreActual = paciente.apellido && paciente.nombre
                            ? `${paciente.apellido}, ${paciente.nombre}`
                            : (paciente.apellido || paciente.nombre || "")
                          const compatible = nombresSonCompatibles(pacienteExistenteDni.nombre, nombreActual)
                          const nombreExVisible = formatNombre(pacienteExistenteDni.nombre, pacienteExistenteDni.dni)
                          if (!compatible) {
                            return (
                              <div className="flex items-start gap-1.5 rounded border border-red-200 bg-red-50 p-2 text-xs text-red-800">
                                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-600" />
                                <span>
                                  <strong>DNI ya registrado:</strong> pertenece a <strong>{nombreExVisible}</strong>. Verificá que no haya un error de tipeo.
                                </span>
                              </div>
                            )
                          }
                          return (
                            <div className="flex items-start gap-1.5 rounded border border-blue-200 bg-blue-50 p-2 text-xs text-blue-800">
                              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-600" />
                              <span>
                                Coincide con la ficha existente de <strong>{nombreExVisible}</strong>. Al guardar se vinculará esta historia.
                              </span>
                            </div>
                          )
                        })()}
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2"><ClipboardList className="h-5 w-5" />Cuadro Clínico</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="sintomasPrincipales">Síntomas Principales / Enfermedad Actual</Label>
                    <Textarea id="sintomasPrincipales" rows={5} value={formData.sintomasPrincipales || ""} onChange={handleChange} />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="antecedentes" className="flex items-center gap-2"><History className="w-3 h-3" /> Antecedentes</Label>
                    <Textarea id="antecedentes" rows={2} value={formData.antecedentes || ""} onChange={handleChange} />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="agrupacionSindromica" className="flex items-center gap-2"><Activity className="w-3 h-3" /> Agrupación Sindrómica</Label>
                    <Textarea id="agrupacionSindromica" rows={2} value={formData.agrupacionSindromica || ""} onChange={handleChange} />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="examenFisico">Examen Físico</Label>
                    <Textarea id="examenFisico" rows={3} value={formData.examenFisico || ""} onChange={handleChange} />
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2"><Brain className="h-5 w-5" />Diagnóstico</CardTitle>
                </CardHeader>
                <CardContent className="grid grid-cols-1 sm:grid-cols-2 gap-6">
                  <div className="space-y-2">
                    <Label htmlFor="diagnostico">Diagnóstico Principal *</Label>
                    <Input id="diagnostico" value={formData.diagnostico || ""} onChange={handleChange} required />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="codigoDiagnostico">Código (CIE-10)</Label>
                    <Input id="codigoDiagnostico" value={formData.codigoDiagnostico || ""} onChange={handleChange} />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="formaEvolutiva">Forma Evolutiva</Label>
                    <Input id="formaEvolutiva" value={formData.formaEvolutiva || ""} onChange={handleChange} />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="patologia">Categoría</Label>
                    <Input id="patologia" value={formData.patologia || ""} onChange={handleChange} />
                  </div>
                </CardContent>
              </Card>
              
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2"><TrendingUp className="h-5 w-5" />Índices Clave</CardTitle>
                </CardHeader>
                <CardContent className="grid grid-cols-1 sm:grid-cols-2 gap-6">
                  <div className="space-y-2">
                    <Label htmlFor="fechaInicioEnfermedad">Fecha Inicio Síntomas</Label>
                    <Input id="fechaInicioEnfermedad" type="date" min="1900-01-01" max={getHoyIso()} value={formData.fechaInicioEnfermedad || ""} onChange={handleChange} />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="escalaEDSS">Grado Discapacidad (EDSS)</Label>
                    <Select value={formData.escalaEDSS !== undefined ? String(formData.escalaEDSS) : "na"} onValueChange={(v) => handleSelectChange("escalaEDSS", v)}>
                      <SelectTrigger><SelectValue placeholder="N/A" /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="na">N/A</SelectItem>
                        {opcionesEDSS.map(op => (
                          <SelectItem key={op.valor} value={String(op.valor)}>{op.etiqueta}</SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2"><Pill className="h-5 w-5" />Plan Terapéutico</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="tratamiento">Comentario / Justificación Médica</Label>
                    <Textarea id="tratamiento" rows={4} value={formData.tratamiento || ""} onChange={handleChange} />
                  </div>
                  
                  <div className="space-y-4">
                    <Label>Medicación Solicitada</Label>
                    <div className="space-y-3">
                      {formData.medicamentos?.map((med, index) => (
                        <div key={index} className="flex items-center gap-2">
                          <Input placeholder="Droga" value={med.droga} onChange={(e) => handleMedicamentoChange(index, 'droga', e.target.value)} className="flex-1" required />
                          <Input placeholder="Dosis" value={med.dosis || ""} onChange={(e) => handleMedicamentoChange(index, 'dosis', e.target.value)} className="w-1/3" />
                          <Button type="button" variant="ghost" size="icon" onClick={() => removeMedicamento(index)}>
                            <Trash className="h-4 w-4 text-destructive" />
                          </Button>
                        </div>
                      ))}
                    </div>
                    <Button type="button" variant="outline" size="sm" onClick={addMedicamento} className="mt-2">
                      <Plus className="mr-2 h-4 w-4" /> Añadir Medicamento
                    </Button>
                  </div>
                </CardContent>
              </Card>
            </div>

            <div className="space-y-6">
              <Card className="sticky top-24">
                <CardHeader>
                    <CardTitle className="flex items-center gap-2"><Stethoscope className="h-5 w-5" />Datos de la Consulta</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="estado">Estado</Label>
                    <Select value={formData.estado} onValueChange={(v) => handleSelectChange("estado", v)}>
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="pendiente_validacion">Pendiente</SelectItem>
                        <SelectItem value="validada">Validada</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <Button type="submit" className="w-full" disabled={estaGuardando}>
                    <Save className="mr-2 h-4 w-4" />
                    {estaGuardando ? "Guardando..." : "Guardar Cambios"}
                  </Button>
                </CardContent>
              </Card>
            </div>

          </div>
        </div>
      </form>
    </MedicalLayout>
  )
}

export default function PaginaEditarHistoriaSuspenseWrapper() {
  return (
    <Suspense fallback={<MedicalLayout currentPage="historias"><div className="flex items-center justify-center min-h-[400px]"><RefreshCw className="h-8 w-8 animate-spin" /></div></MedicalLayout>}>
      <PaginaEditarHistoria />
    </Suspense>
  )
}