# Arquitectura del Sistema NeuroDatAR

Sistema Integral de Gestión de Historias Clínicas con Extracción Automática NLP para Neurología.

- **Repositorio Oficial:** [https://github.com/ulieet/NeuroSoft](https://github.com/ulieet/NeuroSoft)
- **Marco Académico:** Proyecto Final para la materia Seminario Integrador — Habilitación profesional del título de Analista en Sistemas de Información.

---

## 1. Visión General del Sistema

NeuroDatAR es una plataforma web desarrollada para profesionales del sector neurológico, diseñada para resolver la problemática de la digitalización, estandarización y análisis longitudinal de historias clínicas heterogéneas.

### Principales Objetivos:
1. **Ingestión masiva y flexible**: Importación de documentos en formatos diversos (.docx con párrafos y tablas, .doc, .pdf y JSON estructurado).
2. **Extracción NLP Simbólico**: Procesamiento semántico determinista sin alucinaciones, extrayendo datos clínicos críticos (diagnósticos CIE-10 y presuntivos, tratamientos DMT activos vs. suspendidos, escalas de discapacidad EDSS, neuroimagen RMN con actividad/gadolinio, estudios de laboratorio y bandas oligoclonales en LCR).
3. **Validación por Excepción y Deduplicación Inteligente**: Auto-validación de historias completas (Nombre, DNI, Fecha y Diagnóstico) y marcado de `alertas_validacion` solo en documentos incompletos; vinculación secundaria automática por Nº de afiliado/nombre y resolución en bloque al asignar DNI.
4. **Analítica Longitudinal y Reportes**: Línea temporal integral por paciente (EDSS, RMN, brotes, BOC, switches DMT, NEDA-3 individual) y reportes generales de cohorte (NEDA-3 con desglose, ARR, tiempo a EDSS 6.0, actividad RMN bianual y estimación offline de género con `gender-guesser`).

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

El backend implementa una arquitectura modular por capas con tolerancia a fallos:

- **API Routers (`app/api/`)**: Exposición de endpoints RESTful para pacientes, historias clínicas, importaciones individuales/por lote, reportes y perfiles médicos.
- **Service Layer (`app/services/`)**: Lógica de negocio (`patient_service.py`, `report_service.py`, `profile_service.py`, `feedback_analyzer.py`, `eval_service.py`) y abstracción de persistencia (`storage_service.py`).
- **Parsing & NLP Engine (`nlp_service.py`, `app/utils/`)**: Pipeline en capas (Capa 0 de extracción física con `pdfplumber`/`python-docx`/`antiword`, Capa 0.5 de normalización documental y aislamiento de cabecera en `document_normalizer.py`, y Capa 1 determinista con expresiones regulares compiladas y diccionario neurológico; soporte opcional de Ollama local `qwen2.5:3b` desactivado por defecto).
- **Persistencia Híbrida (PostgreSQL + `JSONB` con Fallback JSON)**:
  - **Modo Principal (SQL Híbrido — `app/db/`)**: Cuando `DATABASE_URL` apunta a PostgreSQL (`postgres:15`) y la base está accesible, utiliza **SQLAlchemy** con un modelo híbrido:
    - **Columnas relacionales fijas** para integridad referencial, llaves únicas e índices rápidos (`pacientes.id` = `clean_dni`, `historias_clinicas.paciente_id` FK con `ON DELETE CASCADE`, `dedup_key` `UNIQUE`, `estado`, `fecha_consulta`).
    - **Columnas `JSONB` (con índices `GIN`)** para almacenar `borrador`, `validada`, `extra_payload` y `payload` de jobs. Esto permite que el extractor NLP evolucione y agregue campos nuevos sin requerir migraciones rígidas (`ALTER TABLE`) ni romper historias previas.
  - **Modo Fallback Offline (`./backend/data/`)**: Si `DATABASE_URL` no está definido o PostgreSQL no responde, `storage_service.py` opera automáticamente sobre archivos `.json` locales (`./data/pacientes/`, `./data/historias/`, `./data/jobs/`), manteniendo el sistema 100% operativo en entornos sin Docker/SQL.
  - **Archivos físicos**: Los `.doc`, `.docx` y `.pdf` originales se conservan en `./backend/uploads/` y la base guarda únicamente la referencia (`nombre_archivo`).

### ¿Por qué PostgreSQL + `JSONB` en NeuroDatAR?
1. **Integridad clínica y ACID**: Garantiza transacciones seguras en validaciones concurrentes, borrado en cascada de historias al eliminar un paciente y deduplicación atómica (`UNIQUE dedup_key`).
2. **Consultas rápidas sin escaneo de disco**: Evita recorrer todos los archivos `.json` con `os.listdir()` al listar historias, chequear duplicados o generar estadísticas globales.
3. **Flexibilidad ante la heterogeneidad del NLP**: `JSONB` absorbe variaciones estructurales y nuevos campos clínicos extraídos sin frenar el desarrollo del extractor.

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

---

## 6. Endpoints de la API Backend

| Módulo | Método y Ruta | Descripción |
| :--- | :--- | :--- |
| **Estado** | `GET /` y `GET /health` | Verifica estado del servidor y reporta `persistence_mode` (`postgresql_jsonb` o `json_files_fallback`). |
| **Importaciones** | `POST /importaciones/historias` | Sube un `.doc`/`.docx`/`.pdf`, ejecuta NLP preservando `original_filename`, vincula/actualiza paciente, valida `dedup_key` (`409` si existe) y aplica **Validación por Excepción** (`validada` si está completa, `pendiente_validacion` con `alertas_validacion` si faltan datos críticos). |
| **Importaciones** | `POST /importaciones/lote` | Recibe múltiples archivos o `.zip` y procesa el lote en segundo plano (`BackgroundTasks`) con Validación por Excepción, devolviendo un `job_id`. |
| **Importaciones** | `GET /importaciones/job/{job_id}` | Consulta progreso y resultados (`processed`, `successful`, `failed`, `errors`) de un job. |
| **Historias** | `GET /historias` | Lista el resumen de historias clínicas (soporta `?dni=` y `?include_data=true` para consulta longitudinal en 1 petición, incluyendo `diagnostico_presunto`, `edss` y `alertas_validacion`). |
| **Historias** | `POST /historias` | Crea una historia clínica manualmente. |
| **Historias** | `GET /historias/{id_historia}` | Obtiene la historia clínica completa. |
| **Historias** | `GET /historias/{id_historia}/borrador` | Obtiene `borrador` y `validada` para la pantalla de revisión. |
| **Historias** | `PATCH /historias/{id_historia}/validacion` | Guarda datos corregidos como `validada`, actualiza el maestro de pacientes y vincula en bloque otras historias sin DNI del mismo paciente. |
| **Historias** | `POST /historias/validacion-masiva` | Aprueba en lote todas las historias pendientes usando su borrador. |
| **Historias** | `GET /historias/{id_historia}/archivo` | Descarga el documento original almacenado en `./uploads/`. |
| **Historias** | `DELETE /historias/{id_historia}` | Elimina una historia y su archivo físico asociado. |
| **Historias** | `DELETE /historias` | Reinicia el sistema eliminando historias, pacientes, jobs y uploads. |
| **Pacientes** | `GET /pacientes` | Lista todos los pacientes maestros. |
| **Pacientes** | `GET /pacientes/{id_paciente}` | Obtiene el detalle de un paciente por ID (`clean_dni`). |
| **Pacientes** | `POST /pacientes` | Registra un paciente manualmente. |
| **Pacientes** | `PUT /pacientes/{id_paciente}` | Actualiza los datos de un paciente. |
| **Pacientes** | `DELETE /pacientes/{id_paciente}` | Eliminación en cascada del paciente y todas sus historias asociadas. |
| **Pacientes** | `POST /pacientes/{id_origen}/fusionar/{id_destino}` | Fusiona un paciente duplicado en otro existente reasignando sus historias y completando campos vacíos. |
| **Reportes** | `GET /reportes/general` | Calcula estadísticas globales de cohorte (NEDA-3, ARR, BOC, RMN, uso de DMT). |
| **Médicos** | `GET /medicos/{medico_id}/perfil` | Obtiene el perfil activo de reglas del médico. |
| **Médicos** | `GET /medicos/{medico_id}/feedback` | Devuelve eventos crudos de correcciones registradas al validar. |
| **Médicos** | `GET /medicos/{medico_id}/sugerencias` | Genera reporte de sugerencias de reglas (solo lectura). |
| **Médicos** | `POST /medicos/{medico_id}/sugerencias/aprobar` | Aprueba una sugerencia y versiona el perfil activo. |
| **Médicos** | `GET /medicos/{medico_id}/historial` | Auditoría de cambios del perfil médico. |
| **Médicos** | `POST /medicos/{medico_id}/evaluar` | Evaluación A/B (sin perfil vs. con perfil activo) sobre un documento. |
