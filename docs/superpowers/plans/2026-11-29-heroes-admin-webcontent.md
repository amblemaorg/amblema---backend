# Heroes administrables (Padrinos, Coordinadores y Blog) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Administrar desde el backoffice la imagen, el título y la descripción de los heroes de Padrinos, Coordinadores y Blog, y que el front público consuma esos tres valores desde la API, conservando los textos actuales como valores por defecto.

**Architecture:** El contrato vive en `WebContent` (`webcontent?page=<clave>`). Se añaden dos campos a `sponsorPage`/`coordinatorPage` y una página embebida nueva `blogPage`. El backoffice usa un formulario compartido de hero y un state/service nuevo sólo para Blog; el front reemplaza las constantes locales por datos de API. El CRUD de posts no se toca.

**Tech Stack:** Flask + MongoEngine + Marshmallow 3.14 (backend, sintaxis segura para prod), Angular 11 / NGXS / Reactive Forms con `providedIn: 'root'` (backoffice y front), Angular Universal (front). Todo npm/python se ejecuta dentro de Docker.

**Especificación:** `../specs/2026-11-29-heroes-admin-webcontent-design.md`.

## Preflight (una vez, antes de la Tarea 1)

- [ ] Confirmar que el trabajo es **AmbLeMa actual**, no Vademécum.
- [ ] Verificar ramas y árboles limpios:
  ```bash
  # en los tres repos
  git fetch origin
  git status --short
  ```
- [ ] Backend y backoffice: `git switch -c feat/hero-textos-webcontent origin/master`. **No** usar `vademecum-r2` como base en el backoffice.
- [ ] Front: `git branch --show-current`; si sigue en `ajustes-banner` con la PR #177 abierta, quedarse ahí. Si la PR ya se mergeó, `git switch master && git pull --ff-only && git switch -c feat/hero-textos-webcontent`.
- [ ] No hacer push, PR ni merge sin autorización del Ing. Fidel.

## Task 0 — Verificar WebP (sólo lectura)

**Propósito:** responder si las imágenes de contenido se guardan como WebP y dejar constancia, sin cambiar el pipeline en esta entrega.

- [ ] Ejecutar:
  ```bash
  grep -RniE "webp" amblema---backend/app/helpers amblema---backend/app/blueprints/web_content || true
  grep -RniE "webp" amblema-backoffice/src/app/_helpers amblema-backoffice/src/app/services || true
  grep -RniE "webp" amblema-front/src/app/web/shared/cover || true
  ```
- [ ] Confirmar el resultado esperado: backend guarda `.jpeg` progresivo o `.png` (`app/helpers/handler_images.py:97-108`) y rechaza `data:image/webp` (`validExtensions`, línea 33); backoffice re codifica a JPEG q=0.82 o PNG (`_helpers/image.helper.ts:39-43`); los `.webp` del front son assets estáticos, no heroes.
- [ ] Registrar en el ledger del plan la propuesta de seguimiento: WebP en upload con fallback JPEG + MIME en `/resources/images` + `<source type="image/webp">` en `web-cover` cuando exista variante. **No implementarla aquí.**

## Task 1 — Backend: pruebas RED del nuevo contrato

**Files:**
- Create: `app/tests/integration/web_content_hero_test.py`

- [ ] Crear el archivo de pruebas con `create_app("testing")`, `app_context().push()`, `self.client = self.app.test_client`, `json.loads(res.data)` y `drop_testing_database(self.db)` en `tearDown` (patrón de `web_content_about_test.py:39-65`). Usar rutas relativas de imagen para no subir archivos:
  ```python
  IMAGE = '/resources/images/webcontent/hero-test.jpg'

  def sponsor_payload(title='Titulo', description='Descripcion'):
      return {'sponsorPage': {
          'backgroundImage': IMAGE,
          'title': title,
          'description': description,
          'testimonials': [{
              'firstName': 'Ana', 'lastName': 'Perez', 'image': IMAGE,
              'function': 'Padrino', 'description': 'Testimonio'}],
          'steps': ['Paso 1'],
          'sponsors': []}}

  def coordinator_payload(title='Titulo', description='Descripcion'):
      return {'coordinatorPage': {
          'backgroundImage': IMAGE,
          'title': title,
          'description': description,
          'testimonials': [{
              'firstName': 'Ana', 'lastName': 'Perez', 'image': IMAGE,
              'function': 'Coordinador', 'description': 'Testimonio'}],
          'steps': ['Paso 1']}}
  ```
