# Hoja de Ruta y Mejoras Futuras — NeuroDatAR

Este documento registra únicamente las mejoras pendientes para futuras iteraciones.

> [!NOTE]
> **Ya implementado al 14/12/2026:** Rebranding a **NeuroDatAR**, auditoría completa del extractor (Capa 0.5/1, tablas `.docx`, vinculación secundaria de historias sin DNI, suite **20/20 PASS**), **Validación por Excepción** (`249/267` auto-validables y alertas concretas en `/historias` + resolución en bloque al completar DNI), reportes generales con serie bianual real de RMN, tarjeta NEDA-3 enriquecida con semáforo y `gender-guesser` offline, línea temporal integral en `/analisis/detalle` (RMN, brotes, BOC, NEDA-3 individual) y `tsc --noEmit` en **0 errores**.

---

## Mejoras Pendientes

- [ ] **Escalabilidad a miles de historias:** mover paginación y filtros complejos al backend aprovechando los índices relacionales y `GIN` (`JSONB`) de PostgreSQL en `storage_service.py`.
