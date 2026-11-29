# -*- coding: utf-8 -*-
# app/tests/integration/web_content_hero_test.py


import json
import unittest

from app import create_app
from app.tests.base import drop_testing_database
from app.blueprints.web_content.models.web_content import WebContent


IMAGE = '/resources/images/webcontent/hero-test.jpg'

SPONSOR_TITLE = u'¿Quién es un Padrino AmbLeMa?'
COORDINATOR_TITLE = u'¿Quién es el Coordinador AmbLeMa?'
BLOG_TITLE = u'Bienvenidos'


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


def blog_payload(title=BLOG_TITLE, description='Texto'):
    return {'blogPage': {'title': title, 'description': description}}


class WebContentHeroTest(unittest.TestCase):
    """Imagen, título y descripción editables de los heroes web."""

    def setUp(self):
        self.app = create_app(config_instance='testing')
        self.app.app_context().push()
        from app import db
        self.db = db
        self.client = self.app.test_client

    def tearDown(self):
        drop_testing_database(self.db)

    def json(self, res):
        return json.loads(res.data)

    def post(self, page, payload):
        return self.client().post(
            '/webcontent?page=' + page,
            data=json.dumps(payload),
            content_type='application/json')

    def get(self, page):
        res = self.client().get('/webcontent?page=' + page)
        self.assertEqual(res.status_code, 200)
        return self.json(res)[page]

    def test_sponsor_page_round_trip_title_and_description(self):
        res = self.post('sponsorPage', sponsor_payload(
            title='Padrino editado', description='Descripcion editada'))
        self.assertEqual(res.status_code, 201)

        page = self.get('sponsorPage')
        self.assertEqual(page['title'], 'Padrino editado')
        self.assertEqual(page['description'], 'Descripcion editada')

    def test_coordinator_page_round_trip_title_and_description(self):
        res = self.post('coordinatorPage', coordinator_payload(
            title='Coordinador editado', description='Descripcion editada'))
        self.assertEqual(res.status_code, 201)

        page = self.get('coordinatorPage')
        self.assertEqual(page['title'], 'Coordinador editado')
        self.assertEqual(page['description'], 'Descripcion editada')

    def test_blog_page_round_trip(self):
        res = self.post('blogPage', blog_payload(
            title='Blog editado', description='Texto editado'))
        self.assertEqual(res.status_code, 201)

        page = self.get('blogPage')
        self.assertEqual(page['title'], 'Blog editado')
        self.assertEqual(page['description'], 'Texto editado')
        self.assertIn(page['backgroundImage'], ('', None))

    def test_hero_text_rejects_blank_and_long(self):
        cases = [
            ('sponsorPage', sponsor_payload(title=''),
             sponsor_payload(description='x' * 501)),
            ('coordinatorPage', coordinator_payload(title=''),
             coordinator_payload(description='x' * 501)),
            ('blogPage', blog_payload(title=''),
             blog_payload(description='x' * 501)),
        ]
        for page, blank_title, long_description in cases:
            self.assertEqual(self.post(page, blank_title).status_code, 400, page)
            self.assertEqual(self.post(page, long_description).status_code, 400, page)

    def test_seed_defaults_is_idempotent(self):
        from app.helpers.web_hero_defaults import ensure_web_hero_defaults

        WebContent._get_collection().insert_one({
            'sponsorPage': {
                'backgroundImage': IMAGE,
                'title': '',
                'description': '',
                'testimonials': [{
                    'firstName': 'Ana', 'lastName': 'Perez', 'image': IMAGE,
                    'function': 'Padrino', 'description': 'Testimonio'}],
                'steps': ['Paso 1'],
            },
            'coordinatorPage': {
                'backgroundImage': IMAGE,
                'title': 'Titulo ya editado',
                'description': '',
                'testimonials': [{
                    'firstName': 'Ana', 'lastName': 'Perez', 'image': IMAGE,
                    'function': 'Coordinador', 'description': 'Testimonio'}],
                'steps': ['Paso 1'],
            },
        })

        ensure_web_hero_defaults()
        ensure_web_hero_defaults()

        sponsor = self.get('sponsorPage')
        coordinator = self.get('coordinatorPage')
        blog = self.get('blogPage')

        self.assertEqual(sponsor['title'], SPONSOR_TITLE)
        self.assertTrue(sponsor['description'])
        self.assertEqual(coordinator['title'], 'Titulo ya editado')
        self.assertTrue(coordinator['description'])
        self.assertEqual(blog['title'], BLOG_TITLE)
        self.assertTrue(blog['description'])


if __name__ == '__main__':
    unittest.main()