- [ ] Añadir pruebas RED:
  - `test_sponsor_page_round_trip_title_and_description`: POST `?page=sponsorPage` → 201; GET devuelve ambos campos.
  - `test_coordinator_page_round_trip_title_and_description`: igual con `coordinatorPage`.
  - `test_blog_page_round_trip`: POST `?page=blogPage` con `{'blogPage': {'title': 'Bienvenidos', 'description': 'Texto'}}` → 201; GET devuelve `backgroundImage` vacío y ambos textos.
  - `test_hero_text_rejects_blank_and_long`: título `''` y descripción de 501 caracteres devuelven 400 en las tres páginas.
  - `test_seed_defaults_is_idempotent`: insertar un `WebContent` con `sponsorPage`/`coordinatorPage` sin texto, llamar al helper dos veces y comprobar que los textos por defecto aparecen una sola vez y que un título ya editado no se sobrescribe.
- [ ] Ejecutar RED:
  ```bash
  docker exec amblema_development_back sh -c 'cd /home && python -m unittest app.tests.integration.web_content_hero_test -v'
  ```
  Esperado: fallos por campos ausentes en schema/modelo y por módulo de defaults inexistente.

## Task 2 — Backend: modelo, schema, defaults y GREEN

**Files:**
- Modify: `app/blueprints/web_content/models/sponsor_page_model.py`
- Modify: `app/blueprints/web_content/models/coordinator_page_model.py`
- Create: `app/blueprints/web_content/models/blog_page_model.py`
- Modify: `app/blueprints/web_content/models/web_content.py`
- Create: `app/helpers/web_hero_defaults.py`
- Modify: `manage.py`

- [ ] En `SponsorPage` añadir `title = StringField()` y `description = StringField()` junto a `backgroundImage`. En `SponsorPageSchema`, antes de `@post_load`:
  ```python
  title = fields.Str(required=True, validate=(not_blank, Length(max=200)))
  description = fields.Str(required=True, validate=(not_blank, Length(max=500)))
  ```
  Repetir en `CoordinatorPage` / `CoordinatorPageSchema`. Mantener `Meta.unknown = EXCLUDE`.
- [ ] Crear `blog_page_model.py` con cabecera `# -*- coding: utf-8 -*-`:
  ```python
  class BlogPage(EmbeddedDocument):
      backgroundImage = StringField()
      title = StringField(required=True)
      description = StringField(required=True)

  class BlogPageSchema(Schema):
      backgroundImage = MAImageField(validate=(validate_image), folder='webcontent')
      title = fields.Str(required=True, validate=(not_blank, Length(max=200)))
      description = fields.Str(required=True, validate=(not_blank, Length(max=500)))

      @post_load
      def make_document(self, data, **kwargs):
          return BlogPage(**data)
  ```
  La imagen es opcional a propósito: permite el fallback del front hasta el primer upload; al guardar desde el backoffice, el control la exige.
