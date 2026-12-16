"use client"

import { useEffect, useState, useMemo, Suspense } from "react"
import { useSearchParams, useRouter } from "next/navigation"
import { MedicalLayout } from "@/components/medical-layout"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts"
import { 
  Download, TrendingUp, Clock, AlertTriangle, Pill, 
  ArrowLeft, RefreshCw, Check, Activity, BrainCircuit, FlaskConical, ShieldCheck,
} from 'lucide-react'

import { getPaciente, getHistoriasDePaciente, PacienteBackend } from "@/lib/api-pacientes"
import { BASE_URL } from "@/lib/api-historias"
import { usePrivacy } from "@/components/privacy-provider"

const DMT_KEYWORDS = [
  "interfer", "rebif", "betaferon", "betafe", "avonex", "inmunomas", "blastofer", "plegridy", "extavia",
  "copaxon", "glatiramer", "cop-i", "escadra", "polirrast",
  "natalizumab", "tysabri", "fingolimod", "gilenya", "lebrina", "fibroneurina",
  "ocrelizumab", "ocrevus", "rituximab", "teriflunomid", "aubagio", "cladribin", "mavenclad",
  "alemtuzumab", "lemtrada", "dimetil", "dimeful", "tecfidera", "ponvory", "ponesimod",
  "kesimpta", "ofatumumab", "mayzent", "siponimod", "zeposia", "ozanimod"
];

const normalizarTexto = (str: string) => 
  str.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

const esTratamientoDMT = (t: any) => {
  const txt = normalizarTexto(`${t.droga || ""} ${t.molecula || ""}`);
  return DMT_KEYWORDS.some(key => txt.includes(key));
};

const identificarDMT = (tratamientos: any[]) => {
  if (!tratamientos || !Array.isArray(tratamientos)) return null;
  const dmts = tratamientos.filter(esTratamientoDMT);
  if (dmts.length === 0) return null;
  return dmts.find((t: any) => normalizarTexto(t.estado || "") !== "suspendido") || dmts[0];
};

const normalizarNombreDMT = (nombre: string) => {
  const n = normalizarTexto(nombre);
  if (n.includes("interfer") || n.includes("rebif") || n.includes("betafer") || n.includes("avonex") || n.includes("inmunomas") || n.includes("blastofer") || n.includes("plegridy") || n.includes("extavia")) return "Interferón Beta";
  if (n.includes("glatiramer") || n.includes("copaxon") || n.includes("cop-i") || n.includes("escadra") || n.includes("polirrast")) return "Acetato de Glatiramer";
  if (n.includes("fingolimod") || n.includes("gilenya") || n.includes("lebrina") || n.includes("fibroneurina")) return "Fingolimod";
  if (n.includes("natalizumab") || n.includes("tysabri")) return "Natalizumab";
  if (n.includes("dimetil") || n.includes("dimeful") || n.includes("tecfidera")) return "Dimetilfumarato";
  if (n.includes("ocrelizumab") || n.includes("ocrevus")) return "Ocrelizumab";
  if (n.includes("teriflunomid") || n.includes("aubagio")) return "Teriflunomida";
  if (n.includes("cladribin") || n.includes("mavenclad")) return "Cladribina";
  if (n.includes("alemtuzumab") || n.includes("lemtrada")) return "Alemtuzumab";
  if (n.includes("siponimod") || n.includes("mayzent")) return "Siponimod";
  if (n.includes("ofatumumab") || n.includes("kesimpta")) return "Ofatumumab";
  if (n.includes("ponesimod") || n.includes("ponvory")) return "Ponesimod";
  if (n.includes("ozanimod") || n.includes("zeposia")) return "Ozanimod";
  if (n.includes("rituximab")) return "Rituximab";
  return nombre;
};

