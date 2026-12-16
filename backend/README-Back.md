# Backend - NeuroDatAR

**NeuroDatAR — Backend de Procesamiento de Historias Clínicas y NLP**

---

## 🛠️ Arquitectura Real del Sistema

El backend de **NeuroDatAR** está desarrollado en **Python (FastAPI)** y sigue una arquitectura desacoplada orientada a resiliencia, precisión clínica e independencia de servicios externos pagos:

1. **Persistencia Híbrida (PostgreSQL + `JSONB` con Fallback Automático a JSON Local)**:
   * **Modo PostgreSQL (`postgresql_jsonb`)**: Cuando `DATABASE_URL` apunta a PostgreSQL (`postgres:15`) y la base está accesible, `app/db/` y `storage_service.py` persisten mediante **SQLAlchemy** combinando:
     * **Columnas relacionales fijas** (`pacientes.id` = `clean_dni`, `historias_clinicas.paciente_id` FK con `ON DELETE CASCADE`, `dedup_key` `UNIQUE`, `estado`, `fecha_consulta`).
     * **Columnas `JSONB` indexadas con `GIN`** (`borrador`, `validada`, `extra_payload`, `payload` de jobs), permitiendo que el extractor NLP agregue o ajuste campos sin migrar tablas constantemente.
   * **Modo Fallback (`json_files_fallback`)**: Si `DATABASE_URL` no está configurado o PostgreSQL está offline, el backend cae automáticamente a archivos `.json` locales en `./backend/data/pacientes/{clean_dni}.json`, `./backend/data/historias/{id}.json` y `./backend/data/jobs/{job_id}.json`.
   * **Archivos físicos**: Los documentos originales (`.doc`, `.docx`, `.pdf`) se conservan en `./backend/uploads/`.

2. **Procesamiento NLP en Capas (`nlp_service.py`)**:
   * **Modo por defecto (`use_ollama=False`)**: Pipeline determinista y veloz sin alucinaciones:
     * **Capa 0 (`extract_text.py`)**: Lectura física según extensión (`pdfplumber` para `.pdf`, `python-docx` para `.docx`, `antiword` vía `subprocess` para `.doc` antiguos).
     * **Capa 0.5 (`document_normalizer.py`)**: Reconstrucción de cortes de línea, aislamiento de cabecera administrativa (primeras 15 líneas) y normalización textual.
     * **Perfiles por médico (`profile_service.py`)**: Reglas aprobadas por `medico_id`.
     * **Capa 1 (`nlp_service.py`, `patterns.py`, `normalize.py`)**: Segmentación de secciones y extracción con *scope* local de diagnóstico CIE-10, forma evolutiva, EDSS, tratamientos DMT/soporte y estudios (RMN, LCR/BOC, potenciales evocados, laboratorios).
   * **Modo Ollama opcional (`use_ollama=True`)**: Puede delegar en una instancia local de Ollama (`http://localhost:11434`, modelo `qwen2.5:3b`) con fallback automático al motor determinista.

3. **Validación por Excepción, Vinculación Secundaria y Deduplicación**:
   * **Triaje de calidad (`evaluate_quality_alerts`)**: al importar, las historias con Nombre, DNI, Fecha y Diagnóstico (o presunto) completos se auto-validan (`estado: "validada"`, `auto_validada: true`); solo quedan en `pendiente_validacion` las historias con `alertas_validacion` específicas (`Falta DNI`, `Falta fecha`, `Falta diagnóstico`, `Falta nombre`).
   * **Vinculación secundaria y en bloque (`patient_service.resolve_dni_from_master`)**: historias sin DNI se vinculan automáticamente por Nº de afiliado o coincidencia unívoca de nombre, y al completar un DNI en `PATCH /historias/{id}/validacion` se resuelven en bloque las demás historias pendientes del mismo paciente.
   * **Deduplicación**: clave única (`dedup_key`) basada en DNI, fecha de consulta y hash corto del texto original (`UNIQUE` en PostgreSQL / verificación en `storage_service.py` en modo JSON).

4. **Gestión de Pacientes y Analítica de Cohorte (`patient_service.py`, `report_service.py`)**:
   * **Fusión de pacientes duplicados (`POST /pacientes/{id_origen}/fusionar/{id_destino}`)**: reasigna todas las historias del paciente origen al destino, completa campos vacíos sin pisar datos confirmados y elimina el duplicado maestro.
   * **Detección de género offline (`app/utils/gender.py`)**: resuelve género confirmado o presunto mediante `gender-guesser` sin pisar valores ya confirmados.
   * **Analítica de cohorte (`report_service.py`)**: separa la subcohorte de Esclerosis Múltiple (`G35` / CIS), calcula **NEDA-3 con desglose** (RMN reciente $\le 18$ meses, brotes y progresión EDSS), **ARR**, **tiempo a EDSS 6.0**, **actividad RMN bianual** deduplicada por paciente, **alertas clínicas recientes** y **análisis estratificado por género** (incluyendo mujeres en edad fértil).

---

