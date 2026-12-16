"use client"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { AlertTriangle, ArrowRight } from "lucide-react"
import { usePrivacy } from "@/components/privacy-provider"

export type AlertaClinica = {
  dni: string
  nombre: string
  motivos: string[]
  ultimo_edss: number | null
  ultima_consulta: string | null
  switches_dmt: number
}

export function DashboardAlertasCard({ alertas }: { alertas: AlertaClinica[] }) {
  const { privacyMode, formatNombre, formatDni, blurClass } = usePrivacy()

  if (alertas.length === 0) return null

  return (
    <Card className="border-l-4 border-l-amber-500 shadow-sm">
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
        <div>
          <CardTitle className="text-lg flex items-center gap-2 text-slate-800">
            <AlertTriangle className="h-5 w-5 text-amber-600" />
            Pacientes con Alertas Clínicas Recientes ({alertas.length})
          </CardTitle>
          <CardDescription>
            Señales de actividad en RMN reciente, progresión EDSS, brotes o múltiples cambios de DMT.
          </CardDescription>
        </div>
        <Button variant="outline" size="sm" asChild>
          <a href="/analisis">Ver todos</a>
        </Button>
      </CardHeader>
      <CardContent>
        <div className="divide-y">
          {alertas.slice(0, 6).map((alerta) => (
            <div key={alerta.dni} className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div className="space-y-1">
                <div className="font-semibold text-slate-800 flex flex-wrap items-center gap-2">
                  <span>{formatNombre(alerta.nombre, alerta.dni)}</span>
                  <span
                    className={`text-xs font-mono font-normal text-muted-foreground ${
                      privacyMode ? blurClass : ""
                    }`}
                  >
                    DNI {formatDni(alerta.dni)}
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-1.5">
                  {alerta.motivos.map((m) => (
                    <Badge key={m} variant="outline" className="text-xs bg-amber-50 text-amber-800 border-amber-200">
                      {m}
                    </Badge>
                  ))}
                  {alerta.ultimo_edss !== null && (
                    <Badge variant="secondary" className="text-xs">
                      EDSS {alerta.ultimo_edss.toFixed(1)}
                    </Badge>
                  )}
                </div>
              </div>
              <Button variant="ghost" size="sm" className="shrink-0 text-[#003e66]" asChild>
                <a href={`/analisis/detalle?id=${alerta.dni}`}>
                  Ver Análisis <ArrowRight className="ml-1 h-4 w-4" />
                </a>
              </Button>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}
