# Changelog

Histórico de releases de `amblema---backend` basado en los hitos fusionados en `master`.
Adopta versionado semántico (`vMAJOR.MINOR.PATCH`):
- **MAJOR:** cambios incompatibles de plataforma/arquitectura o contratos de API (ej. `v2.0.0` Python 3.12 + Docker).
- **MINOR:** nuevos módulos o funcionalidades retrocompatibles.
- **PATCH:** correcciones de bugs, ajustes de configuración o seguridad.

### Cómo publicar una nueva release

1. Actualizar este `CHANGELOG.md` con una nueva sección `## vX.Y.Z (AAAA-MM-DD)`.
2. Crear y subir el tag anotado sobre `master`:
   ```bash
   git tag -a vX.Y.Z -m "Release vX.Y.Z - <resumen>"
   git push origin vX.Y.Z
   ```
3. Publicar la GitHub Release:
   ```bash
   gh release create vX.Y.Z --title "vX.Y.Z — <resumen>" --notes "<notas>" --latest
   ```

---

## v2.1.1 (2026-12-30)

- **CORS producción:** incluir `https://backoffice.amblema.org` en los orígenes por defecto de `ProductionConfig` (`instance/config.py`), con prueba unitaria en `config_security_test.py` y comentario actualizado en `.env.prod.example`.

## v2.1.0 (2026-12-30)

- **Vademécum (R2):** integración completa del módulo backend de Vademécum y migración de su sintaxis a Python 3.12 (f-strings, limpieza Py2 y umbral Pillow 10) (PR #141).
- **Producción:** variables de entorno y volumen persistente de Vademécum en `.env.prod.example` y `docker-compose.prod.yml` (`48834ea`).
- **Releases:** adopción de `CHANGELOG.md`, tags anotados y GitHub Releases.

### Variables de entorno / Producción

- `VADEMECUM_JWT_SECRET_KEY` (requerida, distinta de `JWT_SECRET_KEY`)
- `VADEMECUM_WEB_URL` (default `https://vademecum.amblema.org`)
- `RECAPTCHA_SECRET_KEY` / `RECAPTCHA_MIN_SCORE` (opcional, default `0.5`)
- `CORS_ORIGINS` (lista separada por comas; en prod incluir `https://backoffice.amblema.org` hasta actualizar `_default_production_cors_origins()`)
- `VADEMECUM_MAX_UPLOAD_MB` (default `100`), `VADEMECUM_GHOSTSCRIPT_PRESET` (default `/ebook`), `VADEMECUM_GHOSTSCRIPT_TIMEOUT` (default `300`)
- `BACKEND_VADEMECUM_STORAGE_DIR` (volumen persistente montado en `/home/storage/vademecum`, fuera de `resources/`)

## v2.0.0 (2026-12-20)

- **Migración mayor (breaking change):** transición de Python 2.7 a **Python 3.12 / Flask 2.3**, modernización a f-strings y limpieza de código Python 2 (PR #139, PR #140).
- **Infraestructura:** `prod.Dockerfile`, `docker-compose.prod.yml` y `.env.prod.example` para despliegue contenerizado con Gunicorn.

### Cambios de despliegue

- Reemplaza la ejecución nativa Python 2.7 por imagen Docker `python:3.12-slim` con Gunicorn y Ghostscript.
- Requiere `.env.prod` basado en `.env.prod.example`.

## v1.5.0 (2026-12-12)

- **Coevaluación Docente HQS:** módulo de Coevaluación Docente AmbLeMa HQS, Premios HQS y descarga del AmbLeMario (PR #125).

## v1.4.0 (2026-11-19)

- **Seguridad:** validación de rutas al servir `/resources/images` y `/resources/files` (PR #119).
- **Nosotros:** galería de fotos de Aula Activa AmbLeMa (PR #120).
- **Estudiantes:** validación de grado y sección por fila en importación (PR #122).
- **AmbLeMario / Diagnóstico de ambiente:** sincronización de IAA al enviar el diagnóstico (PR #126) y ajustes al script `refresh_environmental_summaries` para resolución de ruta y variables de supervisor (PR #127, PR #128).
- **Tooling:** skill `script-produccion-backend` para scripts del servidor (PR #129).

## v1.3.0 (2026-10-30)

- **Performance:** mejoras de rendimiento en backend (PR #116, PR #117).
- **Importación de estudiantes:** errores devueltos con su código HTTP correspondiente (PR #118).

## v1.2.0 (2026-10-23)

- **AmbLePensum y quizzes:** contabilización de quizzes, módulo de visualización de respuestas y ajustes en secciones/diagnósticos (PR #99–#109, PR #115).
- **Solicitudes y autenticación:** corrección de fechas de año escolar en solicitudes, refresh token y correos de registro (PR #95, PR #101, PR #110).
- **Correcciones PECA y estudiantes:** emparejamiento estricto en importación de estudiantes, docentes eliminados en años no activos, orden de actividades, AmbLeMario y cambios de coordinador (PR #96–#98, PR #111–#114).

## v1.1.0 (2026-08-30)

- **Diagnósticos de ambiente:** desarrollo y ajustes de diagnósticos de ambiente y pasos (PR #92–#94).
- **Reportes e indicadores:** reportes de diagnósticos, ajustes de clasificados en estatus regional/nacional, estadísticos en el Home y foto de escuelas cercanas (PR #82–#91).

## v1.0.0 (2026-06-03)

- **Base 2026 (etapa Python 2.7):** mejoras de históricos e índices, script de refresco de summaries de olimpiadas, mejoras de carga del backoffice, ajustes en solicitudes/pasos e integración de correos salientes con Google Gmail API (hasta PR #81).
