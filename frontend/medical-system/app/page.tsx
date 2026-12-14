import { MedicalLayout } from "@/components/medical-layout"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Upload, UserPlus, BarChart3, FileText, Users, Calendar, Clock, AlertTriangle, ArrowRight } from "lucide-react"
import { BASE_URL, listarHistorias, type HistoriaResumen } from "@/lib/api-historias"

type AlertaClinica = {
  dni: string;
  nombre: string;
  motivos: string[];
  ultimo_edss: number | null;
  ultima_consulta: string | null;
  switches_dmt: number;
};

export const dynamic = 'force-dynamic'

export default async function Dashboard() {
  let historias: HistoriaResumen[] = [];
  let alertasClinicas: AlertaClinica[] = [];
  try {
    historias = await listarHistorias();
  } catch (error) {
    console.error("Error cargando el dashboard:", error);
  }
  try {
    const resRep = await fetch(`${BASE_URL}/reportes/general`, { cache: "no-store" });
    if (resRep.ok) {
      const repJson = await resRep.json();
      if (Array.isArray(repJson?.alertas_clinicas)) {
        alertasClinicas = repJson.alertas_clinicas;
      }
    }
  } catch {
    // Fallback silencioso si el backend está offline
  }

  const totalHistorias = historias.length;
  const pendientes = historias.filter(h => h.estado === 'pendiente_validacion');
  const totalPendientes = pendientes.length;
  
  const hoyStr = new Date().toISOString().slice(0, 10).replace(/-/g, "");
  const totalHoy = historias.filter(h => h.id.startsWith(hoyStr)).length;

  const conteoReal = () => {
    const dnis = new Set();
    historias.forEach(h => {
      const dniLimpio = h.paciente?.dni?.toString().replace(/\D/g, "").trim();
      if (dniLimpio && dniLimpio.length >= 6 && dniLimpio.length <= 9) {
        dnis.add(dniLimpio);
      }
    });
    return dnis.size;
  };

  const pacientesUnicos = conteoReal();

  return (
    <MedicalLayout currentPage="dashboard">
      <div className="space-y-8 animate-in fade-in duration-500">
        
      
        <Card className="relative overflow-hidden border-2 border-[#003e66]/20 bg-linear-to-r from-white to-slate-50 shadow-sm">
          <div className="pointer-events-none absolute top-0 right-0 p-4 opacity-5">
            <Upload size={120} />
          </div>
          <CardHeader>
            <CardTitle className="text-2xl font-bold text-[#003e66]">Gestión NeuroDatAR</CardTitle>
            <CardDescription className="text-base text-slate-600">
              Procesamiento de historias clínicas y extracción de datos.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button size="lg" className="h-20 w-full gap-4 text-xl shadow-md transition-all hover:shadow-lg" asChild>
              <a href="/historias/importar">
                <Upload className="h-10 w-10" />
                <div className="text-left">
                  <div className="font-bold">Importar Documentos .doc / .docx</div>
                  <div className="text-xs font-normal opacity-90">Extracción automática de diagnósticos y tratamientos</div>
                </div>
              </a>
            </Button>
          </CardContent>
        </Card>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card className="border-l-4 border-l-[#003e66] shadow-sm">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-xs font-bold uppercase text-muted-foreground">Pacientes Reales</CardTitle>
              <Users className="h-5 w-5 text-[#003e66]" />
            </CardHeader>
            <CardContent>
              <div className="text-3xl font-bold">{pacientesUnicos}</div>
              <p className="mt-1 text-[10px] text-muted-foreground">Con identidad verificada</p>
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

          <a href="/historias?estado=pendiente" className="block">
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
          </a>
        </div>

        {alertasClinicas.length > 0 && (
          <Card className="border-l-4 border-l-amber-500 shadow-sm">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
              <div>
                <CardTitle className="text-lg flex items-center gap-2 text-slate-800">
                  <AlertTriangle className="h-5 w-5 text-amber-600" />
                  Pacientes con Alertas Clínicas Recientes ({alertasClinicas.length})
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
                {alertasClinicas.slice(0, 6).map((alerta) => (
                  <div key={alerta.dni} className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div className="space-y-1">
                      <div className="font-semibold text-slate-800">
                        {alerta.nombre}{" "}
                        <span className="text-xs font-mono font-normal text-muted-foreground">DNI {alerta.dni}</span>
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        {alerta.motivos.map((m) => (
                          <Badge key={m} variant="outline" className="text-xs bg-amber-50 text-amber-800 border-amber-200">
                            {m}
                          </Badge>
                        ))}
                        {alerta.ultimo_edss !== null && (
                          <Badge variant="secondary" className="text-xs">EDSS {alerta.ultimo_edss.toFixed(1)}</Badge>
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
        )}

        <div className="grid grid-cols-1 gap-6">
          <Card className="shadow-sm">
            <CardHeader>
              <CardTitle className="text-lg">Acciones de Navegación</CardTitle>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <Button variant="outline" size="lg" className="flex h-24 flex-col gap-2 border-slate-200 transition-colors hover:bg-slate-50" asChild>
                <a href="/pacientes/nuevo">
                  <UserPlus className="h-8 w-8 text-[#003e66]" />
                  <span className="font-semibold text-slate-700">Nuevo Paciente</span>
                </a>
              </Button>
              
              <Button variant="outline" size="lg" className="flex h-24 flex-col gap-2 border-slate-200 transition-colors hover:bg-slate-50" asChild>
                <a href="/reportes">
                  <BarChart3 className="h-8 w-8 text-[#003e66]" />
                  <span className="font-semibold text-slate-700">Ver Analítica</span>
                </a>
              </Button>

              <Button variant="outline" size="lg" className="flex h-24 flex-col gap-2 border-slate-200 transition-colors hover:bg-slate-50" asChild>
                <a href="/historias">
                  <FileText className="h-8 w-8 text-[#003e66]" />
                  <span className="font-semibold text-slate-700">Explorar Archivos</span>
                </a>
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </MedicalLayout>
  )
}