- [ ] En `web_content.py`: importar `BlogPage/BlogPageSchema`, añadir `blogPage = EmbeddedDocumentField(BlogPage)` al documento y `blogPage = fields.Nested(BlogPageSchema, required=False)` al schema. No marcar `blogPage` como `required=True` para no romper documentos anteriores a la migración.
- [ ] Crear `app/helpers/web_hero_defaults.py` con `u""` para los acentos; constantes exactas:
  - `SPONSOR_TITLE = u'¿Quién es un Padrino AmbLeMa?'`
  - `SPONSOR_DESCRIPTION` = texto actual de `amblema-front/src/app/web/pages/sponsors/sponsors.component.ts:82-83`.
  - `COORDINATOR_TITLE = u'¿Quién es el Coordinador AmbLeMa?'`
  - `COORDINATOR_DESCRIPTION` = texto actual de `coordinators.component.ts:59-60`.
  - `BLOG_TITLE = u'Bienvenidos'`
  - `BLOG_DESCRIPTION` = texto actual de `blog.component.ts:29-30`.
  - `ensure_web_hero_defaults()` obtiene `WebContent.objects().first()`; si no hay registro, crea uno sólo con `blogPage`. Para `sponsorPage`/`coordinatorPage` existentes rellena `title`/`description` **sólo si están vacíos** y reasigna el embebido; para `blogPage` crea o rellena con `backgroundImage=''`. Llamar `record.save()` una sola vez. Sin f-strings.
- [ ] En `manage.py`, junto a los `@manager.command` existentes:
  ```python
  @manager.command
  def seed_web_hero_defaults():
      from app.helpers.web_hero_defaults import ensure_web_hero_defaults
      return ensure_web_hero_defaults()
  ```
- [ ] Ejecutar GREEN y después la batería completa:
  ```bash
  docker exec amblema_development_back sh -c 'cd /home && python -m unittest app.tests.integration.web_content_hero_test -v'
  docker exec amblema_development_back sh -c 'cd /home && python -m coverage run --source=app --omit="app/tests/*,app/scripts/*" -m unittest discover -s app/tests -p "*_test.py" -t . && python -m coverage report'
  ```
  Es conocido que sin PyMuPDF/Ghostscript se omiten ~21 pruebas de PDF; no es regresión.
- [ ] `git diff --check` y commit backend: `fix(web): campos de texto e imagen para heroes de contenido web`.

## Task 3 — Backoffice: modelo, servicio y state de BlogPage

**Files:**
- Create: `src/app/_models/web/web-blog-page.model.ts`
- Create: `src/app/services/web-content/web-blog.service.ts`
- Create: `src/app/store/web-content/web-blog-page.action.ts`
- Modify: `src/app/_models/web/web-sponsor.model.ts`
- Modify: `src/app/_models/web/web-coordinator.model.ts`
- Modify: `src/app/pages/pages.module.ts`

- [ ] Añadir `title: string; description: string;` a `SponsorPage` y `CoordinatorPage`.
- [ ] Crear el modelo con `BlogPage` (`backgroundImage`, `title`, `description`) y `WebBlogPage` (`blogPage`).
- [ ] Crear `WebBlogService` con `@Injectable({ providedIn: 'root' })`, constante `webcontent?page=blogPage`, `getContentWebBlog()` y `setContentWebBlog(data)` con `reportProgress: true, observe: 'events'`, copiando `web-sponsor.service.ts:8-29`. Sin `HttpClient` en componentes.
- [ ] Crear `WebBlogPageState` con `@State<WebBlogPage>({ name: 'webblogpage', defaults: { blogPage: { backgroundImage: '', title: '', description: '' } } })`, selector `blogPage`, actions `GetWebBlogPage` y `SetWebBlogPage`, y whitelist explícita de los tres campos en el reducer. Patrón: `web-sponsor.action.ts:62-75,142-163`.
- [ ] Importar y registrar `WebBlogPageState` en el array de `NgxsModule.forRoot` de `pages.module.ts:62-100`. No crear un segundo `forRoot`.
- [ ] Verificar:
  ```bash
  docker exec amblema-backoffice-dev-qa sh -c 'cd /app && npx tsc -p tsconfig.app.json --noEmit'
  ```

## Task 4 — Backoffice: componente compartido de hero

