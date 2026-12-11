# -*- coding: utf-8 -*-
# app/services/vademecum/email_templates.py
"""Plantillas HTML y texto plano para los correos automáticos del Portal Vademécum AmbLeMa.

Compatibles con Gmail, Outlook y Apple Mail (layout basado en tablas y estilos en línea).
Todo valor dinámico se escapa con `markupsafe.escape` antes de interpolarse en el HTML.
"""
from markupsafe import escape


CONTACT_EMAIL = u"amblemaoficial@gmail.com"
CONTACT_PHONE = u"0414 100 0456"
CONTACT_PHONE_HREF = u"tel:+584141000456"

AMBLEMA_GRADIENT = (
    u"linear-gradient(90deg, #066839 0%, #6bbe59 42%, #97c11f 68%, #009bb6 100%)"
)

CALLOUT_THEMES = {
    "ambiente": {
        "bg": "#eef5e1",
        "border": "#8dc73f",
        "label": "#1d6b40",
        "text": "#1f3d2b",
    },
    "matematica": {
        "bg": "#e0f5fd",
        "border": "#00adef",
        "label": "#007492",
        "text": "#1f3d2b",
    },
    "megadiversa": {
        "bg": "#e3f4ea",
        "border": "#2daa66",
        "label": "#066839",
        "text": "#1f3d2b",
    },
    "lectura": {
        "bg": "#fff4d6",
        "border": "#f08c29",
        "label": "#b05a00",
        "text": "#5c4300",
    },
    "momentox": {
        "bg": "#e9eaf6",
        "border": "#2c3092",
        "label": "#2c3092",
        "text": "#1f3d2b",
    },
}

BADGE_THEMES = {
    "ambiente": {"bg": "#eef5e1", "color": "#1d6b40", "border": "#8dc73f"},
    "matematica": {"bg": "#e0f5fd", "color": "#007492", "border": "#00adef"},
    "megadiversa": {"bg": "#e3f4ea", "color": "#066839", "border": "#2daa66"},
    "lectura": {"bg": "#fff4d6", "color": "#7a5300", "border": "#f08c29"},
    "momentox": {"bg": "#e9eaf6", "color": "#2c3092", "border": "#2c3092"},
}


