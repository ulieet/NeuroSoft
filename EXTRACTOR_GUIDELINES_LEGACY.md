# Guía y Criterios de Desarrollo Quirúrgico (NLP Legacy) - NeuroSoft

> [!NOTE]
> **Archivo Histórico de Referencia Quirúrgica**: Este documento contiene el registro detallado de patrones sintácticos, casos límite y catálogo de reglas de grano fino recopiladas durante las fases iniciales de desarrollo documento por documento.
> Para la metodología activa de auditoría por lote y arquitectura de normalización, consultar [EXTRACTOR_GUIDELINES.md](file:///D:/Documentos/Proyectos/NeuroSoft/EXTRACTOR_GUIDELINES.md).

---

## 1. Contexto Real del Proyecto

Actualmente, el sistema cuenta con un **conjunto reducido de historias clínicas** de prueba pertenecientes a un mismo neurólogo y correspondientes a distintos años de atención médica.

* **Son muestras de desarrollo, NO un formato estándar**: Aunque compartan rasgos de estilo por pertenecer a un mismo profesional, exhiben marcadas diferencias en estructura de secciones, nombres de títulos, abreviaturas, formato de fechas, saltos de línea, orden de presentación de estudios y nivel de detalle.
* **Perspectiva de escala futura**: En etapas posteriores, NeuroSoft procesará volúmenes masivos de historias clínicas provenientes de múltiples médicos, centros de salud, especialidades y épocas, cuyos formatos, redacciones y estructuras son hoy **completamente desconocidos**.
* **Peligro del Sobreajuste (*Overfitting*)**: Si el extractor acumula parches y reglas rígidas para "hacer pasar" las historias actuales, se volverá frágil e inútil frente a cualquier documento nuevo.

> [!IMPORTANT]
> **Principio Rector:**
> Las historias clínicas que tenemos en la mano son **muestras de prueba**, no plantillas a las que el código deba ajustarse forzadamente. **No queremos que el extractor aprenda los documentos actuales; queremos que aprenda los patrones y conceptos generales del lenguaje médico para interpretar historias que todavía no conocemos.**

---

## 2. Definición de "Genérico y Robusto" en NeuroSoft

Un extractor genérico no es el que tiene cientos de `if/else` contemplando casos particulares, sino el que **modela los conceptos del dominio clínico**:

1. **Modelado por Conceptos vs. Búsquedas Literales**:
   * Si una fecha aparece de distintas formas (`01/09/2015`, `1°de Septiembre de 2015`, `15-Nov-12`), **no** agregamos una regla para cada fecha encontrada. Mejoramos el reconocedor de **expresiones temporales en español**.
   * Si un estudio aparece por acrónimo (`PEV`) o por descripción anatómica (`Potenciales visuales`), **no** creamos un parche para cada variante. Reconocemos la **taxonomía del estudio**.
   * Si una posología dice `10 mg/día`, `cada 12 hs` o `3 veces/s`, modelamos el concepto de **frecuencia posológica**, delimitado por fronteras de palabras.

2. **Independencia del Orden y Estructura**:
   * El extractor no debe presuponer que los antecedentes siempre preceden al examen físico, ni que los tratamientos siempre están bajo un subtítulo "Tratamiento". Debe detectar entidades y acciones clínicas en su contexto local, independientemente de la posición del párrafo.

3. **Tolerancia a la Ausencia y Cero Invención**:
   * En medicina, la ausencia de un dato es un hecho clínico. Si el documento no menciona o no reporta un parámetro (ej. bandas oligoclonales en LCR), el extractor **jamás debe inventar, asumir ni forzar** un resultado por proximidad con otras palabras. Debe devolver `null` o `"No informado"`.

---

## 3. Reglas de Oro para Modificaciones

Cada cambio propuesto debe someterse a esta prueba ácida:

> **¿Esta modificación mejora la capacidad general del extractor o solamente hace que este documento específico pase el test?**
> * Si es lo segundo: **NO SE IMPLEMENTA**.

### Reglas Estrictas:
1. **PROHIBIDO el hardcoding**: No agregar condiciones basadas en nombres de pacientes, DNIs, fechas específicas, dosis literales o frases textuales únicas de un documento.
2. **PROHIBIDO el parche reactivo**: Nunca crear una excepción sintáctica aislada para "tapar" el último error reportado. Se debe identificar y resolver la **causa raíz conceptual**.
3. **Regla de la Simetría Inversa**: Una mejora nunca debe asumir que todos los documentos futuros tendrán la misma estructura que el documento donde se descubrió el problema.
4. **Aislamiento de Ámbito (*Scope Local*)**:
   * Los atributos de un dato (estado, fecha, dosis, resultado) pertenecen **exclusivamente a su cláusula u oración local**.
   * Quedan terminantemente prohibidas las búsquedas globales de palabras clave en todo el texto (ej. buscar `"negativo"` o `"hasta la fecha"` a lo largo de 5000 caracteres para calificar un estudio o fármaco específico).
5. **No Contaminación Inter-secciones**: El contenido de una sección no debe invadir ni absorber otra sección adyacente. Los encabezados deben reconocerse morfológicamente (singular, plural, con calificadores comunes).
6. **Preservación y Control**: Preferir intervenciones pequeñas, modulares y controladas antes que reescribir bloques completos del extractor.

---

## 4. Metodología de Trabajo Quirúrgico

```mermaid
graph TD
    A[Recepción: Documento Original + JSON Extracción + Vista Front] --> B[Paso 1: Comparación Integral Original vs. Extracción]
    B --> C[Paso 2: Diagnóstico de Causa Raíz Conceptual]
    C --> D[Paso 3: Formulación de Solución General de Dominio]
    D --> E[Paso 4: Implementación Quirúrgica y Modular]
    E --> F[Paso 5: Suite de Regresión Completa Documento Original -> Previa -> Nueva]
    F -->|¿Pasan todos los casos previos?| G[Validación Aprobada]
    F -->|¿Regresión detectada?| C
```

### Paso 1: Comparación Exhaustiva y Proyección Visual del Frontend
Contrastar el documento original contra el JSON extraído **y obligatoriamente contra la proyección visual del frontend**:
* **Uso obligatorio del simulador visual**: Ejecutar siempre `python tools/simulate_frontend_view.py <ruta_archivo>` para emular la renderización exacta de `app/historias/detalle/page.tsx`.
* **Peligro del análisis exclusivo en JSON crudo**: Un dato puede parecer "correctamente extraído" en el JSON crudo pero renderizarse bajo una etiqueta visual errónea o engañosa en la interfaz clínica del usuario (ej. un antecedente materno bajo el título *Antecedentes Personales*, o un campo `null` que deja en blanco una métrica clave como *Edad Inicio Síntomas*).
* ¿Qué datos faltan?
* ¿Qué datos se extrajeron con valores incorrectos?
* ¿Qué datos se mezclaron o asignaron a tarjetas visuales inadecuadas?

### Paso 2: Diagnóstico de Causa Raíz
Preguntarse:
* *¿Qué característica general del documento provocó esta falla?* (Ej. un salto de línea físico inesperado, un ordinal en una fecha, una oración compuesta con dos fármacos, un encabezado en singular).

### Paso 3: Diseño de la Solución General
Preguntarse:
* *¿Cómo podemos dotar al extractor de la capacidad de comprender este fenómeno en cualquier documento futuro?*

### Paso 4: Implementación Modular
Aplicar el cambio en la capa correspondiente (`patterns.py`, `document_normalizer.py`, `nlp_service.py`) manteniendo límites claros y código limpio.

### Paso 5: Verificación de Regresiones
Comparar siempre:
$$\text{Documento original} \longrightarrow \text{Extracción anterior} \longrightarrow \text{Extracción nueva}$$
* Ejecutar la suite representativa de casos de prueba (`backend/tools/verify_ingestion_suite.py`).
* Verificar casos emblemáticos (`test_cariolo_full_validation.py`, `test_maffei`, etc.).
* **Regla ante regresiones**: Si una mejora rompe un caso que antes funcionaba, **NO agregar un segundo parche**. Volver a analizar la causa raíz y formular una solución más abstracta y general.

---

## 5. Catálogo de Patrones y Buenas Prácticas de Dominio

### 5.1. Expresiones Temporales y Fechas
* Contemplar sufijos ordinales habituales en castellano formal: `1°`, `1º`, `1ro`, `1er`, con preposiciones `de` pegadas o separadas (`1°de Septiembre`, `15 de Noviembre`, `12/07/2012`).
* Distinguir entre **fecha de consulta** (emisión del informe), **fecha de inicio de síntomas/enfermedad** y **fechas de estudios complementarios**, respetando su anclaje semántico en el texto.
* **Inicio de Síntomas Narrativo vs. Rotulado (Debut Clínico)**:
  * **Problema**: En la práctica clínica real, los neurólogos rara vez estructuran el debut de la enfermedad como una ficha burocrática aislada (*"Inicio de síntomas: 2009"*). Con frecuencia lo relatan en prosa médica dentro de la anamnesis o evolución de los brotes (*"desarrolló al menos cuatro o cinco recaídas, que duraron cada una varias semanas (desde 2009)..."* o *"en los tres últimos años (desde 2008) múltiples síntomas..."*).
  * **Impacto en el Frontend**: Si el extractor no rescata este año narrativo, `fecha_inicio` queda en `null` y la tarjeta destacada de la interfaz médica muestra *"Edad Inicio Síntomas: No reportado"*, privando al médico de conocer la latencia diagnóstica y la velocidad de progresión.
  * **Solución Implementada**: Si no existe una etiqueta explícita de inicio (`inicio|comienzo`), inspeccionar la narrativa del bloque de síntomas buscando construcciones temporales ancladas al debut de brotes o recaídas: `(?:reca[ií]das?|brotes?|s[ií]?ntomas?|episodios?|cuadro)[^\.\n]*\((?:desde\s+)?(19\d\d|20\d\d)\)`. Normalizar a `YYYY-01-01` para permitir el cálculo automático de la edad al debut (`año_inicio - año_nacimiento`).
* **Cuidado crítico con f-strings en Python**: Al compilar expresiones regulares dentro de f-strings (`rf"..."`), los cuantificadores numéricos `{1,2}`, `{4}`, `{2,4}` **deben escaparse como llaves dobles** `{{1,2}}`, `{{4}}`. De lo contrario, Python interpreta `{1,2}` como un `set` literal `{1, 2}` rompiendo silenciosamente la expresión regular.

### 5.2. Segmentación de Texto y Límites Oracionales
* **Sensibilidad a Mayúsculas en Lookaheads**: Al dividir oraciones o párrafos con `re.split(r'\.\s+(?=[A-Z])')`, **nunca** usar el flag global `re.IGNORECASE`. Si se usa `IGNORECASE`, `[A-Z]` coincide también con minúsculas `[a-z]`, cortando erróneamente en abreviaturas con minúscula siguiente (ej. `Gd. iv(-)` -> se rompe en `Gd.` e `iv(-)`). El inicio de una nueva oración debe ser estrictamente en mayúsculas (`[A-ZÁÉÍÓÚÑ"\(]`) y las palabras clave de estudios deben usar grupos inline `(?i:...)`.
* **Preservación de Saltos de Línea Físicos**: Al proteger abreviaturas médicas frecuentes (`Dr.`, `sr.`, `A.`, `s/p.`, etc.), usar espacios horizontales `[ \t]*` en lugar de `\s*` antes del lookahead. De lo contrario, `\s*` absorberá el salto de línea `\n` al final del renglón cuando el renglón siguiente inicie con un número (ej. fecha `23/10/08`), fusionando renglones no relacionados.
* **Reparación de Espaciado tras Punto entre Oraciones Pegadas**: Errores tipográficos comunes donde falta el espacio entre oraciones contiguas (`"4-aminopiridina.Además"`, `"palabra.Otra"`). Normalizar con `re.sub(r'([a-záéíóúñ0-9])\.([A-ZÁÉÍÓÚÑ])', r'\1. \2', t)` para garantizar que la segmentación oracional opere limpiamente sin fusionar cláusulas médicas independientes.
* **Protección de Puntos en Unidades Posológicas y Abreviaturas Frecuentes**: Puntos en vías de administración (`SC.`, `IM.`, `IV.`, `VO.`), unidades de dosis (`mg.`, `mcg.`, `mcgrs.`, `grs.`, `ml.`, `ui.`, `mui.`) y presentaciones (`c/u.`, `comp.`, `amp.`) no representan el fin de una oración. Deben protegerse en la normalización preliminar para no romper la prescripción médica a la mitad, evitando divorciar el fármaco de su posología (`"10 mg. c/u comprimidos: una cada 12 hs"`).
* **Separación de Viñetas de Estudios Separadas por Guión**: Cuando un informe incluye múltiples estudios en el mismo renglón separados por guiones o viñetas (`... (inactivas)- RMN cerebrales 28/07/07 ...`), el divisor de renglones lógicos debe admitir delimitadores previos que cierren paréntesis `[.;\)]` o secuencias de guión seguidas del nombre del estudio (`\s*[-–•]\s+(?=(?i:RMN|TAC|EEG|Potenciales...))`).

### 5.3. Tratamientos, Cambios Terapéuticos y Frecuencias Posológicas
* **Conectores de Cambio o Rotación Terapéutica**: La segmentación de cláusulas clínicas debe detectar conectores de rotación (`debe cambiar a`, `pasar a`, `rotar a`, `pase a`, `cambio a`, `solicito:`, `se indica:`). Conectores continuos sin puntuación previa (`"que obligó al pase a"`, `"obligó al cambio a"`) deben ser detectados permitiendo la conjunción `que` opcional previa (`\s*(?:,|y|\bque\b)?\s*(?=(?:oblig[oó]|obliga)...)`).
* **Conectores Causales y Aislamiento de Cláusulas Terapéuticas**: Conectores causales como `", pues"`, `", ya que"`, `", debido a que"`, `", porque"` introducen la justificación del cambio terapéutico y los efectos adversos del fármaco saliente. La segmentación en cláusulas debe romper en estas conjunciones para evitar que las dosis o estados del fármaco entrante se filtren al fármaco suspendido.
* **Semántica de "Actualmente" ante Rotación Terapéutica**: Si una cláusula u oración contiene verbos de cambio o reemplazo imperativo (*"debe pasar a"*, *"pase a"*, *"obliga a un cambio urgente"*), la expresión *"actualmente"* describe la terapia saliente en el momento de la consulta, no su continuidad. En presencia de conectores de rotación, el fármaco saliente debe catalogarse como `Suspendido`.
* **Semántica de Terminación con "Hasta"**: La preposición `"hasta"` delimita un término temporal o causal (`hasta junio de 2014`, `hasta el fallo terapéutico de 2017`). Cuando un fármaco se describe con `"inició [fármaco] hasta [fecha/evento]"`, la acción de inicio describe el pasado y `"hasta"` define su conclusión; dicho fármaco debe catalogarse como `Suspendido` con su fecha de fin correspondiente, a menos que se use explícitamente `"hasta la fecha"` o `"hasta el presente"`.
* **Desacople de Fecha de Fin vs. Inicio**: La fecha extraída como límite final tras `"hasta"` jamás debe asignarse como fecha de inicio del mismo fármaco (`clausula_sin_fin = re.sub(r'\bhasta\b.*', '', clausula)` si existe fin).
* **Abandono Voluntario y Decisiones del Paciente**: Reconocer patrones de interrupción o abandono voluntario (`"abandonó"`, `"abandono"`, `"abandonar"`, `"dejó de tomar"`, `"según su propia decisión abandonó"`, `"interrumpió"`) catalogando el fármaco como `Suspendido` y asignando como motivo `"Decisión propia del paciente / Abandono voluntario"` o la justificación clínica correspondiente.
* **Inmunidad de Fármacos Activos ante Motivos de Suspensión**: Un fármaco en estado `Activo` bajo ninguna circunstancia debe heredar un `motivo_suspension` ni una fecha de `fin`. Si una cláusula menciona eventos adversos o razones de cambio para justificar una nueva droga entrante, dichos atributos solo aplican a la terapia saliente previa.
* **Variantes Terminológicas Farmacológicas**: Reconocer variantes INN/anglosajonas comunes en Argentina (ej. `Baclofen` sin 'o' final además de `Baclofeno`; `kinésico/a` o `kinesioterapia` además de `Kinesiología`).
* **Semántica de Fracaso vs. Inicio**:
  * Expresiones clínicas de fracaso terapéutico (*"ya no puede esperarse respuesta"*, *"sin respuesta"*, *"falta de respuesta"*, *"escasa eficacia"*, *"falla terapéutica"*, *"fallo terapéutico"*, *"intolerancia"*, *"no tolera"*, *"obliga a un cambio"*) marcan de forma determinista el fármaco como `Suspendido`, registrando la causa y limpiando comillas o años finales redundantes.
  * Si la cláusula contiene verbos de indicación o solicitud explícita (*"solicito"*, *"se indica"*, *"iniciar"*, *"uso inmediato"*, *"continúa"*, *"que hoy recibe"*), el fármaco se clasifica como `Activo`.
  * Nunca suspender un fármaco por la palabra aislada `"anterior"`; exigir contexto médico (`tratamiento anterior`, `fármaco anterior`).
* **Jerarquía de Frecuencias Posológicas y Adverbios**: Evaluar los intervalos fraccionados específicos (`Cada 12 horas`, `Cada 8 horas`, `Cada 6 horas`, `Semanal`, `Mensual`) **antes** de la regla genérica de `Diario`. Reconocer adverbios modales como `diariamente` en la categoría de frecuencia `Diario`.
* **Consolidación de Clase a Molécula Específica**: Si en el mismo documento se menciona el genérico de clase (`"Interferón"`) y la molécula específica (`"Interferón Beta-1a"` / `"Blastoferón"` / `"Rebif"`), el sistema debe consolidar ambos en la molécula específica sin generar registros duplicados ni contradictorios.
* **Desacople de Fechas de Estudios y Fármacos**: Las fechas asociadas a menciones de resonancias o estudios (`"RMN de 20/05/13 bajo tratamiento con Copaxone"`) no deben asignarse como fecha de inicio del fármaco. La fecha de inicio exige verbos o preposiciones de inicio explícitos (`desde`, `inició en`, `a partir de`).
* **Rotación entre Marcas Comerciales de la Misma Molécula**: En cambios de tratamiento entre distintas marcas comerciales que comparten molécula (ej. rotación de `Avonex` intramuscular semanal a `Rebif` subcutáneo trissemanal, ambas `Interferón Beta-1a`; o de `Fampyra` a `Datizic`, ambas `Fampiridina`), el extractor debe distinguir la entidad suspendida de la activa según la marca específica (`droga`), preservando ambos tratamientos.
* **Frecuencia Posológica por Unidad de Administración**: Médicos y recetas escriben frecuentemente `3 ampollas/semana`, `3 ampollas por semana`, `3 aplicaciones/semana`, `1 ampolla semanal`, `1 comprimido/día`. La detección de frecuencias periódicas debe aceptar unidades farmacéuticas (`ampollas`, `aplicaciones`, `comprimidos`, `cápsulas`, `inyecciones`, `dosis`) entre el número y el período temporal.
* **Causas vs. Duraciones en Motivos de Suspensión**: La preposición `"por"` en español puede denotar causa (*"por falta de respuesta"*, *"por intolerancia"*) o duración temporal (*"por varios años"*, *"por 6 meses"*). Al extraer el `motivo_suspension`, nunca tomar `"por"` aislado como causa si precede expresiones temporales de duración; anclarlo a patrones semánticos de falla o intolerancia.

### 5.4. Estudios Complementarios y Resonancias (RMN)
* **Clasificación Morfológica de RMN (Cerebro vs Medular vs Cervical y Cerebro)**: En la clasificación del `tipo_estudio`, utilizar patrones con raíces morfológicas completas (`cerebr\w*`, `enc[eé]fal\w*`, `cr[aá]ne\w*` para encéfalo; `cervic\w*`, `medul\w*`, `dorsal\w*`, `columna\w*`, `espinal\w*` para médula). Si una línea contiene menciones de ambos territorios (ej. `"RMN cerebrales ... nuevas imágenes espinales cervicales"`), clasificar de forma precisa como `"RMN Cervical y Cerebro"`.
* **Detección de Años Aislados en Expresiones Temporales**: Formulaciones textuales como `"del año de 2017"` o `"año 2017"` o un string que representa exactamente un año de 4 dígitos deben normalizarse deterministamente a formato ISO (`YYYY-01-01`).
* **Límites de Palabra en Acrónimos Fisiológicos**: Los acrónimos de potenciales evocados (`PEA`, `PEV`, `PESS`) deben verificarse estrictamente con límites de palabra `\b`. Las coincidencias por subcadenas (`"pea" in text`) generan falsos positivos masivos con términos regulatorios o clínicos comunes como `"europea"` (*Agencia Europea de Medicamentos*).
* **Aislamiento de Secciones Narrativas**: Los párrafos de discusión, conclusiones o comentarios que mencionan estudios previos (*"Comentario: Debido a la RMN de encéfalo previa..."*) no son informes de nuevos estudios. Las funciones de extracción de RMN deben ignorar líneas de encabezados narrativos (`Comentarios:`, `Diagnóstico:`, `Plan:`, `Solicito:`, `Bibliografía:`).
* **Topografías Anatómicas McDonald en RMN**: La detección de regiones afectadas en resonancia magnética debe abarcar no solo las áreas supratentoriales, sino también las infratentoriales del tronco encefálico (`bulbo raquídeo`, `protuberancia`, `mesencéfalo`, `tronco encefálico`, `cerebelo`), esenciales para los criterios de Diseminación en Espacio (DIS) de Esclerosis Múltiple.
* **Fecha más Reciente en Series Comparativas**: Cuando una RMN describe una evolución cronológica (*"RMN entre otras 06/10/08, 04/11/11... La más reciente (20/05/13)..."*), la fecha representativa del estado actual debe priorizar la mención de *"la más reciente"* o *"último control"*.
* **Actividad y Contraste en Hallazgos Multilínea**: La evaluación de actividad (`"inestabilidad lesional"`, `"nuevas topografías"`, `"actividad actual lesional"` -> `Activa`; `"sin actividad"`, `"inactivas"` -> `Sin actividad reportada`) y realce de contraste (`"refuerzo marginal"`, `"realce"`, `"volcado de Gd"` -> `Captante`; `"sin captar"`, `"Gd. iv(-)"`, `"sin volcado"` -> `No captante`) debe computarse sobre el bloque consolidado de hallazgos, no únicamente sobre la primera línea.
* **LCR y Bandas Oligoclonales**: Reconocer el signo `+` inmediatamente tras el paréntesis o mención de bandas (ej. `(con suero normal)+`) como bandas positivas.
* **Potenciales Evocados**: Ante órdenes con subtítulo multimodality (ej. *"Visuales, Auditivos y SomatoSensitivos: 10/11/08: Visuales con P100 prolongado"*), filtrar los encabezados colectivos que no contengan descriptores de resultados fisiológicos o patológicos, clasificando con precisión la modalidad individual informada (`PEV`).

### 5.5. Delimitación de Secciones y Datos Administrativos
* **Números de Afiliado Complejos y Normalización de Cabeceras**: Obras sociales y prepagas argentinas (PAMI, IOMA, OSDE) utilizan identificadores de afiliado que contienen espacios intermedios y sufijos alfanuméricos de parentesco o categoría (ej. `620 135519228 GP00`, `9730958955/00`, `G 115795870/00`). Las expresiones regulares nunca deben detenerse en el primer espacio en blanco, sino capturar el segmento administrativo completo de la línea hasta la siguiente etiqueta o delimitador de campo, ignorando guiones vacíos (`-------------`).
* **Clasificación Semántica de Antecedentes Familiares**:
  * **Problema y Riesgo Clínico**: Cuando un médico titula una sección de manera genérica o abreviada (*"Antecedente destacable:"*, *"Antecedentes de relevancia:"*, *"APP:"*), con frecuencia incluye patologías de familiares directos (*"Madre (fallecida recientemente), más de 20 años soportó Esclerosis Múltiple"*). Si el extractor vuelca ese texto en `antecedentes` (personales), la interfaz gráfica del frontend renderiza el texto bajo el rótulo **`Antecedentes Personales`**, induciendo a un error clínico severo (parece que la paciente padeció 20 años de EM o falleció).
  * **Solución Implementada**: En `nlp_service.py`, dentro de la función `_extract_antecedentes_bloque`, aunque no exista el subtítulo formal *"Antecedentes familiares"*, toda línea cuyo sujeto gramatical o clínico comience por un familiar directo (`^(?:la\s+|el\s+)?(?:madre|padre|herman[oa]s?|hij[oa]s?|abuel[oa]s?|t[ií][oa]s?|familiar(?:es)?)\b`) es reclasificada de forma determinista al bloque `antecedentes_familiares`.
  * **Resultado en Frontend**: Se activa automáticamente la tarjeta visual de **Antecedentes Familiares** con su ícono representativo (`Users`), preservando la tarjeta de Antecedentes Personales libre de datos espurios.

---

## 6. Mantenimiento y Evolución de este Documento

Este archivo es el **archivo histórico de referencia técnica** para las reglas de grano fino y patrones quirúrgicos de NeuroSoft.
