"use client"

import { useState, useEffect } from "react"
import { MedicalLayout } from "@/components/medical-layout"
import { BASE_URL } from "@/lib/api-historias"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { 
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, 
  PieChart, Pie, Cell, Legend
} from "recharts"
import { 
  Download, Users, FileText, Clock, FlaskConical, TrendingUp, 
  Shield, Activity, BrainCircuit, RefreshCw, AlertTriangle 
} from 'lucide-react'

type MotivoDMTEntry = { motivo: string; porcentaje: number; color: string };
type SoporteEntry = { name: string; value: number; color: string };
type FormaTerapiaEntry = { forma: string; alta_eficacia: number; moderada: number; sin_tratamiento: number; };

interface GeneroResumen {
  pacientes: number;
  pacientes_em: number;
  edad_media_diagnostico: number | null;
  edad_media_actual: number | null;
  edss_promedio: number | null;
  neda3_porcentaje: number | null;
  neda3_evaluables: number;
  arr_promedio: number | null;
  dmt_alta_eficacia: number;
  dmt_moderada: number;
  sin_tratamiento: number;
  formas: Record<string, number>;
}

interface GeneralReportData {
  resumen_general: {
    total_pacientes: number;
    pacientes_em?: number;
    historias_registradas: number;
    promedio_edad_diagnostico: number;
    promedio_edad_actual: number;
    porcentaje_femenino: number;
  };
  kpis_em: {
    pacientes_neda3: number;
    neda3_estables?: number;
    neda3_evaluables?: number;
    neda3_actividad_desglose?: { rmn: number; brotes: number; edss: number };
    arr_promedio: number;
    tiempo_a_edss_6_0_promedio: number | null;
    porcentaje_boc_positivas: number;
  };
  discapacidad_y_progression: {
    relacion_forma_terapia: FormaTerapiaEntry[]; 
    edss_progresion_historica: any[];
  };
  tratamiento_dmt: {
    uso_dmt_actual: { dmt: string; pacientes: number; color: string }[];
    motivos_cambio_dmt: MotivoDMTEntry[];
  };
  neuroimagen: {
    conteo_lcr: number;
    conteo_rmn_total: number;
    porcentaje_atrofia_reportada: number;
    actividad_rmn_bianual: { periodo: string; activos: number; inactivos: number }[];
  };
  tratamiento_soporte: SoporteEntry[];
  analisis_por_genero?: {
    ratio_fm: string | null;
    totales: { F: number; M: number; sin_definir: number };
    por_genero: { F?: GeneroResumen; M?: GeneroResumen };
    mujeres_edad_fertil: {
      total: number;
      con_dmt_alta_eficacia: number;
      con_dmt_moderada: number;
      con_terapia_riesgo_gestacional: number;
    };
  };
}