**Files:**
- Create: `src/app/pages/main-content/web-content/_helpers/hero-form/hero-form.component.ts`
- Create: `src/app/pages/main-content/web-content/_helpers/hero-form/hero-form.component.html`
- Modify: `src/app/pages/main-content/web-content/_helpers/helper.module.ts`

- [ ] Componente `app-web-hero-form` con entradas: `[control]: FormGroup`, `[imageId]: string`, `[titleMax]: number = 200`, `[descriptionMax]: number = 500`, `[submitted]: boolean = false`.
- [ ] Template: un `app-input-img` enlazado a `control.get('backgroundImage')` con `[id]="imageId" [align]="'left'"`, un `app-input-custom` para `title` (`maxLength`, contador y validación) y un `app-text-area-custom` para `description`. Los mismos controles que ya usa `form-slider.component.html:5-18`.
- [ ] Declarar y exportar en `HelperModule` (ya importa `ReactiveInputModule`, `ReactiveTextAreaModule`, `ReactiveInputFileModule`; `helper.module.ts:16-44`). Sin estilos nuevos salvo espaciado Bootstrap.
- [ ] Verificar `tsc --noEmit`.

## Task 5 — Backoffice: Padrinos y Coordinadores usan el hero compartido

**Files:**
- Modify: `src/app/pages/main-content/web-content/sponsors/sponsors.component.ts` y `.html`
- Modify: `src/app/pages/main-content/web-content/coordinators/coordinators.component.ts` y `.html`
- Modify: `src/app/store/web-content/web-sponsor.action.ts` y `web-coordinator.action.ts`

- [ ] Añadir `title` y `description` a `formSponsor` / `form` con `Validators.required`, y a los defaults de `WebSponsorState` / `WebCoordinatorState`.
- [ ] Sustituir el guard de hidratación por un flag `heroHydrated`: el primer `data$` aplica `patchValue(response.<page>`); los siguientes no sobrescriben lo que el usuario está editando. Conservar el `imageBackUp` actual (`sponsors.component.ts:59-73`, `coordinators.component.ts:59-72`). El viejo centinela `allEmpty === '["","","","","","",""]'` ya no es suficiente porque ahora hay más controles.
- [ ] Reemplazar el bloque «Sección principal» de los HTML por:
  ```html
  <app-web-hero-form
    [control]="formSponsor"
    [imageId]="'sponsor-background-image'"
    [titleMax]="200"
    [descriptionMax]="500"
    [submitted]="submitted"></app-web-hero-form>
  ```
  (en Coordinadores, `[control]="form"` e `[imageId]="'coordinator-background-image'"`).
- [ ] Ampliar la whitelist de `SetWebSponsor` / `SetWebCoordinator` con `title` y `description` junto a `backgroundImage` y `steps`. Sin esto el POST descarta los textos (`unknown = EXCLUDE`).
- [ ] Verificar `tsc --noEmit` y AOT (comando en Tarea 7).

## Task 6 — Backoffice: Blog usa el mismo esquema de carga

**Files:**
- Modify: `src/app/pages/main-content/web-content/blog/blog.component.ts` y `.html`
- Modify: `src/app/pages/main-content/web-content/blog/blog.module.ts`

- [ ] En `BlogComponent`: `@Select(WebBlogPageState.blogPage) heroData$`, `formBlogPage` con `backgroundImage/title/description` required y `submitted`; suscripción que hidrata una sola vez (`heroHydrated`) sin pisar ediciones. Inyectar `WebBlogService` y `Store` (ya están disponibles en el inyector raíz).
- [ ] Añadir `onSaveHero()` con el mismo patrón de `HttpEventType.Response` + `toastr.updateSuccess` de `sponsors.component.ts:101-120`, usando `this.store.dispatch(new SetWebBlogPage({ blogPage: this.formBlogPage.value }))` y `webBlogService.setContentWebBlog(response.webblogpage)`.
- [ ] En `blog.component.html`, insertar antes de la tarjeta de búsqueda una tarjeta «Banner del Blog» con `app-web-hero-form`, `app-progress` y botón «Guardar cambios» enlazado a `onSaveHero()`. Dejar intactas la grilla, el modal y `app-blog-form`.
- [ ] Importar `HelperModule` en `BlogModule` (`blog.module.ts:20-50`); `ProgressModule`, `NbSpinnerModule` y `ReactiveInputFileModule` ya están importados.
- [ ] Verificar `tsc --noEmit` y AOT.

