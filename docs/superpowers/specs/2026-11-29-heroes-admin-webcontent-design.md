# Diseño — Heroes administrables de Padrinos, Coordinadores y Blog

> Estado: aprobado por el Ing. Fidel el 2026-11-29. Alcance confirmado: `blogPage` con el mismo esquema que las demás páginas; WebP sólo se verifica y se propone, no se implementa aquí.
>
> Plan de ejecución: `../plans/2026-11-29-heroes-admin-webcontent.md`.

## Objetivo

Que el backoffice administre **imagen, título y descripción** de los heroes de Padrinos, Coordinadores y Blog, y que el portal público lea esos tres valores desde la API. Blog deja de tener imagen y texto estáticos en el front y pasa al mismo esquema `webcontent?page=<page>` de las demás páginas, sin tocar el CRUD de posts.

## Decisiones

1. **Contrato backend**
   - `sponsorPage` y `coordinatorPage` ganan `title` y `description` (`StringField` + `fields.Str` con `not_blank` y `Length(max=200/500)`). `backgroundImage` se conserva tal como está.
   - Se crea `blogPage` como `EmbeddedDocument` con `backgroundImage` opcional, `title` y `description` obligatorios. Se registra en `WebContent` y en `WebContentSchema` como campo opcional para no romper documentos anteriores a la migración.
   - Los schemas anidados siguen con `unknown = EXCLUDE`: enviar campos nuevos sin este cambio backend los descarta silenciosamente.

2. **Valores por defecto**
   - El backend es la fuente canónica. Un helper idempotente guarda en Mongo los textos que hoy están hardcodeados en el front:
     - Padrinos: `¿Quién es un Padrino AmbLeMa?` + descripción de `sponsors.component.ts:82-83`.
     - Coordinadores: `¿Quién es el Coordinador AmbLeMa?` + descripción de `coordinators.component.ts:59-60`.
     - Blog: `Bienvenidos` + descripción de `blog.component.ts:29-30`.
   - Se expone como comando `manage.py seed_web_hero_defaults`. Sólo rellena campos vacíos; nunca sobrescribe texto editado por el administrador.
   - La imagen del hero de Blog no se seedea: no existe en `resources/` del backend. El front mantiene `BLOG_COVER_IMAGE` como *fallback* hasta el primer upload; después gana la URL de API. El formulario exige imagen al guardar.

3. **Backoffice**
   - Un componente compartido `app-web-hero-form` (en `web-content/_helpers/`) reúne `app-input-img` + `app-input-custom` + `app-text-area-custom` sobre un `FormGroup` con `backgroundImage`, `title`, `description`.
   - Padrinos y Coordinadores sustituyen su bloque actual de imagen por ese componente; Blog recibe una tarjeta nueva encima del listado de posts con el mismo componente y su propio botón «Guardar cambios». El CRUD de posts queda intacto.
   - Se añaden `WebBlogService` y `WebBlogPageState` (`providedIn: 'root'` / registro en el `NgxsModule.forRoot` de `PagesModule`). No se inyecta `HttpClient` en componentes bajo `pages/`.
   - Las actions `SetWebSponsor` y `SetWebCoordinator` deben incluir `title` y `description` en su whitelist, o el POST las pierde.
   - No hay permiso ni entrada de menú nueva: los heroes quedan bajo `*_PAGE_EDIT` existente.

4. **Front**
   - Padrinos y Coordinadores dejan de hardcodear texto y mapean `data.<page>.title/description` al slide de `web-cover`.
   - Blog obtiene `webcontent?page=blogPage` con el mismo `ApiWebContentService` que las demás páginas. En `/blog/post/:slug` se conserva el slide sin texto para que no aparezca la franja; en `/blog` se usa imagen/título/descripción de API con `titleAsHeading=true` para conservar el H1 indexable.
   - Se traslada la precarga de imagen desde `blog-archive.component.ts` al componente padre `BlogComponent`, usando la URL efectiva (API o fallback).

5. **WebP**
   - Verificado: el pipeline del backend guarda **JPEG progresivo `.jpeg` o PNG** (`handler_images.py:77-116`) y rechaza `data:image/webp`; el backoffice re codifica a JPEG q=0.82 o PNG (`image.helper.ts:39-43`). Los `.webp` que existen en el front son assets estáticos, no imágenes de contenido web.
   - Se propone, **fuera de este plan**, una entrega separada: añadir WebP al pipeline de upload con fallback JPEG, servir MIME `image/webp` y emitir `<source type="image/webp">` en `web-cover` sólo cuando exista variante. No se mezcla con el cambio de contrato para no ampliar el riesgo.

6. **Ramas**
   - Backend y backoffice: rama nueva `feat/hero-textos-webcontent` desde `origin/master`. El checkout local del backoffice está en `vademecum-r2`; **no** se usa como base.
   - Front: continuar en `ajustes-banner` mientras la PR #177 siga abierta; si ya se mergeó, crear la rama desde `master` actualizado.
   - Sin push, PR ni merge sin autorización explícita del Ing. Fidel.

## Riesgos conocidos

- `WebContentService.saveRecord` reemplaza el documento embebido completo: el backoffice debe enviar siempre la página completa. Ya ocurre hoy; los nuevos controles entran en el mismo formulario.
- `npm run prerender` apunta a `https://amblema.org/api/` (`environment.prod.ts`). El texto nuevo sólo aparecerá en el HTML prerenderizado cuando el backend con estos cambios esté desplegado allí; no se altera `environment.prod.ts` para la verificación.
- Compatibilidad prod: usar `u""` y cabecera `# -*- coding: utf-8 -*-` para los textos acentuados, sin f-strings ni sintaxis Python 3.6+.
