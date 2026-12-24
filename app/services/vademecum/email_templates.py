# app/services/vademecum/email_templates.py
"""Plantillas HTML y texto plano para los correos automáticos del Portal Vademécum AmbLeMa.

Compatibles con Gmail, Outlook y Apple Mail (layout basado en tablas y estilos en línea).
Todo valor dinámico se escapa con `markupsafe.escape` antes de interpolarse en el HTML.
"""
from markupsafe import escape


CONTACT_EMAIL = "amblemaoficial@gmail.com"
CONTACT_PHONE = "0414 100 0456"
CONTACT_PHONE_HREF = "tel:+584141000456"

AMBLEMA_GRADIENT = (
    "linear-gradient(90deg, #066839 0%, #6bbe59 42%, #97c11f 68%, #009bb6 100%)"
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
    firstName="",
    paragraphs=(),
    preheader="",
    badge="Portal Vademécum",
    badgeTheme="ambiente",
    titlePrimary="",
    titleHighlight="",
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
    cleanName = (firstName or "").strip()
    greeting = f"Hola, {escape(cleanName)}:" if cleanName else "Hola:"

    escapedSubject = escape(subject)
    escapedPreheader = escape(preheader or subject)
    headingPrimary = escape(titlePrimary or subject)
    headingHighlight = ""
    if titleHighlight:
        headingHighlight = f' <span style="color:#009bb6;">{escape(titleHighlight)}</span>'

    bTheme = BADGE_THEMES.get(badgeTheme, BADGE_THEMES["ambiente"])
    badgeHtml = ""
    if badge:
        badgeBg = bTheme["bg"]
        badgeColor = bTheme["color"]
        badgeBorder = bTheme["border"]
        badgeLabel = escape(badge)
        badgeHtml = (
            '<div style="margin-top:14px;">'
            f'<span style="display:inline-block;background-color:{badgeBg};color:{badgeColor};'
            f'border:1px solid {badgeBorder};font-size:11px;font-weight:700;'
            'text-transform:uppercase;letter-spacing:0.06em;padding:4px 11px;'
            f'border-radius:999px;">{badgeLabel}</span></div>'
        )

    paragraphsHtml = "".join(
        f'<p style="margin:0 0 14px 0;font-size:15px;line-height:1.65;color:#2f3b34;">{escape(p)}</p>'
        for p in (paragraphs or ())
        if p
    )

    calloutHtml = ""
    if callout and callout.get("body"):
        cTheme = CALLOUT_THEMES.get(callout.get("theme"), CALLOUT_THEMES["ambiente"])
        cLabelHtml = ""
        if callout.get("label"):
            cLabelColor = cTheme["label"]
            cLabelText = escape(callout["label"])
            cLabelHtml = (
                '<div style="font-size:11px;font-weight:700;text-transform:uppercase;'
                f'letter-spacing:0.06em;color:{cLabelColor};margin-bottom:4px;">{cLabelText}</div>'
            )
        cBg = cTheme["bg"]
        cBorder = cTheme["border"]
        cText = cTheme["text"]
        cBody = escape(callout["body"])
        calloutHtml = (
            '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
            'style="margin:18px 0 20px 0;"><tr>'
            f'<td style="background-color:{cBg};border-left:4px solid {cBorder};'
            'border-radius:10px;padding:14px 16px;">'
            f'{cLabelHtml}'
            f'<div style="font-size:14px;line-height:1.55;color:{cText};">{cBody}</div>'
            '</td></tr></table>'
        )

    ctaHtml = ""
    if cta and cta.get("url") and cta.get("label"):
        ctaUrl = escape(cta["url"])
        ctaLabel = escape(cta["label"])
        ctaHtml = (
            '<table role="presentation" cellpadding="0" cellspacing="0" border="0" '
            'style="margin:24px 0 20px 0;"><tr>'
            '<td align="center" bgcolor="#066839" style="border-radius:10px;background-color:#066839;">'
            f'<a href="{ctaUrl}" target="_blank" rel="noopener noreferrer" '
            'style="display:inline-block;padding:14px 28px;font-family:\'Montserrat\',Arial,sans-serif;'
            'font-size:15px;font-weight:700;color:#ffffff;text-decoration:none;border-radius:10px;">'
            f'{ctaLabel}</a></td></tr></table>'
        )

    fallbackHtml = ""
    if fallbackUrl:
        escapedUrl = escape(fallbackUrl)
        fallbackHtml = (
            '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
            'style="margin:8px 0 18px 0;"><tr>'
            '<td style="background-color:#f6f9f1;border:1px solid #dfe6d6;'
            'border-radius:10px;padding:12px 14px;">'
            '<p style="margin:0 0 6px 0;font-size:12px;font-weight:600;color:#46534b;">'
            '¿El botón no funciona? Copia y pega este enlace en tu navegador:</p>'
            '<p style="margin:0;font-size:12px;line-height:1.5;word-break:break-all;color:#06819a;">'
            f'<a href="{escapedUrl}" style="color:#06819a;text-decoration:underline;">{escapedUrl}</a>'
            '</p></td></tr></table>'
        )

    footnoteHtml = ""
    if footnote:
        footnoteHtml = (
            f'<p style="margin:12px 0 0 0;font-size:13px;line-height:1.55;color:#66736b;">{escape(footnote)}</p>'
        )

    return (
        '<!DOCTYPE html>'
        '<html lang="es">'
        '<head>'
        '<meta charset="UTF-8" />'
        '<meta name="viewport" content="width=device-width, initial-scale=1.0" />'
        f'<title>{escapedSubject}</title>'
        '</head>'
        '<body style="margin:0;padding:0;background-color:#f6f9f1;'
        'font-family:\'Montserrat\',-apple-system,BlinkMacSystemFont,\'Segoe UI\',Roboto,Arial,sans-serif;'
        '-webkit-font-smoothing:antialiased;">'
        f'<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent;">{escapedPreheader}</div>'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        'style="background-color:#f6f9f1;"><tr><td align="center" style="padding:28px 14px;">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        'style="max-width:600px;background-color:#ffffff;border-radius:18px;overflow:hidden;'
        'border:1px solid #dfe6d6;">'
        f'<tr><td style="height:6px;background:{AMBLEMA_GRADIENT};font-size:0;line-height:0;">&nbsp;</td></tr>'
        '<tr><td style="background-color:#c8dda2;padding:26px 32px 24px 32px;">'
        '<div style="font-size:11px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;'
        'color:#06819a;margin-bottom:4px;">PORTAL VADEMÉCUM · FUNDACIÓN AMBLEMA</div>'
        '<div style="font-family:\'Love Ya Like A Sister\',\'Montserrat\',Arial,sans-serif;'
        'font-size:20px;line-height:1.15;font-weight:400;color:#066839;margin-bottom:16px;">'
        'Vademécum <span style="color:#009bb6;">AmbLeMa</span></div>'
        '<h1 style="margin:0;font-family:\'Love Ya Like A Sister\',\'Montserrat\',Arial,sans-serif;'
        'font-size:27px;line-height:1.2;font-weight:400;color:#066839;">'
        f'{headingPrimary}{headingHighlight}</h1>'
        f'{badgeHtml}'
        '</td></tr>'
        f'<tr><td style="height:4px;background:{AMBLEMA_GRADIENT};font-size:0;line-height:0;">&nbsp;</td></tr>'
        '<tr><td style="padding:28px 32px 26px 32px;background-color:#ffffff;">'
        '<p style="margin:0 0 14px 0;font-size:15px;line-height:1.65;font-weight:700;color:#1f3d2b;">'
        f'{greeting}</p>'
        f'{paragraphsHtml}{calloutHtml}{ctaHtml}{fallbackHtml}{footnoteHtml}'
        '</td></tr>'
        '<tr><td style="background-color:#f6f9f1;border-top:1px solid #dfe6d6;padding:20px 32px;">'
        '<p style="margin:0 0 6px 0;font-size:12px;line-height:1.5;color:#1f3d2b;font-weight:700;">'
        'Fundación AmbLeMa · Portal de Fichas Pedagógicas</p>'
        '<p style="margin:0;font-size:12px;line-height:1.55;color:#66736b;">'
        'Este es un correo automático. Si necesitas ayuda, escríbenos a '
        f'<a href="mailto:{CONTACT_EMAIL}" style="color:#06819a;font-weight:600;text-decoration:none;">'
        f'{CONTACT_EMAIL}</a> o contáctanos al '
        f'<a href="{CONTACT_PHONE_HREF}" style="color:#06819a;font-weight:600;text-decoration:none;">'
        f'{CONTACT_PHONE}</a>.</p>'
        '</td></tr>'
        f'<tr><td style="height:4px;background:{AMBLEMA_GRADIENT};font-size:0;line-height:0;">&nbsp;</td></tr>'
        '</table></td></tr></table></body></html>'
    )