## 📁 Estructura del Backend

```
backend/
├── app/
│   ├── api/
│   │   ├── historias.py        # CRUD y validación individual/masiva de historias
│   │   ├── importaciones.py    # Subida individual y por lote (ZIP/múltiples) con jobs
│   │   ├── medicos.py          # Perfiles por médico, feedback, sugerencias y eval A/B
│   │   ├── pacientes.py        # CRUD maestro de pacientes (borrado en cascada y fusión de duplicados)
│   │   └── reportes.py         # Estadísticas globales de cohorte (/reportes/general)
│   │
│   ├── db/
│   │   ├── database.py         # Motor SQLAlchemy, detección de disponibilidad y sesiones
│   │   └── models.py           # Modelos relacionales + JSONB (Paciente, Historia, Job)
│   │
│   ├── services/
│   │   ├── storage_service.py  # Capa unificada PostgreSQL+JSONB / fallback archivos JSON
│   │   ├── nlp_service.py      # Motor de NLP en capas (+ Ollama opcional)
│   │   ├── patient_service.py  # Lógica de negocio maestro de pacientes
│   │   ├── report_service.py   # Agregación y cálculo de métricas clínicas (NEDA-3, ARR)
│   │   ├── profile_service.py  # Gestión de perfiles médicos y registro de feedback
│   │   ├── feedback_analyzer.py# Análisis estadístico de correcciones de validación
│   │   └── eval_service.py     # Evaluación A/B (Baseline vs Perfil Activo)
│   │
│   ├── utils/
│   │   ├── document_normalizer.py # Capa 0.5: reconstrucción y cabecera administrativa
│   │   ├── extract_text.py        # Lectura física (pdfplumber, docx, antiword)
│   │   ├── gender.py              # Normalización e inferencia offline de género (gender-guesser)
│   │   ├── normalize.py           # Normalizadores de fechas, EDSS y moléculas
│   │   ├── patterns.py            # Expresiones regulares precompiladas
│   │   └── segmenter.py           # Segmentación de secciones clínicas
│   │
│   └── main.py                 # Punto de entrada FastAPI (lifespan + /health)
│
├── data/                       # Almacenamiento JSON local / fallback
│   ├── historias/
│   ├── pacientes/
│   ├── jobs/
│   ├── feedback_medicos/
│   └── perfiles_medicos/
│
├── tests/
│   └── test_hybrid_storage.py     # Pruebas automatizadas de persistencia híbrida
│
├── tools/
│   ├── verify_ingestion_suite.py  # Suite de regresión (20 casos)
│   ├── audit_cohort_batch.py      # Auditoría masiva por lotes
│   ├── simulate_frontend_view.py  # Simulación de renderizado en frontend
│   ├── discover_profile.py        # Análisis empírico de corpus
│   ├── migrate_json_to_postgres.py# Migración idempotente de ./data/*.json a PostgreSQL
│   └── reprocess_pending_drafts.py# Reprocesamiento seguro de borradores pendientes
│
├── uploads/                    # Archivos físicos originales subidos
├── .env.example                # Ejemplo de configuración (DATABASE_URL)
├── docker-compose.yml          # Servicio PostgreSQL 15 standalone
└── requirements.txt
```

---

## 🌐 Endpoints Principales

* **Estado:** `GET /`, `GET /health` *(informa `persistence_mode`)*
* **Importaciones:** `POST /importaciones/historias`, `POST /importaciones/lote`, `GET /importaciones/job/{job_id}`
* **Historias:** `POST /historias`, `GET /historias`, `GET /historias/{id}`, `GET /historias/{id}/borrador`, `PATCH /historias/{id}/validacion`, `POST /historias/validacion-masiva`, `GET /historias/{id}/archivo`, `DELETE /historias/{id}`, `DELETE /historias`
* **Pacientes:** `GET /pacientes`, `GET /pacientes/{id}`, `POST /pacientes`, `PUT /pacientes/{id}`, `DELETE /pacientes/{id}`, `POST /pacientes/{id_origen}/fusionar/{id_destino}`
* **Reportes:** `GET /reportes/general`
* **Médicos / Perfiles:** `GET /medicos/{id}/perfil`, `GET /medicos/{id}/feedback`, `GET /medicos/{id}/sugerencias`, `POST /medicos/{id}/sugerencias/aprobar`, `GET /medicos/{id}/historial`, `POST /medicos/{id}/evaluar`

---

## 🚀 Puesta en Marcha Rápida

### Opción A: Con Docker Compose (PostgreSQL + Backend + Frontend)
```bash
docker compose up --build
```

### Opción B: Local (sin Docker, con fallback JSON o PostgreSQL externo)
```bash
cd backend
python -m venv venv
# Windows (PowerShell): .\venv\Scripts\Activate.ps1
# Windows (CMD):        venv\Scripts\activate.bat
# Linux / macOS:        source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Si ya tenés historias en `./backend/data/` y levantás PostgreSQL, podés migrarlas con:
```bash
cd backend
python tools/migrate_json_to_postgres.py
```