const parseFechaTimestamp = (fechaStr?: string | null): number | null => {
  if (!fechaStr) return null;
  const limpia = String(fechaStr).trim().split("T")[0];
  const iso = limpia.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/);
  if (iso) return Date.UTC(Number(iso[1]), Number(iso[2]) - 1, Number(iso[3]));
  const latam = limpia.match(/^(\d{1,2})[\/\-](\d{1,2})[\/\-](\d{4})$/);
  if (latam) return Date.UTC(Number(latam[3]), Number(latam[2]) - 1, Number(latam[1]));
  const ts = new Date(fechaStr).getTime();
  return Number.isFinite(ts) ? ts : null;
};

const tieneIntoleranciaClinica = (comentario?: string | null, motivoSuspension?: string | null): boolean => {
  const motivoNorm = normalizarTexto(motivoSuspension || "");
  if (motivoNorm && /\b(intolerancia|no tolera|efectos? adversos?|toxicidad)\b/.test(motivoNorm)) {
    return true;
  }
  const texto = normalizarTexto(comentario || "");
  if (!texto) return false;
  if (/\b(sin intolerancia|no presenta intolerancia|buena tolerancia|excelente tolerancia|sin efectos? adversos?)\b/.test(texto)) {
    return false;
  }
  return /\b(intolerancia|no tolera)\b/.test(texto);
};

const tieneBroteEnConsulta = (h: any): boolean => {
  const txt = h?.secciones_texto || {};
  const blob = normalizarTexto(`${txt.evolucion || ""} ${txt.comentario || ""} ${txt.sintomas_principales || ""}`);
  if (!blob.trim()) return false;
  if (/(libre de reca|sin reca|sin nuevos brotes|sin brotes)/.test(blob)) return false;
  return /(presento|nuevo|actual|reciente|episodio de|internacion por).{0,40}(brote|recaida|neuritis optica|mielitis)/.test(blob);
};

const clasificarRmn = (r: any) => {
  const act = normalizarTexto(r?.actividad || "");
  const gd = normalizarTexto(r?.gd || "");
  const esActiva = act.includes("activa") && !act.includes("inactiva") && !act.includes("sin actividad");
  const esCaptante =
    (gd.includes("captante") && !gd.includes("no captante")) ||
    (gd.includes("positiv") && !gd.includes("negativ"));
  return { esActiva, esCaptante, conActividad: esActiva || esCaptante };
};

const tieneRmnActivaReciente = (rmnList: any[], fechaConsulta?: string | null): { evaluada: boolean; activa: boolean } => {
  if (!Array.isArray(rmnList) || rmnList.length === 0) return { evaluada: false, activa: false };
  const refTs = parseFechaTimestamp(fechaConsulta);
  const dated: Array<{ ts: number; r: any }> = [];
  const undated: any[] = [];
  for (const r of rmnList) {
    if (!r || typeof r !== "object") continue;
    const ts = parseFechaTimestamp(r.fecha);
    if (ts !== null) dated.push({ ts, r });
    else undated.push(r);
  }
  let target = undated;
  if (dated.length > 0 && refTs !== null) {
    const recientes = dated.filter(({ ts }) => {
      const diffDays = (refTs - ts) / (1000 * 60 * 60 * 24);
      return diffDays >= -30 && diffDays <= 548;
    });
    if (recientes.length > 0) target = recientes.map((x) => x.r);
    else {
      dated.sort((a, b) => a.ts - b.ts);
      target = [dated[dated.length - 1].r];
    }
  } else if (dated.length > 0) {
    dated.sort((a, b) => a.ts - b.ts);
    target = [dated[dated.length - 1].r];
  }
  return {
    evaluada: target.length > 0,
    activa: target.some((r) => clasificarRmn(r).conActividad),
  };
};

const formatearFechaVista = (fechaStr?: string | null) => {
  if (!fechaStr || typeof fechaStr !== "string") return "—";
  const partes = fechaStr.split("T")[0].split("-");
  return partes.length === 3 ? `${partes[2]}/${partes[1]}/${partes[0]}` : fechaStr;
};

function diffMeses(fecha1: Date, fecha2: Date) {
    let meses = (fecha2.getFullYear() - fecha1.getFullYear()) * 12;
    meses -= fecha1.getMonth();
    meses += fecha2.getMonth();
    return meses <= 0 ? 0 : meses;
}

function DetalleAnalisisContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const { privacyMode, formatNombre, formatDni, blurClass } = usePrivacy();
  const pacienteId = searchParams.get("id");

  const [paciente, setPaciente] = useState<PacienteBackend | null>(null);
  const [historiasRaw, setHistoriasRaw] = useState<any[]>([]);
  const [estaCargando, setEstaCargando] = useState(true);

  useEffect(() => {
    if (!pacienteId) return;
    const cargarTodo = async () => {
      setEstaCargando(true);
      try {
        const dniLimpio = pacienteId.replace(/\D/g, "");
        const [p, resHistorias] = await Promise.all([
          getPaciente(pacienteId),
          dniLimpio
            ? fetch(`${BASE_URL}/historias?dni=${encodeURIComponent(dniLimpio)}&include_data=true`, { cache: "no-store" })
            : Promise.resolve(null),
        ]);
        setPaciente(p);

        if (resHistorias && resHistorias.ok) {
          const payload = await resHistorias.json();
          const items = Array.isArray(payload?.items) ? payload.items : [];
          if (items.length > 0 && items.every((h: any) => h.data)) {
            setHistoriasRaw(items.map((h: any) => ({ id: h.id, ...h.data })));
            return;
          }
        }

        const lista = await getHistoriasDePaciente(pacienteId);
        const detalles = await Promise.all(
          lista.map(async (h) => {
            const res = await fetch(`${BASE_URL}/historias/${h.id}/borrador`);
            const data = await res.json();
            return { id: h.id, ...(data.validada || data.borrador || {}) };
          })
        );
        setHistoriasRaw(detalles);
      } catch (e) { console.error(e); }
      finally { setEstaCargando(false); }
    };
    cargarTodo();
  }, [pacienteId]);

  const analisis = useMemo(() => {
    if (historiasRaw.length === 0) return null;

    const ordenadas = [...historiasRaw].sort((a, b) => {
      const tsA = parseFechaTimestamp(a.consulta?.fecha);
      const tsB = parseFechaTimestamp(b.consulta?.fecha);
      if (tsA === null && tsB === null) return 0;
      if (tsA === null) return 1;
      if (tsB === null) return -1;
      return tsA - tsB;
    });

    const registros = ordenadas.map(h => {
      const todosTrats = h.tratamientos || [];
      const tDMT = identificarDMT(todosTrats);

      const drogaOriginal = tDMT?.droga || tDMT?.molecula || "Sin DMT";
      const dmtNormalizado = tDMT
        ? normalizarNombreDMT(`${tDMT.molecula || ""} ${tDMT.droga || ""}`.trim())
        : "Sin DMT";
      const dosis = tDMT?.dosis || "";
      const frecuencia = tDMT?.frecuencia || "";
      const nombreVisible = tDMT && normalizarTexto(drogaOriginal) !== normalizarTexto(dmtNormalizado)
        ? `${dmtNormalizado} (${drogaOriginal})`
        : dmtNormalizado;

      const dmtSuspendido = todosTrats.find(
        (t: any) => esTratamientoDMT(t) && normalizarTexto(t.estado || "") === "suspendido"
      );

      const esIntolerante =
        tDMT?.tolerancia === false ||
        tieneIntoleranciaClinica(h.secciones_texto?.comentario, dmtSuspendido?.motivo_suspension);

      const edssRaw = h.enfermedad?.edss;
      const edssParsed = edssRaw !== null && edssRaw !== undefined && edssRaw !== ""
        ? parseFloat(edssRaw)
        : NaN;

      const broteEnConsulta = tieneBroteEnConsulta(h);
      const rmnConsulta = tieneRmnActivaReciente(h.complementarios?.rmn || [], h.consulta?.fecha);

      return {
        dmt: dmtNormalizado,
        dmtOriginal: drogaOriginal,
        dmtFull: tDMT ? `${nombreVisible} ${dosis}`.trim() : "Sin DMT",
        esquema: frecuencia || "—",
        estadoDmt: tDMT?.estado || null,
        motivoCambio: dmtSuspendido?.motivo_suspension || null,
        fecha: formatearFechaVista(h.consulta?.fecha),
        fechaRaw: h.consulta?.fecha,
        edss: Number.isFinite(edssParsed) ? edssParsed : null,
        tolerancia: !esIntolerante,
        broteEnConsulta,
        rmnActivaEnConsulta: rmnConsulta.activa,
        rmnEvaluadaEnConsulta: rmnConsulta.evaluada,
        soporte: todosTrats.filter((t: any) => !esTratamientoDMT(t))
          .map((t: any) => `${t.droga || t.molecula} ${t.dosis || ""}`.trim())
      };
    });

    // Línea temporal deduplicada de RMNs del paciente
    const rmnMap = new Map<string, {
      fecha: string;
      fechaTs: number | null;
      tipo: string;
      actividad: string | null;
      gd: string | null;
      regiones: string[];
      esActiva: boolean;
      esCaptante: boolean;
    }>();
    let bocEstado: string | null = null;
    let lcrRealizada = false;

    for (const h of ordenadas) {
      const pl = h.complementarios?.puncion_lumbar;
      if (pl?.realizada || pl?.bandas) {
        lcrRealizada = true;
        const bandas = String(pl.bandas || "").trim();
        if (bandas && bandas.toLowerCase() !== "no informado") {
          bocEstado = bandas;
        } else if (!bocEstado) {
          bocEstado = "Realizada (s/d)";
        }
      }

      const rmns = Array.isArray(h.complementarios?.rmn) ? h.complementarios.rmn : [];
      for (const r of rmns) {
        if (!r || typeof r !== "object") continue;
        const fechaTs = parseFechaTimestamp(r.fecha);
        const tipo = String(r.tipo_estudio || "RMN").trim();
        const key = `${r.fecha || "sin_fecha"}|${normalizarTexto(tipo)}`;
        const cls = clasificarRmn(r);
        const regiones: string[] = Array.isArray(r.regiones)
          ? r.regiones.filter((x: unknown): x is string => typeof x === "string" && x.length > 0)
          : [];
        const prev = rmnMap.get(key);
        if (!prev) {
          rmnMap.set(key, {
            fecha: formatearFechaVista(r.fecha),
            fechaTs,
            tipo,
            actividad: r.actividad || null,
            gd: r.gd || null,
            regiones: [...new Set(regiones)],
            esActiva: cls.esActiva,
            esCaptante: cls.esCaptante,
          });
        } else {
          prev.esActiva = prev.esActiva || cls.esActiva;
          prev.esCaptante = prev.esCaptante || cls.esCaptante;
          if (!prev.actividad && r.actividad) prev.actividad = r.actividad;
          if (!prev.gd && r.gd) prev.gd = r.gd;
          prev.regiones = [...new Set([...prev.regiones, ...regiones])];
        }
      }
    }

    const rmnTimeline = Array.from(rmnMap.values()).sort((a, b) => {
      if (a.fechaTs === null && b.fechaTs === null) return 0;
      if (a.fechaTs === null) return 1;
      if (b.fechaTs === null) return -1;
      return a.fechaTs - b.fechaTs;
    });
    const rmnActivasTotal = rmnTimeline.filter((r) => r.esActiva || r.esCaptante).length;
    const totalBrotes = registros.filter((r) => r.broteEnConsulta).length;

    let switches = 0;
    let intolerancias = 0;
    const cambiosDmt: Array<{ fecha: string; de: string; a: string; motivo: string | null }> = [];
    let ultimoDmtReal: string | null = null;
    for (let i = 0; i < registros.length; i++) {
      if (registros[i].dmt !== "Sin DMT") {
        if (ultimoDmtReal !== null && registros[i].dmt !== ultimoDmtReal) {
          switches++;
          cambiosDmt.push({
            fecha: registros[i].fecha,
            de: ultimoDmtReal,
            a: registros[i].dmt,
            motivo: registros[i].motivoCambio,
          });
        }
        ultimoDmtReal = registros[i].dmt;
      }
      if (!registros[i].tolerancia) intolerancias++;
    }

    const registrosConEdss = registros.filter(
      (r): r is typeof r & { edss: number } => r.edss !== null
    );
    const intervalos = [];
    if (registrosConEdss.length > 0) {
      let edssActual = registrosConEdss[0].edss;
      let fechaInicioTs = parseFechaTimestamp(registrosConEdss[0].fechaRaw);
      let setDMTs = new Set([registrosConEdss[0].dmt]);

      for (let i = 1; i < registrosConEdss.length; i++) {
        if (registrosConEdss[i].edss !== edssActual) {
          const fechaHitoTs = parseFechaTimestamp(registrosConEdss[i].fechaRaw);
          const tiempoTexto =
            fechaInicioTs !== null && fechaHitoTs !== null
              ? `${diffMeses(new Date(fechaInicioTs), new Date(fechaHitoTs))} meses`
              : "Fecha no registrada";
          intervalos.push({
            cambio: `EDSS ${edssActual} → ${registrosConEdss[i].edss}`,
            tiempo: tiempoTexto,
            medicacion: Array.from(setDMTs).filter(d => d !== "Sin DMT").join(", ") || "Ninguno",
            severidad: registrosConEdss[i].edss > edssActual ? 'empeoro' : 'mejoro'
          });
          edssActual = registrosConEdss[i].edss;
          fechaInicioTs = fechaHitoTs;
          setDMTs = new Set([registrosConEdss[i].dmt]);
        } else {
          setDMTs.add(registrosConEdss[i].dmt);
        }
      }
    }

    // Estado NEDA-3 actual del paciente (3 ejes: RMN reciente, brote reciente, progresión EDSS)
    const ultimoReg = registros[registros.length - 1];
    let progresionEdssReciente = false;
    if (registrosConEdss.length >= 2) {
      const prevEdss = registrosConEdss[registrosConEdss.length - 2].edss;
      const lastEdss = registrosConEdss[registrosConEdss.length - 1].edss;
      const umbral = prevEdss >= 5.5 ? 0.5 : 1.0;
      if (lastEdss - prevEdss >= umbral) progresionEdssReciente = true;
    }
    const ejesActivos: string[] = [];
    if (ultimoReg?.rmnActivaEnConsulta) ejesActivos.push("RMN activa");
    if (ultimoReg?.broteEnConsulta) ejesActivos.push("Brote clínico");
    if (progresionEdssReciente) ejesActivos.push("Progresión EDSS");

    const nedaEvaluable = Boolean(
      ultimoReg?.rmnEvaluadaEnConsulta || registrosConEdss.length >= 2 || ultimoReg?.broteEnConsulta
    );
    const neda3Estado = !nedaEvaluable
      ? "sin_datos"
      : ejesActivos.length === 0
        ? "cumplido"
        : "con_actividad";

    return {
      registros,
      registrosConEdss,
      switches,
      cambiosDmt,
      intolerancias,
      intervalos,
      rmnTimeline,
      rmnActivasTotal,
      totalBrotes,
      lcrRealizada,
      bocEstado,
      neda3Estado,
      ejesActivos,
      soporte: [...new Set(registros.flatMap(r => r.soporte))].filter(Boolean)
    };
  }, [historiasRaw]);

  if (estaCargando) return <div className="flex justify-center items-center py-40"><RefreshCw className="animate-spin h-12 w-12 text-[#003e66]" /></div>;
  if (!paciente || !analisis) return <div className="p-20 text-center text-muted-foreground">Historias clínicas sin datos estructurados suficientes.</div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row justify-between items-start gap-4 border-b pb-6">
        <div>
          <h1 className="text-3xl font-bold text-[#003e66]">{formatNombre(paciente.nombre, paciente.dni)}</h1>
          <div className="flex flex-wrap items-center gap-2 mt-2">
            <span className="text-muted-foreground font-mono text-sm">
              DNI: <span className={privacyMode ? blurClass : ""}>{formatDni(paciente.dni)}</span>
            </span>
            {analisis.neda3Estado === "cumplido" && (
              <Badge className="bg-green-100 text-green-800 border-green-200 hover:bg-green-100">
                <ShieldCheck className="w-3.5 h-3.5 mr-1" /> NEDA-3 Cumplido
              </Badge>
            )}
            {analisis.neda3Estado === "con_actividad" && (
              <Badge className="bg-amber-100 text-amber-800 border-amber-200 hover:bg-amber-100">
                <AlertTriangle className="w-3.5 h-3.5 mr-1" /> Actividad: {analisis.ejesActivos.join(" · ")}
              </Badge>
            )}
            {analisis.lcrRealizada && (
              <Badge variant="outline" className="text-xs bg-slate-50">
                <FlaskConical className="w-3 h-3 mr-1 text-[#003e66]" /> BOC (LCR): {analisis.bocEstado}
              </Badge>
            )}
          </div>
        </div>
        <div className="flex gap-3">
          <Button variant="default" className="bg-[#003e66]" onClick={() => window.print()}><Download className="mr-2 h-4 w-4" /> Exportar Reporte</Button>
          <Button variant="outline" onClick={() => router.push("/analisis")}><ArrowLeft className="mr-2 h-4 w-4" /> Volver</Button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="border-t-4 border-t-blue-500 py-4 gap-2">
          <CardHeader className="pb-1 text-xs font-bold uppercase text-slate-500">Total Consultas</CardHeader>
          <CardContent className="text-3xl font-bold">{historiasRaw.length}</CardContent>
        </Card>
        <Card className="border-t-4 border-t-orange-500 py-4 gap-2">
          <CardHeader className="pb-1 text-xs font-bold uppercase text-slate-500">Switches de DMT</CardHeader>
          <CardContent className="text-3xl font-bold text-orange-600">{analisis.switches}</CardContent>
        </Card>
        <Card className="border-t-4 border-t-purple-500 py-4 gap-2">
          <CardHeader className="pb-1 text-xs font-bold uppercase text-slate-500">RMN Activas / Total</CardHeader>
          <CardContent>
            <div className="text-3xl font-bold text-purple-700">
              {analisis.rmnActivasTotal} <span className="text-lg text-slate-400 font-normal">/ {analisis.rmnTimeline.length}</span>
            </div>
          </CardContent>
        </Card>
        <Card className="border-t-4 border-t-red-500 py-4 gap-2">
          <CardHeader className="pb-1 text-xs font-bold uppercase text-slate-500">Brotes / Intolerancias</CardHeader>
          <CardContent>
            <div className="text-3xl font-bold text-red-600">
              {analisis.totalBrotes} <span className="text-base text-slate-400 font-normal">brotes ·</span> {analisis.intolerancias} <span className="text-base text-slate-400 font-normal">intol.</span>
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader><CardTitle className="text-lg flex items-center gap-2 text-slate-700"><TrendingUp className="h-5 w-5 text-[#003e66]" /> Evolución de Discapacidad (Curva EDSS)</CardTitle></CardHeader>
        <CardContent>
          {analisis.registrosConEdss.length > 0 ? (
            <div className="h-72"><ResponsiveContainer width="100%" height="100%"><LineChart data={analisis.registrosConEdss}><CartesianGrid strokeDasharray="3 3" vertical={false}/><XAxis dataKey="fecha" tick={{fontSize: 12}}/><YAxis domain={[0, 10]} ticks={[0, 2, 4, 6, 8, 10]}/><Tooltip/><Line type="stepAfter" dataKey="edss" stroke="#003e66" strokeWidth={4} dot={{r: 6, fill: "#003e66", strokeWidth: 2, stroke: "#fff"}}/></LineChart></ResponsiveContainer></div>
          ) : (
            <p className="text-center py-10 text-slate-400 italic">No se registraron valores numéricos de EDSS en las historias clínicas de este paciente.</p>
          )}
        </CardContent>
      </Card>

      {analisis.soporte.length > 0 && (
        <Card className="border-l-8 border-l-cyan-500 bg-cyan-50/20 shadow-md">
          <CardHeader>
            <CardTitle className="text-xl flex items-center gap-3 text-cyan-900">
              <Activity className="h-7 w-7 text-cyan-600" /> 
              Soporte, Síntomas y Rehabilitación
            </CardTitle>
            <p className="text-sm text-cyan-700 font-medium">Tratamientos complementarios detectados en el historial completo.</p>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap gap-3">
              {analisis.soporte.map((t) => (
                <Badge key={t} className="text-lg py-3 px-6 bg-white border-2 border-cyan-200 text-cyan-900 shadow-sm hover:scale-105 transition-transform duration-200 cursor-default">
                  {t}
                </Badge>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader><CardTitle className="text-lg flex items-center gap-2 text-slate-700"><Clock className="h-5 w-5 text-[#003e66]" /> Hitos de Progresión y Estabilidad</CardTitle></CardHeader>
        <CardContent>
          <Table>
            <TableHeader className="bg-slate-50"><TableRow><TableHead>Cambio EDSS</TableHead><TableHead>Duración</TableHead><TableHead>DMT en el periodo</TableHead></TableRow></TableHeader>
            <TableBody>
              {analisis.intervalos.length > 0 ? analisis.intervalos.map((int, i) => (
                <TableRow key={i}>
                  <TableCell className="font-bold"><div className="flex items-center gap-2">{int.severidad === 'empeoro' ? <AlertTriangle className="h-4 w-4 text-red-500"/> : <Check className="h-4 w-4 text-green-500"/>}{int.cambio}</div></TableCell>
                  <TableCell className="font-medium">{int.tiempo}</TableCell>
                  <TableCell className="text-sm italic text-slate-500">{int.medicacion}</TableCell>
                </TableRow>
              )) : (
                <TableRow><TableCell colSpan={3} className="text-center py-6 text-slate-400 italic">
                  {analisis.registrosConEdss.length === 0
                    ? "Sin mediciones numéricas de EDSS registradas para calcular progresión."
                    : "No se detectaron cambios numéricos en la escala EDSS durante el periodo analizado."}
                </TableCell></TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {analisis.cambiosDmt.length > 0 && (
        <Card>
          <CardHeader><CardTitle className="text-lg flex items-center gap-2 text-slate-700"><Pill className="h-5 w-5 text-orange-600" /> Cambios de Tratamiento (Switches DMT)</CardTitle></CardHeader>
          <CardContent>
            <Table>
              <TableHeader className="bg-slate-50">
                <TableRow>
                  <TableHead>Fecha</TableHead>
                  <TableHead>Cambio</TableHead>
                  <TableHead>Motivo</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {analisis.cambiosDmt.map((c, i) => (
                  <TableRow key={i}>
                    <TableCell className="text-slate-600 font-medium">{c.fecha}</TableCell>
                    <TableCell className="font-semibold text-slate-800">{c.de} → {c.a}</TableCell>
                    <TableCell className="text-sm text-slate-500">{c.motivo || "—"}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="text-lg flex items-center gap-2 text-slate-700">
            <BrainCircuit className="h-5 w-5 text-[#003e66]" /> Línea Temporal de Neuroimagen (RMN)
          </CardTitle>
        </CardHeader>
        <CardContent>
          {analisis.rmnTimeline.length > 0 ? (
            <Table>
              <TableHeader className="bg-slate-50">
                <TableRow>
                  <TableHead>Fecha</TableHead>
                  <TableHead>Estudio</TableHead>
                  <TableHead>Regiones</TableHead>
                  <TableHead>Actividad</TableHead>
                  <TableHead>Gadolinio (Gd)</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {analisis.rmnTimeline.map((rmn, idx) => (
                  <TableRow key={idx}>
                    <TableCell className="font-medium text-slate-600 whitespace-nowrap">{rmn.fecha}</TableCell>
                    <TableCell className="font-semibold text-slate-800">{rmn.tipo}</TableCell>
                    <TableCell>
                      {rmn.regiones.length > 0 ? (
                        <div className="flex flex-wrap gap-1">
                          {rmn.regiones.map((reg) => (
                            <Badge key={reg} variant="outline" className="text-[11px] font-normal capitalize">{reg}</Badge>
                          ))}
                        </div>
                      ) : (
                        <span className="text-xs text-muted-foreground">—</span>
                      )}
                    </TableCell>
                    <TableCell>
                      {rmn.esActiva ? (
                        <Badge variant="destructive" className="text-xs">Activa</Badge>
                      ) : rmn.actividad ? (
                        <Badge className="bg-green-100 text-green-800 border-green-200 hover:bg-green-100 text-xs">{rmn.actividad}</Badge>
                      ) : (
                        <span className="text-xs text-muted-foreground">No reportada</span>
                      )}
                    </TableCell>
                    <TableCell>
                      {rmn.esCaptante ? (
                        <Badge className="bg-amber-100 text-amber-800 border-amber-200 hover:bg-amber-100 text-xs">Captante (+)</Badge>
                      ) : rmn.gd ? (
                        <Badge variant="secondary" className="text-xs">{rmn.gd}</Badge>
                      ) : (
                        <span className="text-xs text-muted-foreground">—</span>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : (
            <p className="text-center py-8 text-slate-400 italic">No se registraron estudios de RMN en las historias de este paciente.</p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle className="text-lg flex items-center gap-2 text-slate-700"><Pill className="h-5 w-5 text-[#003e66]" /> Histórico Detallado de Inmunomoduladores (DMT)</CardTitle></CardHeader>
        <CardContent>
          <Table>
            <TableHeader className="bg-slate-50">
              <TableRow>
                <TableHead>Fármaco y Dosis</TableHead>
                <TableHead>Esquema</TableHead>
                <TableHead>Fecha</TableHead>
                <TableHead className="text-center">EDSS</TableHead>
                <TableHead>Actividad Clínica</TableHead>
                <TableHead>Estado</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {analisis.registros.map((reg, i) => (
                <TableRow key={i}>
                  <TableCell className="font-semibold text-slate-800">{reg.dmtFull}</TableCell>
                  <TableCell className="text-xs font-mono text-slate-500">{reg.esquema}</TableCell>
                  <TableCell className="text-slate-600">{reg.fecha}</TableCell>
                  <TableCell className="text-center font-bold text-[#003e66]">{reg.edss !== null ? reg.edss.toFixed(1) : "—"}</TableCell>
                  <TableCell>
                    <div className="flex flex-wrap gap-1">
                      {reg.broteEnConsulta && (
                        <Badge variant="destructive" className="text-[11px]">Brote</Badge>
                      )}
                      {reg.rmnActivaEnConsulta && (
                        <Badge className="bg-amber-100 text-amber-800 border-amber-200 hover:bg-amber-100 text-[11px]">RMN Activa</Badge>
                      )}
                      {!reg.broteEnConsulta && !reg.rmnActivaEnConsulta && (
                        <span className="text-xs text-muted-foreground">Estable</span>
                      )}
                    </div>
                  </TableCell>
                  <TableCell>
                    <Badge
                      variant={!reg.tolerancia || normalizarTexto(reg.estadoDmt || "") === "suspendido" ? "destructive" : "secondary"}
                      className="font-bold"
                    >
                      {!reg.tolerancia ? "Intolerancia" : (reg.estadoDmt || "Tolerado")}
                    </Badge>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}

export default function PaginaDetalleAnalisis() {
  return (
    <MedicalLayout currentPage="analisis">
      <Suspense fallback={<div className="p-20 text-center"><RefreshCw className="animate-spin inline mr-2 text-[#003e66]"/>Procesando datos clínicos...</div>}>
        <DetalleAnalisisContent />
      </Suspense>
    </MedicalLayout>
  )
}