## Task 7 — Backoffice: verificación

- [ ] Tipos:
  ```bash
  docker exec amblema-backoffice-dev-qa sh -c 'cd /app && npx tsc -p tsconfig.app.json --noEmit'
  ```
- [ ] AOT real, sin generar `dist/`:
  ```bash
  docker exec amblema-backoffice-dev-qa sh -c 'cd /app && NODE_OPTIONS=--max-old-space-size=4096 npx ng build --aot=true --output-path=/tmp/aot-check --optimization=false --source-map=false --build-optimizer=false 2>&1 | grep -iE "error|Build at"; rm -rf /tmp/aot-check'
  ```
- [ ] Manual: `http://localhost:2004` → `ambleadministrador@gmail.com` / `12345678` → Contenido → Web → Padrinos, Coordinadores y Blog. En cada pantalla: cargar imagen, editar título y descripción, guardar, recargar y confirmar persistencia. En Blog confirmar que el listado de posts sigue funcionando.
- [ ] `git diff --check` y commit backoffice: `feat(web): administrar texto e imagen de heroes en el backoffice`.

## Task 8 — Front: contrato tipado y Padrinos/Coordinadores

**Files:**
- Modify: `src/app/models/web/web-sponsor.model.ts`
- Modify: `src/app/models/web/web-coordinator.model.ts`
- Modify: `src/app/web/pages/sponsors/sponsors.component.ts`
- Modify: `src/app/web/pages/coordinators/coordinators.component.ts`

- [ ] Añadir `title` y `description` a ambos interfaces de página.
- [ ] En `sponsors.component.ts:75-84` dejar `coverData` con sólo `options` y `slides: []`. En `getSponsorsData()` (`131-149`) hacer:
  ```ts
  this.coverData.slides.push({
    image: this.sponsorsPageData.backgroundImage,
    title: this.sponsorsPageData.title,
    description: this.sponsorsPageData.description,
  });
  ```
- [ ] Igual en `coordinators.component.ts:52-61` y `109-133` con `coordinatorsPageData`. No dejar textos hardcodeados en el TS del front.
- [ ] Confirmar que las plantillas siguen pasando `[titleAsHeading]="true"`; no tocar `web-cover`.
- [ ] Verificar `tsc --noEmit`.

## Task 9 — Front: Blog consume `blogPage`

**Files:**
- Modify: `src/app/models/web/blog.model.ts`
- Modify: `src/app/web/pages/blog/blog.component.ts`
- Modify: `src/app/web/pages/blog/blog-archive/blog-archive.component.ts`

- [ ] En `blog.model.ts` añadir `BlogPage` (`backgroundImage`, `title`, `description`) y `WebBlogPage` (`blogPage`); dejar `Post`/`WebBlog` intactos.
- [ ] En `BlogComponent`: importar `HttpClient`, `ApiWebContentService`, `WebContentService`, `environment`, `SetIsLoadingPage` y `Store`; constante `BLOG_PAGE_PATH = 'webcontent?page=blogPage'`; `blogPageService` inicializado en `ngOnInit` antes de llamar `getBlogPageData()`.
- [ ] `getBlogPageData()` subscribe: guardar `this.blogPage = data.blogPage` y construir `coverData.slides` con `image: data.blogPage.backgroundImage || BLOG_COVER_IMAGE`, `title`, `description`; después despachar `SetIsLoadingPage(false)`. Precargar esa misma URL efectiva con el helper local del componente, imitando `sponsors.component.ts:151-165`.
- [ ] `coverSlides` devuelve el slide con texto cuando `isBlogArchive` es true, y `[{ image: <misma URL> }]` cuando es un post, para que la franja no aparezca en `/blog/post/:slug`. Mantener `[titleAsHeading]="true"` en `blog.component.html:8`.
- [ ] En `blog-archive.component.ts:121` quitar `this.preloadImages(BLOG_COVER_IMAGE)` y el import de `BLOG_COVER_IMAGE` si ya no se usa; esa precarga la hace ahora `BlogComponent`. No tocar el listado ni la paginación.
- [ ] `git diff --check` y commit front: `feat(web): heroes de blog y textos de padrinos/coordinadores desde API`.

