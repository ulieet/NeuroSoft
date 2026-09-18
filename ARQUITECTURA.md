# Arquitectura del Sistema NeuroSoft

Sistema Integral de Gestión de Historias Clínicas con Extracción Automática NLP para Neurología.

- **Repositorio Oficial:** [https://github.com/ulieet/NeuroSoft](https://github.com/ulieet/NeuroSoft)
- **Marco Académico:** Proyecto Final para la materia Seminario Integrador — Habilitación profesional del título de Analista en Sistemas de Información.

---

## 1. Visión General del Sistema

NeuroSoft es una plataforma web desarrollada para profesionales del sector neurológico, diseñada para resolver la problemática de la digitalización, estandarización y análisis longitudinal de historias clínicas heterogéneas.

### Principales Objetivos:
1. **Ingestión masiva y flexible**: Importación de documentos en formatos diversos (.docx, .doc, .pdf y JSON estructurado).
2. **Extracción NLP Simbólico**: Procesamiento semántico determinista sin alucinaciones, extrayendo datos clínicos críticos (diagnósticos CIE-10, tratamientos DMT, escalas de discapacidad EDSS, estudios de laboratorio y bandas oligoclonales en LCR).
3. **Deduplicación inteligente**: Identificación de pacientes y unificación de antecedentes clínicos.
4. **Analítica y Reportes**: Generación de métricas estadísticas y exportación de reportes clínicos para toma de decisiones médicas.

---

## 2. Modelo Entidad-Relación (DER) y Estructura de Datos

El diseño del modelo de datos está orientado a la trazabilidad clínica y a la evolución temporal del paciente neurológico.

```mermaid
erDiagram
    PACIENTE ||--o{ HISTORIA_CLINICA : "posee"
    HISTORIA_CLINICA ||--o{ MEDICAMENTO : "prescribe"
    HISTORIA_CLINICA ||--o{ ESTUDIO_COMPLEMENTARIO : "incluye"

    PACIENTE {
        int id PK
        string nombre
        string apellido
        string dni
        string fechaNacimiento
        string sexo
        string obraSocial
        string numeroAfiliado
        string fechaRegistro
    }

    HISTORIA_CLINICA {
        int id PK
        int pacienteId FK
        string fecha
        string diagnostico
        string codigoDiagnostico
        string formaEvolutiva
        float escalaEDSS
        string estado
        string medico
        string motivoConsulta
        string anamnesis
        string evolucion
    }

    MEDICAMENTO {
        string droga
        string molecula
        string dosis
        string frecuencia
        boolean tolerancia
    }

    ESTUDIO_COMPLEMENTARIO {
        boolean puncionLumbar
        boolean examenLCR
        string texto
    }
```

---

## 3. Arquitectura Backend (FastAPI)

El backend implementa una Clean Architecture modular:

- **API Routers**: Exposición de endpoints RESTful para pacientes, historias clínicas, procesamiento de archivos y reportes.
- **Schemas Pydantic**: Validación estricta en tiempo de ejecución tanto para peticiones como para respuestas.
- **Service Layer**: Lógica de negocio, deduplicación y consolidación de antecedentes.
- **Parsing & NLP Engine**: Algoritmos de segmentación léxica, expresiones regulares compiladas y diccionarios terminológicos neurológicos.
- **Persistencia**: Almacenamiento estructurado en JSON de alto rendimiento, optimizado para portabilidad y bajo consumo de recursos sin dependencia de servidores SQL externos en despliegues ligeros.

---

## 4. Pipeline de Procesamiento NLP

```mermaid
flowchart LR
    A["Documento Clínico (.docx / .pdf)"] --> B["Normalización Canónica de Texto"]
    B --> C["Clasificación de Arquetipo"]
    C --> D["Segmentación de Secciones (Anamnesis, Tratamiento, LCR)"]
    D --> E["Extracción Determinista de Entidades"]
    E --> F["Validación con Schemas Pydantic"]
    F --> G["Persistencia y Notificación al Frontend"]
```

---

## 5. Arquitectura Frontend (Next.js)

- **Framework**: Next.js con App Router.
- **Tipado**: TypeScript estricto con interfaces unificadas con el backend.
- **Estilos e Interfaz**: Tailwind CSS y componentes primitivos Shadcn UI / Radix.
- **Módulos Principales**:
  - Dashboard analítico general.
  - Importador por lotes con feedback en tiempo real.
  - Gestión integral y ficha detallada de pacientes.
  - Visualizador y editor de historias clínicas procesadas.
  - Generador de reportes estadísticos y gráficos de progresión de patologías.