export default function ReportesPage() {
  const [generalData, setGeneralData] = useState<GeneralReportData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  const fetchStats = async () => {
    setLoading(true);
    setError(false);
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 15000);

    try {
      const res = await fetch(`${BASE_URL}/reportes/general`, { 
        cache: 'no-store',
        headers: { 'Cache-Control': 'no-cache' },
        signal: controller.signal
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      setGeneralData(json);
    } catch (e) {
      console.error("Error cargando reportes generales:", e);
      setError(true);
    } finally {
      clearTimeout(timeoutId);
      setLoading(false);
    }
  };

  useEffect(() => { fetchStats(); }, []);

  if (error) {
    return (
      <MedicalLayout currentPage="reportes">
        <div className="flex flex-col items-center justify-center py-40 gap-4 text-center">
          <AlertTriangle className="h-12 w-12 text-amber-500" />
          <h2 className="text-xl font-bold">Error de conexión</h2>
          <p className="text-muted-foreground">No se pudo contactar con el servidor de analítica.</p>
          <Button onClick={fetchStats} variant="outline" className="mt-2">
            <RefreshCw className="mr-2 h-4 w-4" /> Reintentar
          </Button>
        </div>
      </MedicalLayout>
    );
  }

  if (loading || !generalData) {
    return (
      <MedicalLayout currentPage="reportes">
        <div className="flex flex-col items-center justify-center py-40 gap-4">
          <RefreshCw className="h-10 w-10 animate-spin text-[#003e66]" />
          <p className="text-lg font-medium text-muted-foreground animate-pulse">Analizando cohorte clínica...</p>
        </div>
      </MedicalLayout>
    );
  }

  const nedaPct = generalData.kpis_em.pacientes_neda3 * 100;
  const nedaTheme =
    nedaPct >= 60
      ? { card: "bg-green-50/50 border-green-200", title: "text-green-700", icon: "text-green-500", sub: "text-green-700/80" }
      : nedaPct >= 40
        ? { card: "bg-amber-50/50 border-amber-200", title: "text-amber-700", icon: "text-amber-500", sub: "text-amber-700/80" }
        : { card: "bg-red-50/50 border-red-200", title: "text-red-700", icon: "text-red-500", sub: "text-red-700/80" };
  const desglose = generalData.kpis_em.neda3_actividad_desglose;

  return (
    <MedicalLayout currentPage="reportes">
      <div className="space-y-8 animate-in fade-in duration-700">
        <div className="flex justify-between items-end">
          <div>
            <h1 className="text-3xl font-bold text-[#003e66]">Reportes Generales de Cohorte</h1>
            <p className="text-muted-foreground mt-2">
              Basado en {generalData.resumen_general.historias_registradas} historias de {generalData.resumen_general.total_pacientes} pacientes únicos
              {generalData.resumen_general.pacientes_em !== undefined
                ? ` (${generalData.resumen_general.pacientes_em} con Esclerosis Múltiple).`
                : "."}
            </p>
          </div>
          <Button variant="outline" onClick={() => window.print()}>
            <Download className="mr-2 h-4 w-4" /> Exportar PDF
          </Button>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <Card className="py-4 gap-2 justify-between">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-1">
              <CardTitle className="text-xs font-bold uppercase text-muted-foreground">Muestra</CardTitle>
              <Users className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent className="space-y-1">
              <div className="text-2xl font-bold">{generalData.resumen_general.total_pacientes}</div>
              <p className="text-xs text-muted-foreground leading-snug">
                {generalData.resumen_general.pacientes_em !== undefined
                  ? `${generalData.resumen_general.pacientes_em} con EM · ~${generalData.resumen_general.porcentaje_femenino}% fem.`
                  : `~${generalData.resumen_general.porcentaje_femenino}% femenino`}
              </p>
            </CardContent>
          </Card>

          <Card className={`${nedaTheme.card} py-4 gap-2 justify-between`} title="NEDA-3: sin brotes clínicos, progresión EDSS ni actividad en RMN">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-1">
              <CardTitle className={`text-xs font-bold uppercase ${nedaTheme.title}`}>Estabilidad NEDA-3</CardTitle>
              <FlaskConical className={`h-4 w-4 ${nedaTheme.icon}`} />
            </CardHeader>
            <CardContent className="space-y-1">
              <div className={`text-2xl font-bold ${nedaTheme.title}`}>{nedaPct.toFixed(1)}%</div>
              <p className={`text-xs font-medium leading-snug ${nedaTheme.sub}`}>
                {generalData.kpis_em.neda3_evaluables
                  ? `${generalData.kpis_em.neda3_estables ?? 0} de ${generalData.kpis_em.neda3_evaluables} EM estables`
                  : "Sin actividad detectada"}
              </p>
              {desglose && (desglose.rmn > 0 || desglose.brotes > 0 || desglose.edss > 0) && (
                <p className="text-xs text-muted-foreground leading-snug">
                  Actividad: {desglose.rmn} RMN · {desglose.brotes} brotes · {desglose.edss} EDSS
                </p>
              )}
            </CardContent>
          </Card>

          <Card className="py-4 gap-2 justify-between">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-1">
              <CardTitle className="text-xs font-bold uppercase text-muted-foreground">ARR Cohorte</CardTitle>
              <TrendingUp className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent className="space-y-1">
              <div className="text-2xl font-bold">{generalData.kpis_em.arr_promedio.toFixed(2)}</div>
              <p className="text-xs text-muted-foreground leading-snug">Tasa anualizada de recaídas (EM)</p>
            </CardContent>
          </Card>

          <Card className="py-4 gap-2 justify-between">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-1">
              <CardTitle className="text-xs font-bold uppercase text-muted-foreground">Media Diagnóstico</CardTitle>
              <Clock className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent className="space-y-1">
              <div className="text-2xl font-bold">{generalData.resumen_general.promedio_edad_diagnostico} años</div>
              <p className="text-xs text-muted-foreground leading-snug">
                Al debut · Actual: {generalData.resumen_general.promedio_edad_actual} años
              </p>
            </CardContent>
          </Card>

          <Card className="py-4 gap-2 justify-between">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-1">
              <CardTitle className="text-xs font-bold uppercase text-muted-foreground">Tiempo a EDSS 6.0</CardTitle>
              <Activity className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent className="space-y-1">
              <div className="text-2xl font-bold">
                {generalData.kpis_em.tiempo_a_edss_6_0_promedio !== null
                  ? `${generalData.kpis_em.tiempo_a_edss_6_0_promedio} años`
                  : "Sin datos"}
              </div>
              <p className="text-xs text-muted-foreground leading-snug">Promedio desde inicio de síntomas</p>
            </CardContent>
          </Card>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg flex items-center gap-2 text-slate-700">
                <Activity className="h-5 w-5 text-[#003e66]" /> Formas Evolutivas y Terapia
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={generalData.discapacidad_y_progression.relacion_forma_terapia || []} margin={{ top: 20, right: 30, left: 0, bottom: 5 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false}/>
                    <XAxis dataKey="forma" tick={{fontSize: 10}} />
                    <YAxis />
                    <Tooltip cursor={{fill: 'transparent'}} />
                    <Legend wrapperStyle={{fontSize: '11px', paddingTop: '10px'}}/>
                    <Bar dataKey="alta_eficacia" name="Alta Eficacia" stackId="a" fill="#0ea5e9" />
                    <Bar dataKey="moderada" name="Eficacia Moderada" stackId="a" fill="#64748b" />
                    <Bar dataKey="sin_tratamiento" name="Sin DMT" stackId="a" fill="#cbd5e1" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-lg flex items-center gap-2 text-slate-700">
                <Shield className="h-5 w-5 text-[#003e66]" /> Distribución Global de DMTs
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={generalData.tratamiento_dmt.uso_dmt_actual || []} margin={{ top: 10, right: 20, left: 20, bottom: 40 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="dmt" angle={-25} textAnchor="end" height={60} interval={0} style={{ fontSize: '10px' }} />
                    <YAxis />
                    <Tooltip />
                    <Bar dataKey="pacientes" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </CardContent>
          </Card>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle className="text-lg flex items-center gap-2 text-slate-700">
                <BrainCircuit className="h-5 w-5 text-[#003e66]" /> Actividad Lesional Bianual
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={generalData.neuroimagen.actividad_rmn_bianual || []} margin={{ top: 20, right: 30, left: 0, bottom: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="periodo" style={{ fontSize: '12px' }} />
                    <YAxis />
                    <Tooltip />
                    <Legend wrapperStyle={{ paddingTop: '10px' }} />
                    <Bar dataKey="activos" fill="#ef4444" name="Activos" stackId="a" />
                    <Bar dataKey="inactivos" fill="#22c55e" name="NEDA RMN" stackId="a" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-lg text-slate-700">Motivos de Cambio</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie 
                      data={generalData.tratamiento_dmt.motivos_cambio_dmt || []} 
                      dataKey="porcentaje" 
                      nameKey="motivo" 
                      cx="50%" 
                      cy="50%" 
                      outerRadius={60} 
                      label={(props: any) => `${(props.percent * 100).toFixed(0)}%`}
                    >
                      {(generalData.tratamiento_dmt.motivos_cambio_dmt || []).map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                    <Legend layout="horizontal" verticalAlign="bottom" align="center" wrapperStyle={{ fontSize: '10px', paddingTop: '10px' }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </CardContent>
          </Card>
        </div>

        {generalData.analisis_por_genero && (
          <Card>
            <CardHeader>
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                <CardTitle className="text-lg flex items-center gap-2 text-slate-700">
                  <Users className="h-5 w-5 text-[#003e66]" /> Análisis Clínico por Género
                </CardTitle>
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  {generalData.analisis_por_genero.ratio_fm && (
                    <span className="px-2.5 py-1 rounded-full bg-slate-100 font-semibold text-[#003e66]">
                      Ratio F:M {generalData.analisis_por_genero.ratio_fm}
                    </span>
                  )}
                  <span className="px-2.5 py-1 rounded-full bg-pink-50 text-pink-800 font-medium">
                    Femenino: {generalData.analisis_por_genero.totales.F}
                  </span>
                  <span className="px-2.5 py-1 rounded-full bg-sky-50 text-sky-800 font-medium">
                    Masculino: {generalData.analisis_por_genero.totales.M}
                  </span>
                  {generalData.analisis_por_genero.totales.sin_definir > 0 && (
                    <span className="px-2.5 py-1 rounded-full bg-amber-50 text-amber-800 font-medium">
                      Sin definir: {generalData.analisis_por_genero.totales.sin_definir}
                    </span>
                  )}
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                {(["F", "M"] as const).map((gKey) => {
                  const info = generalData.analisis_por_genero?.por_genero?.[gKey];
                  if (!info) return null;
                  const esFem = gKey === "F";
                  return (
                    <div
                      key={gKey}
                      className={`rounded-lg border p-4 space-y-3 ${
                        esFem ? "border-pink-200/70 bg-pink-50/20" : "border-sky-200/70 bg-sky-50/20"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <h3 className="font-semibold text-slate-800">
                          {esFem ? "Femenino" : "Masculino"}
                        </h3>
                        <span className="text-xs text-muted-foreground">
                          {info.pacientes} pacientes ({info.pacientes_em} EM)
                        </span>
                      </div>
                      <div className="grid grid-cols-2 gap-3 text-sm">
                        <div>
                          <p className="text-[11px] text-muted-foreground">Edad debut / actual</p>
                          <p className="font-semibold">
                            {info.edad_media_diagnostico !== null ? `${info.edad_media_diagnostico} a` : "—"}
                            {" / "}
                            {info.edad_media_actual !== null ? `${info.edad_media_actual} a` : "—"}
                          </p>
                        </div>
                        <div>
                          <p className="text-[11px] text-muted-foreground">EDSS promedio</p>
                          <p className="font-semibold">
                            {info.edss_promedio !== null ? info.edss_promedio.toFixed(1) : "Sin datos"}
                          </p>
                        </div>
                        <div>
                          <p className="text-[11px] text-muted-foreground">NEDA-3</p>
                          <p className="font-semibold">
                            {info.neda3_porcentaje !== null
                              ? `${info.neda3_porcentaje}% (${info.neda3_evaluables} eval.)`
                              : "Sin datos"}
                          </p>
                        </div>
                        <div>
                          <p className="text-[11px] text-muted-foreground">ARR promedio</p>
                          <p className="font-semibold">
                            {info.arr_promedio !== null ? info.arr_promedio.toFixed(2) : "—"}
                          </p>
                        </div>
                      </div>
                      <div className="pt-2 border-t text-xs flex flex-wrap gap-2 text-slate-600">
                        <span className="px-2 py-0.5 rounded bg-white border">
                          Alta eficacia: <strong>{info.dmt_alta_eficacia}</strong>
                        </span>
                        <span className="px-2 py-0.5 rounded bg-white border">
                          Moderada: <strong>{info.dmt_moderada}</strong>
                        </span>
                        <span className="px-2 py-0.5 rounded bg-white border">
                          Sin DMT: <strong>{info.sin_tratamiento}</strong>
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>

              <div className="rounded-lg border border-amber-200/80 bg-amber-50/40 p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                <div>
                  <p className="text-sm font-semibold text-slate-800">
                    Mujeres en Edad Fértil (18–45 años) en Cohorte EM: {generalData.analisis_por_genero.mujeres_edad_fertil.total}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Alta eficacia: {generalData.analisis_por_genero.mujeres_edad_fertil.con_dmt_alta_eficacia} ·
                    Moderada: {generalData.analisis_por_genero.mujeres_edad_fertil.con_dmt_moderada}
                  </p>
                </div>
                <div className="text-xs font-medium px-3 py-1.5 rounded-md bg-white border border-amber-300 text-amber-900">
                  Terapia con precaución gestacional (Fingolimod / Teriflunomida / Cladribina):{" "}
                  <strong>{generalData.analisis_por_genero.mujeres_edad_fertil.con_terapia_riesgo_gestacional}</strong>
                </div>
              </div>
            </CardContent>
          </Card>
        )}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg flex items-center gap-2 text-slate-700">
                <FileText className="h-5 w-5 text-[#003e66]" /> Biomarcadores e Imagen
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="border-b pb-4">
                <div className="flex justify-between mb-2 text-sm">
                  <span className="font-medium">
                    Positividad de BOC (LCR — {generalData.neuroimagen.conteo_lcr} estudiados)
                  </span>
                  <span className="font-bold">{generalData.kpis_em.porcentaje_boc_positivas}%</span>
                </div>
                <div className="w-full bg-slate-100 rounded-full h-2">
                  <div
                    className="bg-blue-600 h-2 rounded-full"
                    style={{ width: `${generalData.kpis_em.porcentaje_boc_positivas}%` }}
                  ></div>
                </div>
              </div>

              <div>
                <div className="flex justify-between mb-2 text-sm">
                  <span className="font-medium">
                    Detección de Atrofia ({generalData.neuroimagen.conteo_rmn_total} RMN evaluadas)
                  </span>
                  <span className="font-bold">{generalData.neuroimagen.porcentaje_atrofia_reportada}%</span>
                </div>
                <div className="w-full bg-slate-100 rounded-full h-2">
                  <div
                    className="bg-orange-500 h-2 rounded-full"
                    style={{ width: `${generalData.neuroimagen.porcentaje_atrofia_reportada}%` }}
                  ></div>
                </div>
                <p className="text-[10px] text-muted-foreground mt-2 italic">
                  Menciones de pérdida de volumen en informes escaneados.
                </p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-lg flex items-center gap-2 text-slate-700">
                <Activity className="h-5 w-5 text-[#003e66]" /> Terapias de Soporte y Rehabilitación
              </CardTitle>
            </CardHeader>
            <CardContent>
              {generalData.tratamiento_soporte && generalData.tratamiento_soporte.length > 0 ? (
                <div className="space-y-3">
                  {generalData.tratamiento_soporte.map((item, idx) => (
                    <div key={idx} className="flex items-center justify-between border-b pb-2 last:border-b-0">
                      <span className="text-sm font-medium text-slate-700">{item.name}</span>
                      <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700">
                        {item.value} {item.value === 1 ? "paciente" : "pacientes"}
                      </span>
                    </div>
                  ))}
                  <p className="text-[10px] text-muted-foreground pt-2 italic">
                    Tratamientos sintomáticos y de rehabilitación física (excluidos del cálculo de DMTs).
                  </p>
                </div>
              ) : (
                <p className="text-sm text-muted-foreground py-8 text-center">
                  No se registraron terapias de soporte activas en la cohorte.
                </p>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </MedicalLayout>
  )
}