# Guía y Metodología de Ingestión Masiva por Lotes (Batch Auditing) - NeuroSoft

Este documento establece la **arquitectura, metodología y protocolos de calidad** para el motor de extracción clínica (NLP) de **NeuroSoft**, diseñado para escalar de forma confiable sobre cientos o miles de documentos clínicos sin necesidad de iteraciones artesanales documento por documento.

> [!IMPORTANT]
> **Protocolo de Fallback a Reglas Quirúrgicas**:
> Para casos atípicos o anomalías sintácticas aisladas en documentos que no superen la auditoría por lotes, consultar el archivo complementario:
> [EXTRACTOR_GUIDELINES_LEGACY.md](file:///D:/Documentos/Proyectos/NeuroSoft/EXTRACTOR_GUIDELINES_LEGACY.md).

---

## 1. Cambio de Paradigma: De Micro-Parches a Auditoría por Lotes

El análisis secuencial y manual de documentos individuales (abrir archivo $\rightarrow$ leer JSON $\rightarrow$ ajustar un regex $\rightarrow$ probar siguiente archivo) presenta dos fallas estructurales insostenibles a escala (300 a 600+ documentos):
1. **Riesgo de Sobreajuste (*Overfitting*)**: Tiende a crear reglas demasiado específicas para peculiaridades de un archivo individual, fragmentando la lógica del extractor.
2. **Inviabilidad Operativa**: Corregir 300 documentos de forma manual requeriría cientos de horas y generaría fricción continua con el usuario.

### Principio Operativo de NeuroSoft
El desarrollo y calibración del extractor se realiza mediante **auditorías automáticas por lotes (Batch Auditing)** sobre cohortes documentales completas (ej. todos los documentos de un paciente a lo largo de 10 años, o todos los archivos de una carpeta de prueba).

---

## 2. Arquitectura del Pipeline en Capas

```mermaid
graph TD
    A[Archivos .doc / .docx / .pdf] -->|Capa 0: Ingestión Cruda| B[Texto plano / extract_text.py]
    B -->|Capa 0.5: Normalización Canónica & Arquetipos| C[Texto Canónico Estructurado]
    C -->|Capa 1: Extracción Semántica Universal| D[JSON Borrador Estructurado]
    D -->|Capa 2: Auditoría Matricial de Lote| E{¿Supera KPIs del Lote?}
    E -->|SÍ: >90% Auto-poblado| F[Ingestión Aprobada / Pendiente Validación]
    E -->|NO: Anomalía no cubierta| G[Capa 3: Fallback Quirúrgico EXTRACTOR_GUIDELINES_LEGACY.md]
```

### Capa 0: Ingestión Cruda de Texto (`extract_text.py`)
* Lectura agnóstica del formato físico (`.docx` vía `python-docx`, `.pdf` vía `pdfplumber`, `.doc` binarios vía `antiword`).
* Manejo estricto de encoding (`latin-1` / `utf-8`) con preservación de saltos de línea estructurales.

### Capa 0.5: Clasificación de Arquetipos y Normalización Canónica
En lugar de forzar al extractor a interpretar cientos de variaciones tipográficas, esta capa normaliza el texto a una estructura canónica antes de aplicar el análisis de entidades:

1. **Detección de Arquetipos Documentales**:
   * **Arquetipo A (Resumen de Historia Clínica Hospitalario)**: Posee membrete formal, bloque administrativo con DNI/Afiliado, secciones delimitadas (*Antecedentes*, *Síntomas*, *Estudios*, *Diagnóstico*, *Tratamiento*).
   * **Arquetipo B (Solicitud / Continuidad de Tratamiento)**: Enfocado en la justificación de medicación (DMT), resumen evolutivo breve, mención de últimas RMNs y solicitud formal de dosis.
   * **Arquetipo C (Nota de Trámite / Resumen Abreviado)**: Párrafos condensados, fecha ausente en cabecera pero identificable en el nombre del archivo o en el pie de firma.
   * **Arquetipo D (Evolución Cronológica / Multi-consulta)**: Múltiples fechas ordenadas temporalmente en un único documento.

2. **Reglas de Normalización Canónica Preliminar**:
   * **Unificación de Encabezados**: Mapear variaciones tipográficas a encabezados canónicos unificados (ej. `ANTECEDENTES DESTACABLES:`, `A.P.:`, `APP:` $\rightarrow$ `ANTECEDENTES PERSONALES:`).
   * **Protección de Abreviaturas y Unidades**: Proteger puntos en unidades (`mg.`, `mcg.`, `c/u.`, `SC.`, `IM.`) para que no rompan oraciones prematuramente.
   * **Rescate de Metadatos desde Nombre de Archivo**: Si la fecha de consulta u otros metadatos administrativos están truncos o en blanco en la cabecera (ej. `La Plata, -`), rescatar la fecha validada desde el nombre del archivo (`file_path`).

### Capa 1: Extracción Semántica Universal (`nlp_service.py` & `patterns.py`)
* Modelado por conceptos clínicos de dominio (no por palabras fijas).
* Aislamiento estricto de ámbito (*scope* local): los modificadores de dosis, estado y motivo de suspensión pertenecen exclusivamente a la oración o cláusula del fármaco correspondiente.
* Reclasificación semántica: si una línea dentro de antecedentes menciona a un familiar directo (*madre, padre, hermano*), se asigna deterministamente a `antecedentes_familiares`.
* Extracción narrativa de debut clínico: anclaje de fechas en expresiones como `recaídas (desde 2009)`.

### Capa 2: Auditoría Matricial de Lote (`audit_cohort_batch.py`)
* Ejecución paralela o secuencial ultrarrápida (milisegundos por archivo) sobre cohortes completas.
* Cálculo de métricas de completitud y consistencia médica.
* Agrupación de errores por clúster: si varios documentos fallan por un mismo patrón estructural, se ajusta la Capa 0.5 o Capa 1 una sola vez para toda la familia de documentos.

### Capa 3: Fallback Quirúrgico (`EXTRACTOR_GUIDELINES_LEGACY.md`)
* Si un documento específico presenta una redacción única, compleja o atípica que no se resuelve con la normalización de lote, se aplican las técnicas quirúrgicas documentadas en `EXTRACTOR_GUIDELINES_LEGACY.md` (aislamiento con lookaheads, límites oracionales específicos, segmentación de fármacos).

---

## 3. Matriz de Indicadores Clave de Salud (KPIs del Lote)

Para considerar exitosa la ingestión de un lote documental, cada archivo debe ser evaluado contra los siguientes KPIs esenciales para la experiencia médica en el Frontend:

| KPI | Criterio de Aceptación | Impacto en la Interfaz Clínica |
| :--- | :--- | :--- |
| **DNI del Paciente** | Detectado, numérico, $\ge 7$ dígitos | Indexación en el maestro de pacientes y agrupación de línea temporal. |
| **Fecha de Consulta** | ISO válida (`YYYY-MM-DD`), $> 1990$ | Orden cronológico en la historia clínica y cálculo de evolución. |
| **Diagnóstico Principal** | CIE-10 asignado (ej. `G35` Esclerosis Múltiple) | Categorización de patología y reporte epidemiológico. |
| **Tratamiento DMT** | Al menos 1 fármaco detectado con molécula y estado (`Activo` / `Suspendido`) | Tarjeta de Plan Terapéutico y cálculo de adherencia/rotación. |
| **Neuroimagen (RMN)** | Si el texto contiene RMN, extraer fecha, tipo, actividad y realce | Cronología de actividad lesional y criterios McDonald. |
| **Debut Clínico** | `fecha_inicio` detectada (etiqueta o narrativa) | Muestra *"Edad Inicio Síntomas"* en lugar de *"No reportado"*. |
| **Antecedentes Familiares** | Aislamiento correcto de familiares directos | Previene que patologías maternas se muestren como antecedentes personales. |
| **Tasa de Completitud** | **$\ge 90\%$** de campos clave poblados | Permite que el estado `pendiente_validacion` requiera mínima corrección manual. |

---

## 4. Flujo de Trabajo para Nuevas Cohortes

Cuando se incorpora un nuevo conjunto de documentos (ej. un nuevo paciente con 15 archivos, o una carpeta con 50 casos):

1. **Ejecución del Auditor por Lote**:
   ```powershell
   $env:PYTHONPATH="."; $env:PYTHONIOENCODING="utf-8"; .\venv\Scripts\python.exe tools/audit_cohort_batch.py --path "../Historias de prueba/HistoriasVarias/*Apellido*"
   ```
2. **Inspección de la Matriz de Diagnóstico**:
   * Revisar el porcentaje de aprobación general del lote.
   * Identificar columnas rojas o amarillas (ej. ¿todos fallan en fecha de consulta? ¿no se detecta la RMN en un subgrupo?).
3. **Diagnóstico por Arquetipo / Causa Raíz**:
   * Determinar si la falla corresponde a una variación sintáctica común a varios archivos (ej. un nuevo formato de fecha o un subtítulo distinto).
4. **Generalización en Capa 0.5 o Capa 1**:
   * Implementar la mejora semántica o regla canónica en `patterns.py`, `document_normalizer.py` o `nlp_service.py`.
   * **Prueba Ácida**: ¿Esta regla beneficia a cualquier documento que presente este patrón médico, o es un hardcode? (Si es hardcode, está prohibido).
5. **Verificación de Cero Regresiones**:
   ```powershell
   $env:PYTHONPATH="."; $env:PYTHONIOENCODING="utf-8"; .\venv\Scripts\python.exe tools/verify_ingestion_suite.py
   ```
   * Debe mantenerse en **20/20 PASS** incondicionalmente.
6. **Re-auditoría del Lote**:
   * Correr nuevamente `audit_cohort_batch.py`. Verificar que la cohorte alcance el 100% de aprobación.
7. **Proyección Visual Opcional**:
   * Para los 1 o 2 documentos más representativos o complejos del lote, correr `tools/simulate_frontend_view.py` para asegurar que la visualización del frontend sea impecable.

---

## 5. Reglas Inmutables de Desarrollo

1. **PROHIBIDO PUSH A GIT**: Jamás ejecutar `git push` bajo ninguna circunstancia sin autorización explícita del usuario.
2. **CERO HARDCODING (Regla 8 de AGENTS.md)**: Prohibido incorporar nombres de pacientes, números de documento, fechas literales o fragmentos específicos para forzar el paso de un test.
3. **PRESERVACIÓN DEL FALLBACK OFFLINE**: Cualquier enriquecimiento del backend debe mantener compatibilidad con las interfaces de `almacen-datos.ts` del frontend.
4. **INTEGRIDAD DE LA REGRESIÓN**: Toda modificación debe superar la suite de regresión completa (`tools/verify_ingestion_suite.py`).

---

## 6. Catálogo de Fenómenos Lingüísticos y Estructurales Resueltos

Durante el análisis de cohortes complejas a lo largo de 10-15 años de evolución clínica, se identificaron y resolvieron de forma canónica los siguientes patrones discursivos:

### 6.1. Menciones Contrafácticas / Alternativas Descartadas
* **Ejemplo Médico**: `Aubagio 14mg/día (ya que obviamente la otra terapia oral como Fingolimod... no es aceptado por la paciente)`
* **Falla Previa**: Detección ingenua de la molécula que le asignaba estado `Activo` a Fingolimod heredando erróneamente la dosis de Aubagio.
* **Solución Canónica**: Segmentación por conectores explicativos causales (`ya que`, `pues`, `dado que`) y descarte de menciones que coexisten con patrones de rechazo/contraindicación (`no es aceptad[oa]`, `descartad[oa]`, `contraindicad[oa]`, `no se indica`).

### 6.2. Infiltración de Literatura Científica y Ensayos Clínicos
* **Ejemplo Médico**: `-TENERE Trial Group. A multicentre, randomized study comparing Teriflunomide and Interferon Beta-1a... ACTRIMS 2012.`
* **Falla Previa**: Fármacos citados en la bibliografía de soporte pegada al final del documento se extraían como tratamientos prescritos al paciente.
* **Solución Canónica**: Desactivación del extractor dentro de secciones de bibliografía/referencias y exclusión directa de oraciones con términos de literatura médica (`trial group`, `placebo-controlled`, `randomized`, `n engl j med`, `ectrims`, `actrims`, `et al`).

### 6.3. Coexistencia de Marcas Comerciales de una Misma Molécula
* **Ejemplo Médico**: Paciente que inició con `Avonex` (Interferón Beta-1a IM semanal) y luego rotó a `Rebif` (Interferón Beta-1a SC 3 veces/semana).
* **Falla Previa**: La deduplicación fusionaba ambas presentaciones en un único registro quimera porque compartían el identificador molecular genérico.
* **Solución Canónica**: Preservar tratamientos con marcas comerciales distintas (`e['brand'] != mention['brand']`) como entidades cronológicas independientes.

### 6.4. Acoplamiento de Cláusulas de Abandono
* **Ejemplo Médico**: `...REBIF, con el cual continuó con buena eficacia pero que abandonó al tornarse inyectofóbica...`
* **Falla Previa**: Dividir en `abandonó` separaba el verbo y su motivo del fármaco antecedente, dejando al fármaco como "Activo".
* **Solución Canónica**: `abandonó` es un predicado de suspensión del tratamiento previo, no un conector de transición. Se preserva en la misma cláusula para evaluar `Suspendido` y capturar el motivo (`Inyectofobia / Dificultad de aplicación`).

### 6.5. Verbos Pretéritos Retrospectivos vs. Prescripciones Activas
* **Ejemplo Médico**: En una nota al pie: `la paciente recibió por años: (inició con Avonex desde junio de 1999)`
* **Falla Previa**: El preterito `inició` se interpretaba como indicación activa (`is_explicit_active`), revirtiendo un fármaco ya suspendido (`fin: 2004`).
* **Solución Canónica**: Reservar `is_explicit_active` para prescripciones en presente o infinitivo directivo (`inicia`, `iniciar`, `inicio de`, `se solicita`, `prescribe`), y proteger estados suspendidos consolidados ante menciones retrospectivas.

### 6.6. Fusión Tipográfica de Tokens (Palabras y Fechas Pegadas)
* **Ejemplo Médico**: `-La RMN. de cerebro12/05/99: mostró múltiples imágenes...`
* **Falla Previa**: La ausencia de espacio (`cerebro12/05/99`) impedía que el regex de fecha detectara `12/05/99`, tomando por error fechas de líneas posteriores.
* **Solución Canónica**: Normalización en Capa 0 separando letras contiguas a patrones de fecha (`re.sub(r'([a-zA-ZáéíóúñÁÉÍÓÚÑ])(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})', r'\1 \2', t)`).

### 6.7. Reporte de Estudios en Sección de Comentarios
* **Ejemplo Médico**: `Comentario: el paciente realizó recientemente (11/07/11) una RMN de cerebro con gadolinio... para no postergar el tratamiento`
* **Falla Previa**: Filtro de línea descartaba todo `Comentario:` o palabras aisladas como `postergar` (usada como propósito, no como estudio postergado).
* **Solución Canónica**: Discriminar comentarios que reportan hallazgos reales de estudios pasados (`realizó`, `informe`, `imágenes`) y acotar el filtro de postergación a frases directas (`se posterga`, `diferir el estudio`).

### 6.8. Variaciones Ortográficas y Acentuación en Fármacos Sintomáticos
* **Ejemplo Médico**: `Gabapentín a una dosis de 600 mg./día por vía oral` / `Pregabalín` / `Modafinil`.
* **Falla Previa**: Los patrones con grafía estándar anglosajona (`Gabapentin`, `Pregabalina`) fallaban en capturar prescripciones redactadas con acento agudo (`Gabapentín`) o apócope (`Modafinil`), omitiendo la droga o perdiendo su posología.
* **Solución Canónica**: Soportar explícitamente variantes acentuadas y apocopadas en el repertorio farmacológico (`Gabapent[ií]n[a]?`, `Pregabal[ií]n[a]?`, `Modafinil[o]?`).

### 6.9. Fórmulas de Prescripción Compuesta vs. Dispensación Farmacéutica Mensual
* **Ejemplo Médico**: `-Baclofen (Lioresal) comprimidos de 10 mg. c/u.=80 mg. día., es decir 240comp./mes= 5 (cinco) envases/mes.`
* **Falla Previa**: 
  1. La dosis diaria total (`= 80 mg día`) era sobreescrita por la potencia individual del comprimido (`10 mg`).
  2. La mención de entrega de farmacia (`240comp./mes = 5 envases/mes`) era capturada como posología "Mensual", sobreescribiendo la toma diaria del paciente.
* **Solución Canónica**:
  1. Priorizar expresiones de dosis acumulada diaria precedidas por `=`, `total de` o `dosis diaria de`.
  2. Identificar unidades de dispensación para obras sociales (`comp/mes`, `envases/mes`, `cajas/mes`, `frascos/mes`), impidiendo que clasifiquen como posología "Mensual" cuando el texto especifica una frecuencia diaria (`día`, `diario`).

### 6.10. Sinónimos Universales de Forma Evolutiva ("Brotes y Remisiones")
* **Ejemplo Médico**: `en un curso de brotes y remisiones, desarrolló en al menos los tres últimos años...`
* **Falla Previa**: El detector de forma evolutiva solo reconocía `recaídas y remisiones`, dejando la forma en `None` a pesar de que el informe describía explícitamente un curso clásico remitente-recurrente.
* **Solución Canónica**: Incorporar `(?:reca[ií]das?|brotes?)\s*y\s*remisiones` en la regla canónica de clasificación para asignar con certeza la forma `RR`.

### 6.11. Soporte Neuropsiquiátrico y Urológico en EM (Oxibutinina, Paroxetina)
* **Ejemplo Médico**: 
  - `Adems para su dficit esfinteriano... recibe: -oxibutinina a una dosis de 15 mgrs./da.`
  - `Solicito: cobertura para asegurar tratamiento continuo antidepresivo con: AROPAX: paroxetina de 20 mg... /da`
* **Falla Previa**: El catálogo de fármacos omitía moléculas de soporte esfinteriano o afectivo comórbido al proceso desmielinizante, perdiendo líneas terapéuticas enteras.
* **Solución Canónica**: Añadir `Oxibutinina` (Ditropan) y `Paroxetina` (Aropax, Tiarix, Meplar) junto con sus dosis y marcas comerciales en `farmacos_patterns`, `brands_map` y `brands_by_molecule`.


