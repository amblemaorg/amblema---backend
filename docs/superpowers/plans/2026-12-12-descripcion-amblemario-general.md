# Descripción General AmbLeMario — Plan de Implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Permitir configurar desde el backoffice (**Contenido → Ajustes PECA → AmbLeMario**) una descripción HTML general por cada actividad y gráfico de lapso para que todos los PECA la hereden por defecto en su AmbLeMario (web y PDF), preservando la prioridad de cualquier edición hecha por un coordinador, además de corregir el ítem de menú `Amblemario` → `AmbLeMario`.

**Architecture:** Las descripciones generales se almacenan en `SchoolYear.pecaSetting.yearbookDescriptions` (separado de `yearbookOrder` para que restablecer el orden nunca borre textos). `PecaProjectService.getYearbookData()` resuelve el *fallback* (descripción propia del PECA > descripción general del año escolar) para actividades y diagnósticos, mientras `YearbookService.save()` evita congelar el texto general como edición propia cuando el coordinador solo guarda imágenes u otros campos. En `amblema-backoffice` se agrega la columna `Descripción` con ícono de lápiz y modal `ngx-quill` ("Descripción AmbLeMario"); en `amblema-front` se protege el merge con `lastYearBookRequest` para no pisar el *fallback* con cadenas vacías.

**Tech Stack:** Python 2.7/3.6 (Flask, Flask-RESTful, MongoEngine, `unittest`), Angular 11 (`@nebular/theme`, `ngx-quill`), Docker.

---

## Global Constraints

- **Compatibilidad Python 2.7 (prod) y 3.6 (Docker local):** sin f-strings, usar `# -*- coding: utf-8 -*-` y prefijo `u'...'` en literales con acentos.
- **No romper contratos JSON existentes:** `GET /pecasetting/yearbookorder` mantiene su estructura (`lapse1`, `lapse2`, `lapse3`) agregando únicamente `description` (`string`, `""` por defecto) en cada ítem.
- **Copy exacto:**
  - Ítem de menú en backoffice: `AmbLeMario`.
  - Encabezado de columna en tabla: `Descripción` (al final de la tabla).
  - Título del modal: `Descripción AmbLeMario`.
- **Editor HTML enriquecido:** mismo toolbar `ngx-quill` que el AmbLeMario (`bold`, `italic`, `underline`, `strike`, listas `ordered`/`bullet`, `link`, `clean`) y contador de caracteres alineado a `yearbook-form-config.json` (1300 para actividades, 800 para gráficos).
- **Alcance:** aplica tanto a filas `type: 'activity'` como a filas `type: 'graphic'`.
- **Reglas del ecosistema:** no generar `dist/` en backoffice ni front; verificar backoffice y front con `tsc --noEmit` y `ng build --aot=true --output-path=/tmp/aot-check` (y borrar `/tmp/aot-check`); pruebas backend solo en `amblema_testing`.

## Review Focus

1. **HTML vacío de Quill (`<p><br></p>`, `<p>&nbsp;</p>`):** si un usuario o coordinador borra todo el contenido del editor, Quill devuelve etiquetas vacías; debe normalizarse a `""` para que vuelva a aplicar el *fallback* (en PECA) o limpie la descripción general (en backoffice).
2. **Restablecer orden por defecto (`PUT /pecasetting/yearbookorder/<lapse>` con `items: []`):** NO debe borrar las descripciones generales guardadas para ese lapso.
3. **Coordinador sube fotos sin editar la descripción general:** `YearbookService.save()` no debe interpretar el texto general recibido desde el front como un cambio de descripción ni congelarlo en `peca.lapseN.<act>.yearbook.description`.
4. **PECA con historial de solicitudes (`lastYearBookRequest` en `amblema-front`):** si una solicitud previa guardó `""` en una actividad o diagnóstico que el coordinador no editó, el merge en `yearbook-page.component.ts` no debe pisar la descripción general que vino del backend.
5. **Permisos del menú tras renombrar `Amblemario` → `AmbLeMario`:** `pages-menu-service.ts` busca la opción del menú por título; debe actualizarse (preferiblemente buscando por `link`) para que la regla de visibilidad por `ACTIVITY_VIEW` siga funcionando.

---

## Mapa de tareas, modelos y esfuerzo (máximo: Medium)

