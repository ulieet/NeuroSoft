<p align="center">
  <img src="frontend/medical-system/public/logo-neurodatar.png" alt="NeuroDatAR" width="240" />
</p>

# NeuroDatAR

**Sistema Integral de Gestión de Historias Clínicas Neurológicas con Extracción Automática NLP y Analítica Clínica.**

NeuroDatAR es una plataforma web full-stack diseñada para profesionales de neurología (con foco en Esclerosis Múltiple y enfermedades desmielinizantes) que permite digitalizar historias clínicas heterogéneas (`.doc`, `.docx`, `.pdf`, `.zip`), extraer automáticamente datos clínicos estructurados sin alucinaciones, validar por excepción y generar análisis longitudinales y estadísticas de cohorte.

---

## ✨ Funcionalidades Principales

- **Ingestión Individual y por Lotes (`.doc`, `.docx`, `.pdf`, `.zip`)**: Carga mediante *Drag & Drop* con procesamiento en segundo plano (`BackgroundTasks`), **monitor global de progreso** visible en la barra lateral y superior mientras navegás por la app, notificación toast al finalizar, descarga del archivo físico original y deduplicación automática (`dedup_key`).
- **Extractor NLP Simbólico en Capas**: Pipeline determinista sin dependencia de APIs pagas que extrae datos filiatorios, fecha de consulta, diagnóstico (CIE-10 y presuntivo con descarte de marcadores genéricos), forma evolutiva, escala **EDSS**, tratamientos modificadores de la enfermedad (**DMT** activos y suspendidos con motivos de cambio), tratamientos de soporte, **RMN** (lesiones, gadolinio, actividad, atrofia) y **LCR / Bandas Oligoclonales (BOC)**. Incluye soporte opcional para Ollama local (`qwen2.5:3b`) desactivado por defecto.
- **Validación por Excepción e Integridad Clínica**: Las historias con Nombre, DNI, Fecha y Diagnóstico completos se auto-validan al importarse; únicamente quedan pendientes aquellas con `alertas_validacion` específicas. Incluye validación individual (preservando RMNs, BOC y estado de DMT al editar), validación masiva, vinculación secundaria segura (con chequeo de compatibilidad de nombre/nacimiento) y protección `409 Conflict` ante DNI duplicados o conflictivos.
- **Modo Privacidad / Anonimización (Ley 25.326)**: Interruptor global en la barra superior que reemplaza nombres por códigos consistentes (`Paciente #XXXX`), enmascara y aplica *blur* a DNI/afiliado/nacimiento, sanitiza texto libre y nombres de archivo en importación, y bloquea descargas de documentos originales y formularios de edición manteniendo intactas todas las métricas clínicas y evoluciones.
- **Gestión Maestra de Pacientes**: Alta, edición, listado con filtros, perfil 360°, inferencia/confirmación de género offline (`gender-guesser`), **fusión de pacientes duplicados** y borrado en cascada.
- **Análisis Longitudinal por Paciente (`/analisis`)**: Evolución de la escala EDSS, línea temporal de neuroimagen (RMN), brotes clínicos, historial y switches de DMT, estado BOC y cálculo de NEDA-3 individual.
- **Reportes Generales de Cohorte (`/reportes`)**: Dashboard estadístico en tiempo real con **NEDA-3** desglosado (RMN, brotes, EDSS), **ARR** (tasa anualizada de brotes), tiempo a EDSS 6.0, porcentaje de BOC positivas, actividad RMN bianual, uso y motivos de cambio de DMT, tratamientos de soporte y análisis estratificado por género (incluyendo mujeres en edad fértil).
- **Dashboard con Alertas Clínicas (`/`)**: Resumen global en tiempo real y detección de pacientes con señales recientes de actividad en RMN, progresión EDSS, brotes o múltiples cambios de DMT.
- **Entorno de Demostración Seguro**: Generador de dataset sintético con evolución longitudinal (`backend/scripts/generar_demo.py`), documentos `.docx` de prueba (`backend/demo_docs/`) y alternador seguro Demo ↔ Real (`Cambiar_Modo_Demo.bat` / `modo_demo.py`) que resguarda los datos reales sin modificarlos.
- **Tolerancia a Fallos (Arquitectura Híbrida)**:
  - **Backend**: PostgreSQL 15 + `JSONB` (con índices `GIN`) y fallback automático a archivos `.json` locales si la base no está disponible.
  - **Frontend**: Cliente API con timeout y fallback transparente a `localStorage` cuando el backend está offline.