def render_vademecum_email(
    subject,
    firstName=u"",
    paragraphs=(),
    preheader=u"",
    badge=u"Portal Vademécum",
    badgeTheme="ambiente",
    titlePrimary=u"",
    titleHighlight=u"",
    callout=None,
    cta=None,
    fallbackUrl=None,
    footnote=None,
):
    """Construye el HTML completo de un correo automático del Portal Vademécum.

    Args:
        subject: Asunto del correo (usado en `<title>` y como respaldo del encabezado).
        firstName: Nombre del docente para el saludo.
        paragraphs: Secuencia de párrafos de texto plano (se escapan automáticamente).
        preheader: Texto breve de vista previa para bandejas de entrada.
        badge: Etiqueta discreta al final de la jerarquía de la cabecera.
        badgeTheme: Clave de `BADGE_THEMES` (ambiente, matematica, megadiversa, lectura, momentox).
        titlePrimary: Primera parte del título en verde (#066839).
        titleHighlight: Segunda parte del título en celeste (#009bb6), opcional.
        callout: Dict opcional `{"theme": str, "label": str, "body": str}`.
        cta: Dict opcional `{"label": str, "url": str}`.
        fallbackUrl: URL de respaldo copiable cuando el botón incluye un enlace con token.
        footnote: Nota breve al final del cuerpo (ej. aviso de seguridad o soporte).
    """
    cleanName = (firstName or u"").strip()
    greeting = u"Hola, {}:".format(escape(cleanName)) if cleanName else u"Hola:"

    headingPrimary = escape(titlePrimary or subject)
    headingHighlight = u""
    if titleHighlight:
        headingHighlight = u' <span style="color:#009bb6;">{}</span>'.format(
            escape(titleHighlight)
        )

    bTheme = BADGE_THEMES.get(badgeTheme, BADGE_THEMES["ambiente"])
    badgeHtml = u""
    if badge:
        badgeHtml = (
            u'<div style="margin-top:14px;">'
            u'<span style="display:inline-block;background-color:{bg};color:{color};'
            u'border:1px solid {border};font-size:11px;font-weight:700;'
            u'text-transform:uppercase;letter-spacing:0.06em;padding:4px 11px;'
            u'border-radius:999px;">{label}</span></div>'
        ).format(
            bg=bTheme["bg"],
            color=bTheme["color"],
            border=bTheme["border"],
            label=escape(badge),
        )

    paragraphsHtml = u"".join(
        u'<p style="margin:0 0 14px 0;font-size:15px;line-height:1.65;color:#2f3b34;">{}</p>'.format(
            escape(p)
        )
        for p in (paragraphs or ())
        if p
    )

    calloutHtml = u""
    if callout and callout.get("body"):
        cTheme = CALLOUT_THEMES.get(callout.get("theme"), CALLOUT_THEMES["ambiente"])
        cLabelHtml = u""
        if callout.get("label"):
            cLabelHtml = (
                u'<div style="font-size:11px;font-weight:700;text-transform:uppercase;'
                u'letter-spacing:0.06em;color:{color};margin-bottom:4px;">{label}</div>'
            ).format(color=cTheme["label"], label=escape(callout["label"]))
        calloutHtml = (
            u'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
            u'style="margin:18px 0 20px 0;"><tr>'
            u'<td style="background-color:{bg};border-left:4px solid {border};'
            u'border-radius:10px;padding:14px 16px;">'
            u'{labelHtml}'
            u'<div style="font-size:14px;line-height:1.55;color:{text};">{body}</div>'
            u'</td></tr></table>'
        ).format(
            bg=cTheme["bg"],
            border=cTheme["border"],
            text=cTheme["text"],
            labelHtml=cLabelHtml,
            body=escape(callout["body"]),
        )

    ctaHtml = u""
    if cta and cta.get("url") and cta.get("label"):
        ctaHtml = (
            u'<table role="presentation" cellpadding="0" cellspacing="0" border="0" '
            u'style="margin:24px 0 20px 0;"><tr>'
            u'<td align="center" bgcolor="#066839" style="border-radius:10px;background-color:#066839;">'
            u'<a href="{url}" target="_blank" rel="noopener noreferrer" '
            u'style="display:inline-block;padding:14px 28px;font-family:\'Montserrat\',Arial,sans-serif;'
            u'font-size:15px;font-weight:700;color:#ffffff;text-decoration:none;border-radius:10px;">'
            u'{label}</a></td></tr></table>'
        ).format(url=escape(cta["url"]), label=escape(cta["label"]))

    fallbackHtml = u""
    if fallbackUrl:
        escapedUrl = escape(fallbackUrl)
        fallbackHtml = (
            u'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
            u'style="margin:8px 0 18px 0;"><tr>'
            u'<td style="background-color:#f6f9f1;border:1px solid #dfe6d6;'
            u'border-radius:10px;padding:12px 14px;">'
            u'<p style="margin:0 0 6px 0;font-size:12px;font-weight:600;color:#46534b;">'
            u'¿El botón no funciona? Copia y pega este enlace en tu navegador:</p>'
            u'<p style="margin:0;font-size:12px;line-height:1.5;word-break:break-all;color:#06819a;">'
            u'<a href="{url}" style="color:#06819a;text-decoration:underline;">{url}</a>'
            u'</p></td></tr></table>'
        ).format(url=escapedUrl)

    footnoteHtml = u""
    if footnote:
        footnoteHtml = (
            u'<p style="margin:12px 0 0 0;font-size:13px;line-height:1.55;color:#66736b;">{}</p>'
        ).format(escape(footnote))

    return (
        u'<!DOCTYPE html>'
        u'<html lang="es">'
        u'<head>'
        u'<meta charset="UTF-8" />'
        u'<meta name="viewport" content="width=device-width, initial-scale=1.0" />'
        u'<title>{subject}</title>'
        u'</head>'
        u'<body style="margin:0;padding:0;background-color:#f6f9f1;'
        u'font-family:\'Montserrat\',-apple-system,BlinkMacSystemFont,\'Segoe UI\',Roboto,Arial,sans-serif;'
        u'-webkit-font-smoothing:antialiased;">'
        u'<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent;">{preheader}</div>'
        u'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        u'style="background-color:#f6f9f1;"><tr><td align="center" style="padding:28px 14px;">'
        u'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        u'style="max-width:600px;background-color:#ffffff;border-radius:18px;overflow:hidden;'
        u'border:1px solid #dfe6d6;">'
        u'<tr><td style="height:6px;background:{gradient};font-size:0;line-height:0;">&nbsp;</td></tr>'
        u'<tr><td style="background-color:#c8dda2;padding:26px 32px 24px 32px;">'
        u'<div style="font-size:11px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;'
        u'color:#06819a;margin-bottom:4px;">PORTAL VADEMÉCUM · FUNDACIÓN AMBLEMA</div>'
        u'<div style="font-family:\'Love Ya Like A Sister\',\'Montserrat\',Arial,sans-serif;'
        u'font-size:20px;line-height:1.15;font-weight:400;color:#066839;margin-bottom:16px;">'
        u'Vademécum <span style="color:#009bb6;">AmbLeMa</span></div>'
        u'<h1 style="margin:0;font-family:\'Love Ya Like A Sister\',\'Montserrat\',Arial,sans-serif;'
        u'font-size:27px;line-height:1.2;font-weight:400;color:#066839;">'
        u'{headingPrimary}{headingHighlight}</h1>'
        u'{badgeHtml}'
        u'</td></tr>'
        u'<tr><td style="height:4px;background:{gradient};font-size:0;line-height:0;">&nbsp;</td></tr>'
        u'<tr><td style="padding:28px 32px 26px 32px;background-color:#ffffff;">'
        u'<p style="margin:0 0 14px 0;font-size:15px;line-height:1.65;font-weight:700;color:#1f3d2b;">'
        u'{greeting}</p>'
        u'{paragraphsHtml}{calloutHtml}{ctaHtml}{fallbackHtml}{footnoteHtml}'
        u'</td></tr>'
        u'<tr><td style="background-color:#f6f9f1;border-top:1px solid #dfe6d6;padding:20px 32px;">'
        u'<p style="margin:0 0 6px 0;font-size:12px;line-height:1.5;color:#1f3d2b;font-weight:700;">'
        u'Fundación AmbLeMa · Portal de Fichas Pedagógicas</p>'
        u'<p style="margin:0;font-size:12px;line-height:1.55;color:#66736b;">'
        u'Este es un correo automático. Si necesitas ayuda, escríbenos a '
        u'<a href="mailto:{contactEmail}" style="color:#06819a;font-weight:600;text-decoration:none;">'
        u'{contactEmail}</a> o contáctanos al '
        u'<a href="{contactPhoneHref}" style="color:#06819a;font-weight:600;text-decoration:none;">'
        u'{contactPhone}</a>.</p>'
        u'</td></tr>'
        u'<tr><td style="height:4px;background:{gradient};font-size:0;line-height:0;">&nbsp;</td></tr>'
        u'</table></td></tr></table></body></html>'
    ).format(
        subject=escape(subject),
        preheader=escape(preheader or subject),
        gradient=AMBLEMA_GRADIENT,
        headingPrimary=headingPrimary,
        headingHighlight=headingHighlight,
        badgeHtml=badgeHtml,
        greeting=greeting,
        paragraphsHtml=paragraphsHtml,
        calloutHtml=calloutHtml,
        ctaHtml=ctaHtml,
        fallbackHtml=fallbackHtml,
        footnoteHtml=footnoteHtml,
        contactEmail=CONTACT_EMAIL,
        contactPhone=CONTACT_PHONE,
        contactPhoneHref=CONTACT_PHONE_HREF,
    )