| # | Repositorio | Tarea | Modelo recomendado | Nivel de esfuerzo |
|---|---|---|---|---|
| 1 | `amblema---backend` | Modelo `YearbookDescriptions`, helper HTML, servicio y endpoint `PUT /pecasetting/yearbookorder/<lapse>/description` + pruebas | **Estándar** | **Medium** |
| 2 | `amblema---backend` | Fallback en `PecaProjectService.getYearbookData()` y protección de falsos overrides en `YearbookService.save()` + pruebas | **Estándar** | **Medium** |
| 3 | `amblema-backoffice` | Corregir menú `AmbLeMario`, servicio, modal `Descripción AmbLeMario` (`ngx-quill`) y columna `Descripción` con lápiz | **Estándar** | **Medium** |
| 4 | `amblema-front` | Preservar *fallback* de descripciones al fusionar `lastYearBookRequest` en `yearbook-page.component.ts` | **Flash** | **Low** |
| 5 | Los 3 repos | Verificación integral (batería backend, `tsc` + AOT en backoffice y front, checklist manual) | **Flash** | **Low** |

---

### Task 1: Backend — Modelo y API de descripciones generales del AmbLeMario

> **Modelo recomendado:** Estándar · **Esfuerzo:** Medium

**Files:**
- Modify: `amblema---backend/app/models/peca_setting_model.py:134-156`
- Modify: `amblema---backend/app/services/yearbook_order_service.py:1-148`
- Modify: `amblema---backend/app/controllers/yearbook_order_controller.py:1-32`
- Modify: `amblema---backend/app/__init__.py:365-370`
- Test: `amblema---backend/app/tests/integration/yearbook_order_test.py`

**Interfaces:**
- Produces:
  - `YearbookDescriptionItem(key: str, description: str)` y `YearbookDescriptions(lapse1, lapse2, lapse3)` en `PecaSetting.yearbookDescriptions`.
  - `normalize_html_description(value: str) -> str` en `yearbook_order_service.py`: devuelve `""` si al quitar etiquetas HTML, `&nbsp;` y espacios queda vacío; en caso contrario devuelve `value`.
  - `DIAGNOSTIC_FIELD_MAP` en `yearbook_order_service.py`: mapeo `{ 'diagnosticEnvironmental': 'environmentalDiagnosticAnalysis', 'diagnosticReading': 'readingDiagnosticAnalysis', 'diagnosticMath': 'mathDiagnosticAnalysis', 'diagnosticLogic': 'logicDiagnosticAnalysis' }`.
  - `YearbookOrderService.getDescriptionsMap(pecaSetting) -> dict`: retorna `{'1': {key: desc}, '2': {...}, '3': {...}}`.
  - `GET /pecasetting/yearbookorder`: cada ítem incluye `'description': str` (`""` si no tiene).
  - `PUT /pecasetting/yearbookorder/<lapse>/description`: payload `{"key": "<key>", "description": "<html>"}`; valida `lapse in ('1','2','3')` y `key in validKeys`; retorna `{'lapse<N>': resolveLapse(...)}`, `200`.

- [ ] **Step 1: Escribir pruebas que fallen en `yearbook_order_test.py`**

Agregar en `amblema---backend/app/tests/integration/yearbook_order_test.py`:
- `test_save_and_clear_description_for_activity_and_graphic`: guarda descripción HTML en `'ambleCoins'` (actividad) y `'diagnosticReading'` (gráfico); verifica que `GET /pecasetting/yearbookorder` la devuelve; envía `'<p><br></p>'` para limpiar y verifica que queda `""`.
- `test_reset_order_preserves_descriptions`: guarda descripción en `'ambleCoins'`, guarda orden custom, luego resetea orden (`PUT .../1` con `items: []`) y verifica que `'ambleCoins'` conserva su descripción.
- `test_save_description_validations`: `lapse='4'` → 400, `key='inexistente'` → 400, sin año escolar activo → 404.

- [ ] **Step 2: Ejecutar las pruebas para verificar que fallan**

Run: `docker exec amblema_development_back sh -c 'cd /home && python -m unittest app.tests.integration.yearbook_order_test -v'`
Expected: FAIL (ruta `/description` no existe / campo `description` ausente).

- [ ] **Step 3: Implementar modelo, servicio, controlador y ruta**

