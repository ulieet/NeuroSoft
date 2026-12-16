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
import { ArrowLeft, Save, RefreshCw, AlertCircle, Lock } from "lucide-react"

import { 
  getPaciente, 
  getPacientes,
  updatePaciente, 
  fusionarPacientes,
  normalizarDni,
  type PacienteBackend 
} from "@/lib/api-pacientes"
import { OBRAS_SOCIALES_CATALOGO, normalizarObraSocial } from "@/lib/obras-sociales"
import { useAppDialog } from "@/components/app-dialog-provider"
import { useToast } from "@/components/ui/use-toast"
import { usePrivacy } from "@/components/privacy-provider"
import { getHoyIso, normalizarFechaAInputDate, validarFechaIso } from "@/lib/validaciones"

function normalizarTokensNombre(nombre?: string | null): string {
  if (!nombre) return ""
  return nombre
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z\s]/g, " ")
    .split(/\s+/)
    .filter((t) => t.length >= 2)
    .sort()
    .join(" ")
}

function PaginaEditarPaciente() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const dialog = useAppDialog()
  const { toast } = useToast()
  const { privacyMode, setPrivacyMode, formatDni, blurClass } = usePrivacy()
  
  const patientId = searchParams.get("id")

  const [formData, setFormData] = useState<Partial<PacienteBackend> | null>(null)
  const [obraSocialSelect, setObraSocialSelect] = useState<string>("")
  const [estaCargando, setEstaCargando] = useState(true)
  const [estaGuardando, setEstaGuardando] = useState(false)

  useEffect(() => {
    if (patientId) {
      cargarDatos()
    }
  }, [patientId])

  const cargarDatos = async () => {
    setEstaCargando(true)
    try {
      const data = await getPaciente(patientId!)
      if (data) {
        setFormData({
          ...data,
          fecha_nacimiento: normalizarFechaAInputDate(data.fecha_nacimiento) || data.fecha_nacimiento || "",
        })
        const osNorm = normalizarObraSocial(data.obra_social) || ""
        if (!osNorm) {
          setObraSocialSelect("")
        } else if (OBRAS_SOCIALES_CATALOGO.includes(osNorm as any)) {
          setObraSocialSelect(osNorm)
        } else {
          setObraSocialSelect("__otra__")
        }
      }
    } catch (error) {
      console.error("Error al cargar paciente:", error)
    } finally {
      setEstaCargando(false)
    }
  }

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    const { id, value } = e.target
    setFormData((prev) => (prev ? { ...prev, [id]: value } : null))
  }

  const handleSelectChange = (id: string, value: string) => {
    setFormData((prev) => (prev ? { ...prev, [id]: value } : null))
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!formData || !patientId) return

    const nombreLimpio = (formData.nombre || "").trim()
    if (!nombreLimpio) {
      toast({
        title: "Nombre requerido",
        description: "El nombre del paciente no puede estar vacío.",
        variant: "destructive",
      })
      return
    }

    const fechaNacNorm = formData.fecha_nacimiento
      ? normalizarFechaAInputDate(formData.fecha_nacimiento)
      : ""
    if (formData.fecha_nacimiento && !fechaNacNorm) {
      toast({
        title: "Fecha de nacimiento inválida",
        description: "Ingresá una fecha de nacimiento válida.",
        variant: "destructive",
      })
      return
    }
    const errFechaNac = validarFechaIso(fechaNacNorm, "Fecha de Nacimiento", { obligatoria: false })
    if (errFechaNac) {
      toast({
        title: "Fecha de nacimiento inválida",
        description: errFechaNac,
        variant: "destructive",
      })
      return
    }

    const payloadLimpio: Partial<PacienteBackend> = {
      ...formData,
      nombre: nombreLimpio,
      fecha_nacimiento: fechaNacNorm || null,
      obra_social: (formData.obra_social || "").trim() || null,
      nro_afiliado: (formData.nro_afiliado || "").trim() || null,
      observaciones: (formData.observaciones || "").trim(),
    }
    
    setEstaGuardando(true)
    try {
      const tokensNuevo = normalizarTokensNombre(formData.nombre)
      const dniActual = normalizarDni(patientId)
      if (tokensNuevo) {
        const todos = await getPacientes()
        const duplicado = todos.find(
          (p) =>
            normalizarDni(p.dni || p.id) !== dniActual &&
            normalizarTokensNombre(p.nombre) === tokensNuevo
        )
        if (duplicado) {
          const unir = await dialog.confirm({
            title: "Paciente duplicado detectado",
            description:
              `Ya existe otro paciente con el nombre "${duplicado.nombre}" (DNI ${duplicado.dni}).\n\n` +
              `¿Deseas unificar ambos pacientes y mover las historias clínicas a ${duplicado.nombre} (DNI ${duplicado.dni})?`,
            confirmLabel: "Unificar pacientes",
            cancelLabel: "No unificar",
          })
          if (unir) {
            const okMerge = await fusionarPacientes(patientId, duplicado.id)
            if (okMerge) {
              toast({
                title: "Pacientes unificados",
                description: `Las historias clínicas se movieron a ${duplicado.nombre}.`,
              })
              router.replace(`/pacientes/detalle?id=${duplicado.id}`)
              return
            } else {
              toast({
                title: "Error al unificar",
                description: "No se pudieron unificar los pacientes.",
                variant: "destructive",
              })
              return
            }
          }
          const guardarIgual = await dialog.confirm({
            title: "Mantener pacientes por separado",
            description: "¿Querés guardar los cambios igual manteniendo ambos pacientes por separado (homónimos con distinto DNI)?",
            confirmLabel: "Guardar igual",
            cancelLabel: "Volver a editar",
          })
          if (!guardarIgual) {
            return
          }
        }
      }

      const exito = await updatePaciente(patientId, payloadLimpio)
      
      if (exito) {
        toast({ title: "Paciente actualizado", description: "Los cambios se guardaron correctamente." })
        router.replace(`/pacientes/detalle?id=${patientId}`)
      } else {
        toast({
          title: "Error al guardar",
          description: "No se pudieron guardar los cambios en el servidor.",
          variant: "destructive",
        })
      }
    } catch (error) {
      console.error(error)
      toast({
        title: "Error crítico",
        description: "Ocurrió un error al modificar el paciente.",
        variant: "destructive",
      })
    } finally {
      setEstaGuardando(false)
    }
  }

  if (privacyMode) {
    return (
      <MedicalLayout currentPage="pacientes">
        <div className="flex flex-col items-center justify-center min-h-[420px]">
          <Card className="max-w-md w-full border-emerald-200 shadow-sm">
            <CardHeader className="text-center space-y-2">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
                <Lock className="h-6 w-6" />
              </div>
              <CardTitle>Edición bloqueada en Modo Privacidad</CardTitle>
              <CardDescription>
                Para evitar exponer datos personales reales en el formulario de edición, desactivá el Modo Privacidad primero.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => router.push(patientId ? `/pacientes/detalle?id=${patientId}` : "/pacientes")}
              >
                <ArrowLeft className="mr-2 h-4 w-4" /> Volver a la ficha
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
      <MedicalLayout currentPage="pacientes">
        <div className="flex flex-col items-center justify-center min-h-[400px] gap-2">
          <RefreshCw className="h-8 w-8 animate-spin text-primary" />
          <p className="text-muted-foreground">Cargando datos del servidor...</p>
        </div>
      </MedicalLayout>
    )
  }

  if (!formData) {
    return (
      <MedicalLayout currentPage="pacientes">
        <div className="flex flex-col items-center justify-center min-h-[400px] gap-4">
          <AlertCircle className="h-12 w-12 text-destructive" />
          <CardHeader>
            <CardTitle>Paciente no encontrado</CardTitle>
            <CardDescription>No existe un registro con el DNI: {patientId}</CardDescription>
          </CardHeader>
          <CardContent>
            <Button onClick={() => router.push("/pacientes")}>
              <ArrowLeft className="mr-2 h-4 w-4" /> Volver al listado
            </Button>
          </CardContent>
        </div>
      </MedicalLayout>
    )
  }

  return (
    <MedicalLayout currentPage="pacientes">
      <form onSubmit={handleSubmit}>
        <div className="space-y-6 max-w-5xl mx-auto">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="sm" onClick={() => router.push(patientId ? `/pacientes/detalle?id=${patientId}` : "/pacientes")} type="button">
              <ArrowLeft className="h-4 w-4" />
            </Button>
            <div>
              <h1 className="text-2xl font-bold">Editar Ficha de Paciente</h1>
              <p className="text-muted-foreground font-mono text-sm">
                DNI: <span className={privacyMode ? blurClass : ""}>{formatDni(formData.dni)}</span>
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="lg:col-span-2 space-y-6">
              <Card>
                <CardHeader>
                  <CardTitle>Información General</CardTitle>
                </CardHeader>
                <CardContent className="space-y-6">
                  <div className="space-y-2">
                    <Label htmlFor="nombre">Nombre Completo *</Label>
                    <Input id="nombre" value={formData.nombre || ""} onChange={handleChange} required />
                  </div>
                  
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <div className="space-y-2">
                      <Label htmlFor="fecha_nacimiento">Fecha de Nacimiento</Label>
                      <Input
                        id="fecha_nacimiento"
                        type="date"
                        min="1900-01-01"
                        max={getHoyIso()}
                        value={normalizarFechaAInputDate(formData.fecha_nacimiento)}
                        onChange={handleChange}
                      />
                    </div>
                    <div className="space-y-2">
                      <Label>Obra Social</Label>
                      <Select
                        value={obraSocialSelect || "__sin_os__"}
                        onValueChange={(val) => {
                          if (val === "__sin_os__") {
                            setObraSocialSelect("")
                            setFormData((prev) => (prev ? { ...prev, obra_social: "" } : null))
                          } else if (val === "__otra__") {
                            setObraSocialSelect("__otra__")
                            setFormData((prev) =>
                              prev && OBRAS_SOCIALES_CATALOGO.includes((prev.obra_social || "") as any)
                                ? { ...prev, obra_social: "" }
                                : prev
                            )
                          } else {
                            setObraSocialSelect(val)
                            setFormData((prev) => (prev ? { ...prev, obra_social: val } : null))
                          }
                        }}
                      >
                        <SelectTrigger>
                          <SelectValue placeholder="Seleccione obra social..." />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="__sin_os__">Sin obra social / Particular</SelectItem>
                          {OBRAS_SOCIALES_CATALOGO.map((os) => (
                            <SelectItem key={os} value={os}>{os}</SelectItem>
                          ))}
                          <SelectItem value="__otra__">Otra (ingresar manualmente)</SelectItem>
                        </SelectContent>
                      </Select>
                      {obraSocialSelect === "__otra__" && (
                        <Input
                          id="obra_social"
                          placeholder="Escriba el nombre de la obra social..."
                          value={formData.obra_social || ""}
                          onChange={handleChange}
                        />
                      )}
                    </div>
                  </div>

                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <div className="space-y-2">
                      <Label htmlFor="nro_afiliado">Número de Afiliado</Label>
                      <Input id="nro_afiliado" value={formData.nro_afiliado || ""} onChange={handleChange} />
                    </div>
                    <div className="space-y-2">
                      <Label>
                        Género
                        {formData.sexo && formData.sexo_origen === "presunto" && (
                          <span className="ml-2 text-xs font-normal text-muted-foreground">(presunto por nombre)</span>
                        )}
                      </Label>
                      <Select
                        value={formData.sexo || "__pendiente__"}
                        onValueChange={(val) =>
                          setFormData((prev) =>
                            prev
                              ? {
                                  ...prev,
                                  sexo: val === "__pendiente__" ? null : (val as "F" | "M"),
                                  sexo_origen: val === "__pendiente__" ? null : "confirmado",
                                }
                              : null
                          )
                        }
                      >
                        <SelectTrigger>
                          <SelectValue placeholder="Sin definir (pendiente)" />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="__pendiente__">Sin definir (pendiente)</SelectItem>
                          <SelectItem value="F">Femenino</SelectItem>
                          <SelectItem value="M">Masculino</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="observaciones">Observaciones Internas</Label>
                    <Textarea 
                      id="observaciones" 
                      rows={5} 
                      value={formData.observaciones || ""} 
                      onChange={handleChange} 
                      placeholder="Notas sobre el paciente, antecedentes relevantes, etc."
                    />
                  </div>
                </CardContent>
              </Card>
            </div>

            <div className="space-y-6">
              <Card className="sticky top-24">
                <CardHeader>
                  <CardTitle>Guardar Cambios</CardTitle>
                  <CardDescription>La actualización afectará a todas las historias clínicas relacionadas.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <Button type="submit" className="w-full" disabled={estaGuardando}>
                    {estaGuardando ? (
                      <RefreshCw className="mr-2 h-4 w-4 animate-spin" />
                    ) : (
                      <Save className="mr-2 h-4 w-4" />
                    )}
                    Actualizar Servidor
                  </Button>
                  <Button variant="outline" className="w-full" onClick={() => router.push(patientId ? `/pacientes/detalle?id=${patientId}` : "/pacientes")} type="button">
                    Cancelar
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

export default function PaginaEditarPacienteSuspense() {
  return (
    <Suspense fallback={<div className="p-20 text-center">Cargando...</div>}>
      <PaginaEditarPaciente />
    </Suspense>
  )
}