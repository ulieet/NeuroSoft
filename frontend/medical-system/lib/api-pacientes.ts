
const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface PacienteBackend {
  id: string; 
  nombre: string;
  dni: string;
  fecha_nacimiento: string | null;
  sexo?: "F" | "M" | null;
  sexo_origen?: "confirmado" | "presunto" | null;
  obra_social: string | null;
  nro_afiliado: string | null;
  ultima_actualizacion?: string;
  observaciones?: string;
}

export interface HistoriaBackend {
  id: string;
  fecha_consulta: string | null;
  diagnostico: string | null;
  estado: string;
  medico: string | null;
}


export async function getPacientes(): Promise<PacienteBackend[]> {
  try {
    const res = await fetch(`${API_URL}/pacientes`, { cache: "no-store" });
    if (!res.ok) return [];
    const data = await res.json();
    return data.items || [];
  } catch (error) {
    console.error("Error conectando al backend:", error);
    return [];
  }
}

export async function getPaciente(id: string): Promise<PacienteBackend | null> {
  if (!id || !id.trim()) return null;
  try {
    const res = await fetch(`${API_URL}/pacientes/${encodeURIComponent(id.trim())}`, { cache: "no-store" });
    if (!res.ok) return null;
    return await res.json();
  } catch (error) {
    return null;
  }
}

export function normalizarDni(dni?: string | null): string {
  return (dni || "").replace(/\D/g, "");
}

export async function getHistoriasDePaciente(idPaciente: string): Promise<HistoriaBackend[]> {
  try {
    const idBuscado = normalizarDni(idPaciente);
    if (!idBuscado) return [];

    const res = await fetch(`${API_URL}/historias?dni=${encodeURIComponent(idBuscado)}`, { cache: "no-store" });
    if (!res.ok) return [];
    
    const data = await res.json();
    const todasLasHistorias = data.items || [];

    return todasLasHistorias.filter((h: any) => {
       const dniHistoria = h.paciente?.dni ?? h.paciente?.id ?? "";
       return normalizarDni(dniHistoria) === idBuscado;
    }).map((h: any) => ({
      id: h.id,
      fecha_consulta: h.fecha_consulta,
      diagnostico: h.diagnostico,
      estado: h.estado,
      medico: "Dr. Automático" 
    }));

  } catch (error) {
    return [];
  }
}


export async function eliminarPacienteRemoto(id: string): Promise<boolean> {
  try {
    const res = await fetch(`${API_URL}/pacientes/${id}`, {
      method: 'DELETE',
    });
    return res.ok;
  } catch (error) {
    console.error("Error al eliminar paciente:", error);
    return false;
  }
}



export async function updatePaciente(id: string, data: Partial<PacienteBackend>): Promise<boolean> {
  try {
    const res = await fetch(`${API_URL}/pacientes/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return res.ok;
  } catch (error) {
    return false;
  }
}



export async function fusionarPacientes(idOrigen: string, idDestino: string): Promise<boolean> {
  try {
    const res = await fetch(
      `${API_URL}/pacientes/${encodeURIComponent(idOrigen)}/fusionar/${encodeURIComponent(idDestino)}`,
      { method: "POST" }
    );
    return res.ok;
  } catch (error) {
    console.error("Error fusionando pacientes:", error);
    return false;
  }
}

export async function createPaciente(data: Partial<PacienteBackend>): Promise<PacienteBackend | null> {
  try {
    const res = await fetch(`${API_URL}/pacientes`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!res.ok) return null;
    return await res.json();
  } catch (error) {
    console.error("Error creating paciente:", error);
    return null;
  }
}