1. En `app/models/peca_setting_model.py`: agregar `YearbookDescriptionItem`, `YearbookDescriptions` y `yearbookDescriptions = fields.EmbeddedDocumentField(YearbookDescriptions)` en `PecaSetting`.
2. En `app/services/yearbook_order_service.py`:
   - Agregar `DIAGNOSTIC_FIELD_MAP` y `normalize_html_description(value)`.
   - Agregar `getDescriptionsMap(self, pecaSetting)` y poblar `item['description']` en `resolveLapse()`.
   - Agregar `saveDescription(self, lapse, jsonData)` validando `lapse`, `schoolYear` activo y `key in validKeys`, actualizando o eliminando la entrada en `schoolYear.pecaSetting.yearbookDescriptions['lapse{}'.format(lapse)]`.
3. En `app/controllers/yearbook_order_controller.py`: agregar `YearbookDescriptionHandlerController(Resource)` con `put(self, lapse)` protegido con `@jwt_required`.
4. En `app/__init__.py`: registrar `YearbookDescriptionHandlerController` en `'/pecasetting/yearbookorder/<string:lapse>/description'`.

- [ ] **Step 4: Ejecutar pruebas y verificar que pasan**

Run: `docker exec amblema_development_back sh -c 'cd /home && python -m unittest app.tests.integration.yearbook_order_test -v'`
Expected: OK en todas las pruebas (existentes y nuevas).

---

### Task 2: Backend — Fallback en `getYearbookData()` y protección de overrides en `YearbookService.save()`

> **Modelo recomendado:** Estándar · **Esfuerzo:** Medium

**Files:**
- Modify: `amblema---backend/app/services/peca_project_service.py:412-584`
- Modify: `amblema---backend/app/services/peca_yearbook_service.py:38-46, 177-236`
- Test: `amblema---backend/app/tests/integration/yearbook_order_test.py` (o nuevo `app/tests/integration/yearbook_default_description_test.py`)

**Interfaces:**
- Consumes: `YearbookOrderService().getDescriptionsMap(pecaSetting)`, `DIAGNOSTIC_FIELD_MAP`, `normalize_html_description` de Task 1.
- Produces:
  - `PecaProjectService.getYearbookData()` devuelve la descripción general del año escolar cuando la descripción propia de la actividad o análisis de diagnóstico en el PECA está vacía (`normalize_html_description(...) == ''`), y la del coordinador cuando tiene contenido.
  - `YearbookService.activity_changed(self, current, activity, default_description='')`: compara contra la descripción efectiva (`current.description` si no está vacía, o `default_description`). Si el coordinador solo cambió imágenes sin alterar la descripción general (y `current.description` está vacío), no guarda el texto general dentro de `data_save` (envía `''` en `activity['description']` para mantener herencia). Mismo criterio para los 4 análisis de diagnóstico en `save()`.

- [ ] **Step 1: Escribir pruebas de integración que fallen**

Crear `amblema---backend/app/tests/integration/yearbook_default_description_test.py` cubriendo:
- `test_peca_inherits_default_descriptions_for_activity_and_graphic`: configura descripciones generales en `ambleCoins` y `diagnosticReading`; consulta el PECA (`GET /pecaprojects/<pecaId>`) y verifica que `yearbook.lapse1` trae ambos textos en `activities` y `readingDiagnosticAnalysis`.
- `test_coordinator_custom_description_overrides_default`: guarda y aprueba una descripción propia del coordinador en `ambleCoins` y `diagnosticReading`; verifica que prevalece sobre la general incluso si luego cambia la general.
- `test_saving_only_images_does_not_freeze_default_description`: PECA sin descripción propia hereda la general; coordinador guarda solo una foto en `ambleCoins` enviando la misma descripción general; verifica que en `data_save` / tras aprobar, `peca.lapse1.ambleCoins.yearbook.description` permanece `""` y sigue reflejando futuros cambios de la descripción general.
- `test_clearing_custom_description_falls_back_to_default`: si el coordinador limpia su descripción (`<p><br></p>`), vuelve a mostrarse la general.

- [ ] **Step 2: Ejecutar las pruebas para verificar que fallan**

Run: `docker exec amblema_development_back sh -c 'cd /home && python -m unittest app.tests.integration.yearbook_default_description_test -v'`
Expected: FAIL.

