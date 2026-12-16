// frontend/medical-system/app/pacientes/nuevo/page.tsx

"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation" 
import { MedicalLayout } from "@/components/medical-layout"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { ArrowLeft, Save, RefreshCw, AlertTriangle } from "lucide-react"
import { createPaciente, getPaciente, normalizarDni, type PacienteBackend } from "@/lib/api-pacientes"
import { OBRAS_SOCIALES_CATALOGO } from "@/lib/obras-sociales"
import { useToast } from "@/components/ui/use-toast"
import { usePrivacy } from "@/components/privacy-provider"
import { getHoyIso, validarDni, validarFechaIso } from "@/lib/validaciones"

export default function PaginaNuevoPaciente() {
  const router = useRouter()
  const { toast } = useToast()
  const { formatNombre } = usePrivacy()
  const [estaGuardando, setEstaGuardando] = useState(false)
  const [pacienteDuplicado, setPacienteDuplicado] = useState<PacienteBackend | null>(null)
  const [verificandoDni, setVerificandoDni] = useState(false)
  
  const [obraSocialSelect, setObraSocialSelect] = useState("")
  const [formData, setFormData] = useState({
    nombre: "",
    apellido: "",
    dni: "",
    fecha_nacimiento: "",
    sexo: "",
    obra_social: "",
    nro_afiliado: "",
    observaciones: "",
  })

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    const { id, value } = e.target
    setFormData((prev) => ({ ...prev, [id]: value }))
  }

  const handleSelectChange = (value: string) => {
    setObraSocialSelect(value)
    setFormData((prev) => ({ ...prev, obra_social: value === "__otra__" ? "" : value }))
  }

  useEffect(() => {
    const dniLimpio = normalizarDni(formData.dni)
    if (dniLimpio.length < 6) {
      setPacienteDuplicado(null)
      setVerificandoDni(false)
      return
    }
    let cancelado = false
    setVerificandoDni(true)
    const timer = setTimeout(async () => {
      try {
        const existente = await getPaciente(dniLimpio)
        if (!cancelado) setPacienteDuplicado(existente)
      } finally {
        if (!cancelado) setVerificandoDni(false)
      }
    }, 350)
    return () => {
      cancelado = true
      clearTimeout(timer)
    }
  }, [formData.dni])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()

    const nombreLimpio = formData.nombre.trim()
    const apellidoLimpio = formData.apellido.trim()
    const osLimpia = formData.obra_social.trim()
    
    if (!nombreLimpio || !apellidoLimpio || !formData.dni.trim() || !formData.fecha_nacimiento || !osLimpia) {
      toast({
        title: "Campos incompletos",
        description: "Por favor, complete todos los campos obligatorios (*).",
        variant: "destructive",
      })
      return
    }

    const errDni = validarDni(formData.dni, true)
    if (errDni) {
      toast({
        title: "DNI inválido",
        description: errDni,
        variant: "destructive",
      })
      return
    }

    const errFechaNac = validarFechaIso(formData.fecha_nacimiento, "Fecha de Nacimiento", { obligatoria: true })
    if (errFechaNac) {
      toast({
        title: "Fecha de nacimiento inválida",
        description: errFechaNac,
        variant: "destructive",
      })
      return
    }

    const dniLimpio = normalizarDni(formData.dni)

    setEstaGuardando(true)

    const existente = await getPaciente(dniLimpio)
    if (existente) {
      setPacienteDuplicado(existente)
      toast({
        title: "DNI ya registrado",
        description: `Ya existe un paciente con este DNI (${formatNombre(existente.nombre, existente.dni)}). No se puede crear un duplicado.`,
        variant: "destructive",
      })
      setEstaGuardando(false)
      return
    }

    const payload = {
      nombre: `${apellidoLimpio}, ${nombreLimpio}`, 
      dni: dniLimpio,
      fecha_nacimiento: formData.fecha_nacimiento,
      sexo: (formData.sexo === "F" || formData.sexo === "M") ? (formData.sexo as "F" | "M") : null,
      obra_social: osLimpia,
      nro_afiliado: formData.nro_afiliado.trim(),
      observaciones: formData.observaciones.trim()
    }

    const exito = await createPaciente(payload)
    
    if (exito) {
      toast({ title: "Paciente registrado", description: "La ficha del paciente se creó con éxito." })
      router.push(`/pacientes/detalle?id=${dniLimpio}`) 
    } else {
      toast({ title: "Error al guardar", description: "No se pudo guardar el paciente (verificá si el DNI ya existe).", variant: "destructive" })
      setEstaGuardando(false)
    }
  }

  return (
    <MedicalLayout currentPage="pacientes">
      <form onSubmit={handleSubmit}>
        <div className="space-y-6 max-w-5xl mx-auto">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="sm" onClick={() => router.push("/pacientes")} type="button">
              <ArrowLeft className="h-4 w-4" />
            </Button>
            <h1 className="text-2xl font-bold">Registrar Nuevo Paciente</h1>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="lg:col-span-2 space-y-6">
              <Card>
                <CardHeader><CardTitle>Información Personal</CardTitle></CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <Label htmlFor="nombre">Nombre *</Label>
                      <Input id="nombre" value={formData.nombre} onChange={handleChange} required />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="apellido">Apellido *</Label>
                      <Input id="apellido" value={formData.apellido} onChange={handleChange} required />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <Label htmlFor="dni">DNI *</Label>
                      <Input id="dni" inputMode="numeric" placeholder="Ej: 29371624" value={formData.dni} onChange={handleChange} required />
                      {verificandoDni && (
                        <p className="text-[11px] text-muted-foreground italic">Verificando DNI...</p>
                      )}
                      {!verificandoDni && pacienteDuplicado && (
                        <div className="flex items-start gap-1.5 rounded border border-red-200 bg-red-50 p-2 text-xs text-red-800">
                          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-600" />
                          <div className="space-y-1">
                            <p>
                              Ya existe un paciente registrado con este DNI: <strong>{formatNombre(pacienteDuplicado.nombre, pacienteDuplicado.dni)}</strong>.
                            </p>
                            <button
                              type="button"
                              onClick={() => router.push(`/pacientes/detalle?id=${pacienteDuplicado.id}`)}
                              className="font-semibold underline underline-offset-2 hover:text-red-950 cursor-pointer"
                            >
                              Ver ficha existente
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="fecha_nacimiento">Fecha de Nacimiento *</Label>
                      <Input id="fecha_nacimiento" type="date" min="1900-01-01" max={getHoyIso()} value={formData.fecha_nacimiento} onChange={handleChange} required />
                    </div>
                  </div>
                  <div className="space-y-2">
                    <Label>Género (opcional — si se deja vacío se infiere por nombre)</Label>
                    <Select
                      value={formData.sexo || "__auto__"}
                      onValueChange={(val) => setFormData((prev) => ({ ...prev, sexo: val === "__auto__" ? "" : val }))}
                    >
                      <SelectTrigger><SelectValue placeholder="Inferir automáticamente" /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="__auto__">Inferir automáticamente por nombre</SelectItem>
                        <SelectItem value="F">Femenino</SelectItem>
                        <SelectItem value="M">Masculino</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader><CardTitle>Cobertura Médica</CardTitle></CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <Label>Obra Social *</Label>
                      <Select value={obraSocialSelect} onValueChange={handleSelectChange}>
                        <SelectTrigger><SelectValue placeholder="Seleccione..." /></SelectTrigger>
                        <SelectContent>
                          {OBRAS_SOCIALES_CATALOGO.map(os => (
                            <SelectItem key={os} value={os}>{os}</SelectItem>
                          ))}
                          <SelectItem value="__otra__">Otra (ingresar manualmente)</SelectItem>
                        </SelectContent>
                      </Select>
                      {obraSocialSelect === "__otra__" && (
                        <Input
                          id="obra_social"
                          placeholder="Escriba el nombre de la obra social..."
                          value={formData.obra_social}
                          onChange={handleChange}
                          required
                        />
                      )}
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="nro_afiliado">Nro Afiliado</Label>
                      <Input id="nro_afiliado" value={formData.nro_afiliado} onChange={handleChange} />
                    </div>
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="observaciones">Observaciones</Label>
                    <Textarea id="observaciones" rows={4} value={formData.observaciones} onChange={handleChange} />
                  </div>
                </CardContent>
              </Card>
            </div>

            <div>
              <Card className="sticky top-24">
                <CardHeader><CardTitle>Acciones</CardTitle></CardHeader>
                <CardContent className="space-y-4">
                  <Button type="submit" className="w-full" disabled={estaGuardando}>
                    {estaGuardando ? <RefreshCw className="mr-2 h-4 w-4 animate-spin" /> : <Save className="mr-2 h-4 w-4" />}
                    Guardar Paciente
                  </Button>
                  <Button variant="outline" className="w-full" onClick={() => router.push("/pacientes")} type="button">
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