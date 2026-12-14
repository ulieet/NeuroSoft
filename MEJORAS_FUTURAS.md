# Hoja de Ruta y Mejoras Futuras — NeuroDatAR

Este documento registra las mejoras identificadas a partir de la auditoría técnica sobre las **267 historias clínicas reales** cargadas (`265 .doc`, `2 .docx`, `33` pacientes con DNI / `28` con EM) para retomar en próximas iteraciones.

> [!NOTE]
> **Línea base al 13/12/2026:** Top 5 de auditoría completado (`report_service.py` saneado, `paciente.nombre` blindado en Capa 0.5/1, reglas DMT de rotaciones/suspensiones negadas/enumeraciones, rescate de `original_filename`/`forma`/`EDSS`/`DNI.:`, y filtro `?dni=` + robustez en `/analisis/detalle`). Suite de regresión: **20/20 PASS**.

---

## 1. Aprovechamiento de Datos Reales de las Historias Clínicas (Prioridad Alta)

- [ ] **Reprocesamiento seguro de borradores pendientes:** crear un script o endpoint administrativo que reprocese únicamente las historias en estado `pendiente_validacion` (sin tocar las `validada`), para reflejar en `./backend/data/historias/` y PostgreSQL todas las mejoras del extractor (5 DNIs rescatados de *Benitez* y *Cardoso*, nombres recuperados de cartas de *Cáceres*, EDSS `4.0`, forma `RR`, DMTs corregidos y limpieza de 10 nombres corruptos).
- [ ] **Vinculación de historias sin DNI (~19 restantes):** pacientes como *Berri*, *Berrueta*, *Bollon*, *Brianese*, *Bustamante* y consultas antiguas de *Battista* cuentan con **Nº de afiliado** y **Nombre/Apellido**, pero hoy quedan excluidos de `/pacientes`, `/analisis` y `/reportes` porque la clave única es exclusivamente `clean_dni`. Evaluar vinculación secundaria por `nro_afiliado` o asignación manual al validar.
- [ ] **Lectura de tablas en `.docx` (`backend/app/utils/extract_text.py`):** extender `_extract_from_docx` para recorrer también `doc.tables` además de `doc.paragraphs`, evitando pérdida de datos filiatorios en documentos tabulados.

---

## 2. Evolución Clínica de `/analisis` y `/reportes` (Prioridad Alta)

- [ ] **Línea temporal integral en `/analisis/detalle`:** superponer los hitos ya extraídos por el NLP (**RMN activa/captante**, **brotes clínicos**, **LCR/BOC**) junto a la curva de EDSS y los cambios de DMT para visualizar criterios **NEDA-3 por paciente**.
- [ ] **Gráfico real de *"Actividad Lesional Bianual"* en `/reportes`:** reemplazar el único punto `"Actual"` en `report_service.py` por una agrupación real por bienio (`2012–2013`, `2014–2015`, ..., `2020–2021`) aprovechando las RMNs fechadas de la cohorte.
- [ ] **Exponer nuevos KPIs en la UI de `/reportes` (`frontend/medical-system/app/reportes/page.tsx`):** mostrar los indicadores ya calculados por el backend (`porcentaje_femenino`, `tiempo_a_edss_6_0_promedio`) y aclarar en el subtítulo cuántos pacientes pertenecen a la subcohorte de EM (`pacientes_em` sobre `total_pacientes`).
- [ ] **Enriquecer tarjeta de Estabilidad NEDA-3 en `/reportes`:** mostrar la fracción evaluable real (ej. `X de Y pacientes EM estables`), aclarar los 3 criterios (*sin brotes, progresión EDSS ni RMN activa*), agregar desglose de qué criterio generó actividad en los pacientes no-NEDA-3 (*RMN / brotes / EDSS*) y aplicar semáforo de color dinámico según el porcentaje.

---

## 3. Ciclo de Aprendizaje Médico (Diferencial del Producto)

- [ ] **Interfaz de Aprendizaje / Perfil Médico:** dar visibilidad en el frontend a los endpoints ya implementados en `backend/app/api/medicos.py` (`feedback_analyzer.py`, sugerencias de glosario, aprobación/rechazo y evaluación A/B de `eval_service.py`) para cerrar el ciclo de mejora continua a medida que los médicos validan historias.

---

## 4. Higiene Técnica, Producto y Escalabilidad

- [ ] **Escalabilidad a miles de historias:** mover paginación y filtros complejos al backend aprovechando los índices relacionales y `GIN` (`JSONB`) de PostgreSQL en `storage_service.py`.

---

## Orden Sugerido al Retomar

1. **Reprocesar borradores pendientes** para ver de inmediato todas las correcciones en los datos cargados.
2. **Completar `/reportes`** (KPIs nuevos en UI + tarjeta NEDA-3 enriquecida + serie bianual real de RMN).
3. **Enriquecer `/analisis/detalle`** con RMN/brotes en la línea temporal.