---

## 🛠️ Stack Tecnológico

| Capa | Tecnologías |
| :--- | :--- |
| **Frontend** | Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS 4, Shadcn/UI (Radix), Recharts, Lucide React |
| **Backend** | Python, FastAPI, Uvicorn, Pydantic, SQLAlchemy (`psycopg2-binary`) |
| **Lectura y NLP** | `python-docx`, `pdfplumber`, `antiword` (para `.doc`), `gender-guesser`, motor determinista por reglas (+ Ollama opcional) |
| **Base de Datos** | PostgreSQL 15 (columnas relacionales + `JSONB` con índices `GIN`) / Fallback a JSON locales |
| **Infraestructura** | Docker & Docker Compose |

---

## 📁 Estructura del Repositorio

```text
.
├── backend/                          # API FastAPI, motor NLP, persistencia híbrida y utilidades
│   ├── app/
│   │   ├── api/                      # Routers: historias, importaciones, pacientes, reportes
│   │   ├── db/                       # Configuración SQLAlchemy y modelos relacionales + JSONB
│   │   ├── services/                 # storage_service, nlp_service, patient_service, report_service
│   │   ├── utils/                    # extract_text, document_normalizer, patterns, normalize, gender, validators
│   │   └── main.py                   # Punto de entrada FastAPI (lifespan, CORS, /health)
│   ├── data/                         # Fallback JSON local (historias, pacientes, jobs)
│   ├── demo_docs/                    # Documentos .docx sintéticos listos para demostrar importación en vivo
│   ├── scripts/                      # generar_demo.py y modo_demo.py (switch seguro Demo <-> Real)
│   ├── tests/                        # Pruebas automatizadas de almacenamiento híbrido
│   ├── tools/                        # Suites de regresión (20/20), auditoría por lote y migración JSON -> PostgreSQL
│   ├── uploads/                      # Documentos originales subidos (.doc, .docx, .pdf)
│   ├── Dockerfile
│   └── README-Back.md                # Documentación detallada del backend
│
├── frontend/
│   └── medical-system/               # Aplicación web Next.js (App Router)
│       ├── app/
│       │   ├── page.tsx              # Dashboard principal y alertas clínicas
│       │   ├── pacientes/            # Listado, alta, edición, perfil 360° y fusión de duplicados
│       │   ├── historias/            # Listado, filtros avanzados, importación, detalle, edición y alta manual
│       │   ├── analisis/             # Panel de progresión longitudinal por paciente
│       │   ├── reportes/             # Analítica global de cohorte y gráficos Recharts
│       │   ├── layout.tsx            # Layout raíz, proveedores globales (Privacidad, Importación, Diálogos)
│       │   ├── loading.tsx           # Indicador global de carga entre rutas
│       │   └── globals.css           # Estilos globales y tema Tailwind/Shadcn
│       ├── components/               # MedicalLayout, PrivacyProvider, ImportJobProvider, diálogos y UI (Shadcn)
│       ├── hooks/                    # Hooks reutilizables (use-mobile, use-pacientes-listado, use-toast)
│       ├── lib/                      # Clientes API, almacen-datos (fallback), privacy, validaciones y catálogos
│       ├── public/                   # Logo/favicon de NeuroDatAR y datos de respaldo offline
│       ├── Dockerfile
│       └── package.json
│
├── docker-compose.yml                # Orquestación de PostgreSQL 15 + Backend + Frontend
├── Iniciar_NeuroSoft.bat             # Script de arranque rápido con Docker en Windows
├── Iniciar_NeuroSoft_Local.bat       # Script de arranque local en Windows (sin Docker)
├── Cambiar_Modo_Demo.bat             # Menú interactivo en Windows para alternar entorno Demo / Real
└── ARQUITECTURA.md                   # Diseño de arquitectura, DER y pipeline NLP
```

