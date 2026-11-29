# -*- coding: utf-8 -*-
# app/helpers/web_hero_defaults.py


from app.blueprints.web_content.models.blog_page_model import BlogPage
from app.blueprints.web_content.models.web_content import WebContent


SPONSOR_TITLE = u'¿Quién es un Padrino AmbLeMa?'
SPONSOR_DESCRIPTION = (
    u'El padrino AmbLeMa, es un grupo empresarial y/o familiar que apoya '
    u'económicamente la aplicación del método AmbLeMa en una o más escuelas '
    u'de sus comunidades vecinas a lo largo de cada año escolar.')

COORDINATOR_TITLE = u'¿Quién es el Coordinador AmbLeMa?'
COORDINATOR_DESCRIPTION = (
    u'El coordinador AmbLeMa es la persona encargada de colaborar para la '
    u'aplicación del método AmbLeMa en una escuela de su comunidad. Es el '
    u'puente entre la Fundación AmbLeMa, el Padrino y la Escuela. Su función '
    u'es Hacer Que Suceda (HQS)')

BLOG_TITLE = u'Bienvenidos'
BLOG_DESCRIPTION = (
    u'En AmbLeMa valoramos las nuevas ideas en pro de una educación de '
    u'calidad. En nuestro Blog también compartimos, nuestras experiencias, '
    u'noticias, innovaciones, actividades y aprendizajes durante la '
    u'aplicación de la Herramienta Socio-Educativa en todas las escuelas '
    u'que apoyamos. Cada uno de nuestros actores principales -docentes, '
    u'padrinos y coordinadores- tienen algo que aportar.')


def _or_default(value, default):
    return default if not value else value


def ensure_web_hero_defaults():
    """Rellena los textos de los heroes sin sobrescribir ediciones existentes."""
    record = WebContent.objects().first()
    if not record:
        record = WebContent()

    if record.sponsorPage:
        sponsor = record.sponsorPage
        sponsor.title = _or_default(sponsor.title, SPONSOR_TITLE)
        sponsor.description = _or_default(
            sponsor.description, SPONSOR_DESCRIPTION)
        record.sponsorPage = sponsor

    if record.coordinatorPage:
        coordinator = record.coordinatorPage
        coordinator.title = _or_default(
            coordinator.title, COORDINATOR_TITLE)
        coordinator.description = _or_default(
            coordinator.description, COORDINATOR_DESCRIPTION)
        record.coordinatorPage = coordinator

    if not record.blogPage:
        record.blogPage = BlogPage(
            backgroundImage='', title=BLOG_TITLE, description=BLOG_DESCRIPTION)
    else:
        blog = record.blogPage
        blog.backgroundImage = _or_default(blog.backgroundImage, '')
        blog.title = _or_default(blog.title, BLOG_TITLE)
        blog.description = _or_default(blog.description, BLOG_DESCRIPTION)
        record.blogPage = blog

    record.save()
    return record