## Task 10 — Front: verificación y cierre

- [ ] Tipos y AOT:
  ```bash
  docker exec angular_amblema sh -c 'cd /app && npx tsc -p tsconfig.app.json --noEmit'
  docker exec angular_amblema sh -c 'cd /app && NODE_OPTIONS=--max-old-space-size=4096 npx ng build --aot=true --output-path=/tmp/aot-check --optimization=false --source-map=false --build-optimizer=false 2>&1 | grep -iE "error|Build at"; rm -rf /tmp/aot-check'
  ```
- [ ] Prerender: `docker exec angular_amblema sh -c 'cd /app && npm run prerender'`. Recordatorio: usa `https://amblema.org/api/`; el texto nuevo sólo aparecerá si el backend ya está desplegado allí. No modificar `environment.prod.ts`.
- [ ] Restaurar `dist/` y `src/sitemap.xml` con `git checkout -- dist src/sitemap.xml` y devolver propiedad a `1000:1000` si el prerender la cambió.
- [ ] Comprobar en el HTML generado: `<h1 class="web-cover__content-title">Bienvenidos` en `/blog`, el título de Padrinos en `/padrinos` y el de Coordinadores en `/coordinadores`; ausencia de franja con texto en `/blog/post/...`.
- [ ] Manual: `http://localhost:2005/` → `/nosotros` (sin cambios) → `/blog` → un post → `/padrinos` → `/coordinadores`, a 1920 px y 390 px. Confirmar que el texto editado en el backoffice aparece en la franja y que la hoja del home sigue sin cambios.
- [ ] Contrato manual (sustituir `<SERVER_URL>`):
  ```bash
  curl -s '<SERVER_URL>/webcontent?page=sponsorPage' | jq '.sponsorPage | {backgroundImage,title,description}'
  curl -s '<SERVER_URL>/webcontent?page=coordinatorPage' | jq '.coordinatorPage | {backgroundImage,title,description}'
  curl -s '<SERVER_URL>/webcontent?page=blogPage' | jq '.blogPage'
  ```
  Payload de actualización (JSON; imagen como URL de recursos ya guardada o data URL):
  ```json
  {"blogPage":{"backgroundImage":"/resources/images/webcontent/<id>.jpeg","title":"Bienvenidos","description":"Texto editado"}}
  ```
- [ ] Sin push ni PR: el Ing. Fidel autorizará rama/PR de cada repo. La PR del front #177 se actualizará sola si seguimos en `ajustes-banner`.

## Definition of done

- [ ] Backend: batería completa verde salvo las 21 pruebas de PDF conocidas; comando `seed_web_hero_defaults` idempotente ejecutado en local con respaldo previo de BD (la BD local sólo se toca con autorización explícita).
- [ ] Backoffice: `tsc` y AOT limpios; los tres heroes muestran imagen, título y descripción guardados.
- [ ] Front: `tsc`, AOT y prerender limpios; ningún texto de hero de Padrinos/Coordinadores/Blog queda hardcodeado en la plantilla TS; `/blog/post/:slug` sigue sin franja de texto.
- [ ] WebP documentado como verificado y propuesto, sin cambios en el pipeline.
- [ ] Commits locales listos en cada repo; sin merge y sin push sin autorización.