- [ ] **Step 3: Implementar *fallback* en `getYearbookData()` y protección en `YearbookService.save()`**

1. En `app/services/peca_project_service.py` (`getYearbookData`):
   - Cargar `SchoolYear.objects(id=peca.schoolYear.id).only('pecaSetting').first()` una sola vez y obtener `defaults = YearbookOrderService().getDescriptionsMap(schoolYear.pecaSetting if schoolYear else None)`.
   - Para cada lapso `1..3`:
     - Aplicar *fallback* a los 4 campos de `DIAGNOSTIC_FIELD_MAP` en `data['lapse{}'.format(i)]` cuando `normalize_html_description(data[lapseKey].get(field)) == ''`.
     - Aplicar *fallback* a cada actividad en `lapseData['activities']` cuando `normalize_html_description(act['description']) == ''`.
2. En `app/services/peca_yearbook_service.py`:
   - Cargar `defaults` del año escolar del PECA una sola vez en `save()`.
   - En diagnósticos (`lapse1..3`): comparar contra `effective = yearbook[field][diagField] if normalize_html_description(yearbook[field][diagField]) else defaults[lapseStr].get(diagKey, '')`. Si el valor enviado normalizado coincide con `effective` (y el PECA no tiene valor propio), omitir de `data_save`. Si el coordinador borró su propio valor (`normalize_html_description(submitted) == ''`), guardar `""`.
   - En `activity_changed(self, current, activity, default_description='')`: calcular `effective_desc` y, si `current.description` está vacío y `normalize_html_description(activity.get('description')) == normalize_html_description(default_description)`, tratar la descripción como sin cambios (y si solo cambiaron imágenes, asignar `activity = dict(activity, description='')` antes de añadir a `data_save[field]['activities']`).

- [ ] **Step 4: Ejecutar pruebas nuevas y de regresión de yearbook**

Run: `docker exec amblema_development_back sh -c 'cd /home && python -m unittest app.tests.integration.yearbook_default_description_test app.tests.integration.yearbook_order_test app.tests.integration.peca_yearbook_test -v'`
Expected: PASS.

---

### Task 3: Backoffice — Menú `AmbLeMario`, columna `Descripción` y modal `Descripción AmbLeMario`

> **Modelo recomendado:** Estándar · **Esfuerzo:** Medium

**Files:**
- Modify: `amblema-backoffice/src/app/pages/pages-menu.ts:179-183`
- Modify: `amblema-backoffice/src/app/pages/pages-menu-service.ts:234-242`
- Modify: `amblema-backoffice/src/app/services/yearbook-order.service.ts`
- Create: `amblema-backoffice/src/app/pages/main-content/peca-setting/yearbook-order/yearbook-description-modal/yearbook-description-modal.component.ts`
- Create: `amblema-backoffice/src/app/pages/main-content/peca-setting/yearbook-order/yearbook-description-modal/yearbook-description-modal.component.html`
- Create: `amblema-backoffice/src/app/pages/main-content/peca-setting/yearbook-order/yearbook-description-modal/yearbook-description-modal.component.scss`
- Modify: `amblema-backoffice/src/app/pages/main-content/peca-setting/yearbook-order/yearbook-order.module.ts`
- Modify: `amblema-backoffice/src/app/pages/main-content/peca-setting/yearbook-order/yearbook-order.component.ts`
- Modify: `amblema-backoffice/src/app/pages/main-content/peca-setting/yearbook-order/yearbook-order.component.html`
- Modify: `amblema-backoffice/src/app/pages/main-content/peca-setting/yearbook-order/yearbook-order.component.scss`

**Interfaces:**
- Consumes: `GET /pecasetting/yearbookorder` (ahora con `description`) y `PUT /pecasetting/yearbookorder/<lapse>/description` de Task 1.
- Produces:
  - Menú lateral corregido a `AmbLeMario` (con búsqueda por `link` en `pages-menu-service.ts`).
  - `YearbookOrderService.saveYearbookDescription(lapse: string, key: string, description: string)`.
  - Columna final `Descripción` en la tabla de `YearbookOrderComponent` con botón de lápiz (`edit-2-outline`) para actividades y gráficos (indicador visual si ya tiene descripción configurada).
  - Modal `YearbookDescriptionModalComponent` con título `Descripción AmbLeMario`, `<quill-editor>` con toolbar igual al AmbLeMario (`bold`, `italic`, `underline`, `strike`, `ordered`/`bullet`, `link`, `clean`) y contador de caracteres (1300 actividades / 800 gráficos).