---

## 🌐 Endpoints Principales del Backend

El backend expone su API REST en `http://localhost:8000` (documentación interactiva Swagger disponible en `/docs`):

| Módulo | Endpoints |
| :--- | :--- |
| **Estado** | `GET /`, `GET /health` *(informa `persistence_mode`: `postgresql_jsonb` o `json_files_fallback`)* |
| **Importaciones** | `POST /importaciones/historias`, `POST /importaciones/lote`, `GET /importaciones/job/{job_id}` |
| **Historias** | `GET /historias`, `POST /historias`, `GET /historias/{id}`, `GET /historias/{id}/borrador`, `PATCH /historias/{id}/validacion`, `POST /historias/validacion-masiva`, `GET /historias/{id}/archivo`, `DELETE /historias/{id}`, `DELETE /historias` |
| **Pacientes** | `GET /pacientes`, `GET /pacientes/{id}`, `POST /pacientes`, `PUT /pacientes/{id}`, `DELETE /pacientes/{id}`, `POST /pacientes/{id_origen}/fusionar/{id_destino}` |
| **Reportes** | `GET /reportes/general` |

---

## 🚀 Puesta en Marcha

### Opción 1: Con Docker Compose (Recomendado)

Levanta **PostgreSQL 15**, **Backend FastAPI** y **Frontend Next.js** listos para usar:

```bash
docker compose up --build
```

> En Windows también podés iniciar la pila ejecutando `Iniciar_NeuroSoft.bat` con Docker Desktop abierto.

Una vez levantados los servicios:
- **Frontend (NeuroDatAR):** http://localhost:3000
- **Backend API:** http://localhost:8000
- **Swagger / OpenAPI:** http://localhost:8000/docs
- **PostgreSQL:** `localhost:5432` (base `neuroclinic`, usuario/clave `postgres`)

---

### Opción 2: Desarrollo Local (sin Docker)

> En Windows podés iniciar **Backend + Frontend automáticamente** con doble clic en `Iniciar_NeuroSoft_Local.bat` (crea el entorno virtual e instala dependencias si faltan y abre `http://localhost:3000`).

O manualmente paso a paso:

#### 1. Backend (FastAPI)

```bash
cd backend
python -m venv venv
# Windows (PowerShell): .\venv\Scripts\Activate.ps1
# Windows (CMD):        venv\Scripts\activate.bat
# Linux / macOS:        source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

> Si no configurás `DATABASE_URL` (ver `backend/.env.example`), el backend funcionará automáticamente en modo fallback usando `./backend/data/`. Para archivos `.doc` antiguos se requiere `antiword` instalado en el sistema (ya incluido en el `Dockerfile`).

#### 2. Frontend (Next.js)

En otra terminal:

```bash
cd frontend/medical-system
npm install
npm run dev
```

Por defecto el frontend se conecta a `http://localhost:8000` (configurable mediante `NEXT_PUBLIC_API_URL`).

#### 3. Migración de JSON locales a PostgreSQL (Opcional)

Si ya cargaste historias en modo JSON local y luego levantás PostgreSQL:

```bash
cd backend
python tools/migrate_json_to_postgres.py
```

---

## 📚 Documentación Adicional

- [Documentación del Backend](backend/README-Back.md)
- [Arquitectura del Sistema](ARQUITECTURA.md)