- [ ] **Step 1: Corregir ítem de menú `AmbLeMario`**

1. En `src/app/pages/pages-menu.ts:180`: cambiar `title: "Amblemario"` → `title: "AmbLeMario"`.
2. En `src/app/pages/pages-menu-service.ts:235-237`: buscar por `option.link === '/pages/content/peca-setting/yearbook-order'` en lugar de `option.title === 'Amblemario'`.

- [ ] **Step 2: Extender `YearbookOrderService`**

En `src/app/services/yearbook-order.service.ts`:
- Añadir `description?: string;` a `YearbookOrderItem`.
- Añadir `saveYearbookDescription(lapse: string, key: string, description: string): Observable<Partial<YearbookOrder>>` haciendo `PUT ${environment.api}${this.YEARBOOK_ORDER}/${lapse}/description` con `{ key, description }`.

- [ ] **Step 3: Crear `YearbookDescriptionModalComponent` y registrarlo en `YearbookOrderModule`**

1. Crear `yearbook-description-modal.component.{ts,html,scss}`:
   - Inputs recibidos vía `NbDialogService` `context`: `lapse: string`, `item: YearbookOrderItem`, `canEdit: boolean`.
   - Encabezado de `nb-card`: `Descripción AmbLeMario` y subtítulo con `item.name` y `Lapso {{ lapse }}`.
   - `<quill-editor>` con `quillModules` idéntico a `form-review.component.ts` (`['bold', 'italic', 'underline', 'strike']`, `[{ list: 'ordered' }, { list: 'bullet' }]`, `['link']`, `['clean']`), `readOnly: !canEdit`, límite máximo de texto plano (`1300` si `item.type === 'activity'`, `800` si `item.type === 'graphic'`) con contador visible y bloqueo de guardado si excede el límite.
   - Al guardar, invoca `yearbookOrderService.saveYearbookDescription(...)`, muestra toastr y cierra con `dialogRef.close(res)`.
2. En `yearbook-order.module.ts`: importar `NbDialogModule.forChild()`, `NbIconModule`, `NbTooltipModule`, `QuillModule` y declarar `YearbookDescriptionModalComponent` (y añadirlo a `entryComponents` si el proyecto usa compatibilidad pre-Ivy).

- [ ] **Step 4: Agregar columna `Descripción` con ícono de lápiz en `YearbookOrderComponent`**

1. En `yearbook-order.component.html`:
   - Agregar `<th class="col-description">Descripción</th>` al final de `<thead>`.
   - En cada `<tr>`, agregar `<td class="col-description">` con botón ghost/outline e ícono `<nb-icon icon="edit-2-outline">` que llama a `openDescriptionModal(lapse, item)` (resaltado sutil cuando `hasDescription(item)` es verdadero y tooltip descriptivo).
   - Actualizar `colspan="3"` → `colspan="4"` en `.empty-row`.
2. En `yearbook-order.component.ts`: inyectar `NbDialogService`, implementar `openDescriptionModal(lapse, item)` (al cerrar con resultado, actualizar `this.items[lapse]`) y `hasDescription(item)`.
3. En `yearbook-order.component.scss`: estilos de `.col-description` alineada al centro y estado visual de descripción configurada.

- [ ] **Step 5: Verificar `tsc` y compilación AOT en backoffice**

Run:
```bash
docker exec amblema-backoffice-dev-qa sh -c 'cd /app && npx tsc -p tsconfig.app.json --noEmit'
docker exec amblema-backoffice-dev-qa sh -c 'cd /app && NODE_OPTIONS=--max-old-space-size=4096 npx ng build --aot=true --output-path=/tmp/aot-check --optimization=false --source-map=false --build-optimizer=false 2>&1 | grep -iE "error|Build at"; rm -rf /tmp/aot-check'
```
Expected: 0 errores de TypeScript y `Build at:` sin errores (sin modificar `dist/`).

---

### Task 4: Front — Preservar *fallback* en merge con `lastYearBookRequest`

> **Modelo recomendado:** Flash · **Esfuerzo:** Low

**Files:**
- Modify: `amblema-front/src/app/peca/peca-page/pages/yearbook-page.component.ts:175-315`

**Interfaces:**
- Consumes: payload `yearbook` de `GET /pecaprojects/<pecaId>` con descripciones resueltas desde Task 2.
- Produces: `newYearBook` en `YearbookPageComponent` conserva la descripción general proveniente de `currentYearBook` siempre que el campo correspondiente en `lastYearBookRequest` esté vacío (incluyendo HTML vacío como `<p><br></p>`), tanto en actividades como en los 4 diagnósticos de los 3 lapsos (propagándose automáticamente a `yearbook-config.ts` y al PDF en `amblemario-mapper.ts` → `yearbook-pdf-template.component.ts`).

- [ ] **Step 1: Agregar helper `hasRichTextContent(value: string): boolean` y aplicarlo al merge de lapsos 1, 2 y 3**

En `amblema-front/src/app/peca/peca-page/pages/yearbook-page.component.ts`:
- Helper privado `hasRichTextContent(value: any): boolean`: retorna `false` si `!value`; quita etiquetas HTML, `&nbsp;` y espacios, y retorna `cleaned.length > 0`.
- En el bloque `if (isInApproval || yearbookHasNotApprovedRequest)` para `lapse1`, `lapse2` y `lapse3`:
  - Actividades: `const descriptionReturnValue = activityRequested.length > 0 && hasRichTextContent(activityRequested[0].description) ? activityRequested[0].description : (activity.description || '');`
  - Diagnósticos (`logicDiagnosticAnalysis`, `mathDiagnosticAnalysis`, `readingDiagnosticAnalysis`, `environmentalDiagnosticAnalysis`): si `hasRichTextContent(lastYearBookRequest.lapseN.<field>)`, usar el de `lastYearBookRequest`; si no, usar `currentYearBook.lapseN.<field> || ''`.

- [ ] **Step 2: Verificar `tsc` y compilación AOT en front**

Run:
```bash
docker exec angular_amblema sh -c 'cd /app && npx tsc -p tsconfig.app.json --noEmit && NODE_OPTIONS=--max-old-space-size=4096 npx ng build --aot=true --output-path=/tmp/aot-check --optimization=false --source-map=false --build-optimizer=false 2>&1 | grep -iE "error|Build at|Hash:"; rc=$?; rm -rf /tmp/aot-check; exit $rc'
```
Expected: 0 errores y `Build at:` exitoso (sin modificar `dist/`).

---

### Task 5: Verificación integral y checklist manual

> **Modelo recomendado:** Flash · **Esfuerzo:** Low

**Files:**
- Verify only (sin edición de código).

- [ ] **Step 1: Ejecutar batería completa de pruebas del backend**

Run:
```bash
docker exec amblema_development_back sh -c 'cd /home && python -m coverage run --source=app --omit="app/tests/*,app/scripts/*" -m unittest discover -s app/tests -p "*_test.py" -t . && python -m coverage report'
```
Expected: 0 fallos (solo ~21 skips conocidos de PDF sin PyMuPDF/Ghostscript).

- [ ] **Step 2: Verificación manual paso a paso**

1. **Backoffice (`http://localhost:2004`, `ambleadministrador@gmail.com` / `12345678`):**
   - Menú **Contenido → Ajustes PECA**: confirmar que el ítem dice **AmbLeMario**.
   - Entrar a **AmbLeMario**: verificar columna final **Descripción** con ícono de lápiz en actividades y gráficos.
   - Abrir modal en una actividad (ej. *AmbLeMonedas*, Lapso 1) y en un gráfico (ej. *Gráfico de lectura*, Lapso 1), guardar texto HTML con negritas/viñetas y confirmar persistencia al recargar.
   - Presionar *Restablecer orden por defecto* y confirmar que las descripciones no se pierden.
2. **Front (`http://localhost:2005` vía Backoffice → Proyectos → `2026 - 2027` → vista PECA → AmbLeMario):**
   - PECA sin descripción propia: confirmar que muestra las descripciones generales en web y al abrir la vista PDF (`/pdf-template/...`).
   - Editar la descripción como coordinador en ese PECA y guardar: confirmar que prevalece la edición del coordinador en web y PDF.
   - En otro PECA sin edición propia, cambiar la descripción general en backoffice y confirmar que se refleja automáticamente.
