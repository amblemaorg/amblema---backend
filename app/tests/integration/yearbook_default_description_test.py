# -*- coding: utf-8 -*-
# app/tests/integration/yearbook_default_description_test.py

import unittest
import json

from app import create_app
from app.tests.base import drop_testing_database
from app.tests.fixtures import (
    seed_base, create_location, create_coordinator, create_sponsor, create_school,
    create_school_year)
from app.models.peca_project_model import PecaProject
from app.models.project_model import Project
from app.models.request_content_approval_model import RequestContentApproval
from app.models.yearbook_approval_model import YearbookApproval


class YearbookDefaultDescriptionTest(unittest.TestCase):
    """Fallback de descripcion general en AmbLeMario y prioridad de edicion del coordinador."""

    def setUp(self):
        self.app = create_app(config_instance="testing")
        self.app.app_context().push()
        from app import db
        self.db = db
        self.client = self.app.test_client
        seed_base()
        self.schoolYear = create_school_year()
        lapse1 = self.schoolYear.pecaSetting.lapse1
        lapse1.ambleCoins.status = "1"
        lapse1.ambleCoins.order = 1
        self.schoolYear.save()

        state, municipality = create_location()
        self.coordinator = create_coordinator(state, municipality)
        self.sponsor = create_sponsor(state, municipality)
        self.school = create_school(state, municipality)
        self.project = Project(
            coordinator=self.coordinator,
            sponsor=self.sponsor,
            school=self.school,
            phase="2"
        )
        self.project.save()
        self.project.createPeca()
        self.peca = PecaProject.objects(isDeleted=False).first()

    def tearDown(self):
        drop_testing_database(self.db)

    def json(self, res):
        return json.loads(res.data)

    def set_default(self, lapse, key, html):
        return self.client().put(
            '/pecasetting/yearbookorder/{}/description'.format(lapse),
            data=json.dumps({'key': key, 'description': html}),
            content_type='application/json'
        )

    def get_yearbook(self):
        res = self.client().get('/pecaprojects/{}'.format(self.peca.id))
        self.assertEqual(res.status_code, 200)
        return self.json(res)['yearbook']

    def save_yearbook(self, lapse1_payload):
        payload = {
            'lapse1': lapse1_payload,
        }
        return self.client().post(
            '/pecaprojects/yearbook/{}?userId={}'.format(self.peca.id, self.coordinator.id),
            data=json.dumps(payload),
            content_type='application/json'
        )

    def approve_pending(self, res):
        req_id = self.json(res).get('requestId')
        self.assertIsNotNone(req_id)
        req = RequestContentApproval.objects(id=req_id, isDeleted=False).first()
        self.assertIsNotNone(req)
        req.status = "2"
        req.save()
        return req

    def test_peca_inherits_default_descriptions_for_activity_and_graphic(self):
        self.assertEqual(
            self.set_default('1', 'ambleCoins', '<p>Desc general AmbLeMonedas</p>').status_code, 200)
        self.assertEqual(
            self.set_default('1', 'diagnosticReading', '<p>Desc general Lectura</p>').status_code, 200)

        yb = self.get_yearbook()
        acts = dict((a['id'], a) for a in yb['lapse1']['activities'])
        self.assertEqual(acts['ambleCoins']['description'], '<p>Desc general AmbLeMonedas</p>')
        self.assertEqual(yb['lapse1']['readingDiagnosticAnalysis'], '<p>Desc general Lectura</p>')
        self.assertEqual(yb['lapse1']['mathDiagnosticAnalysis'], '')

    def test_coordinator_custom_description_overrides_default(self):
        self.set_default('1', 'ambleCoins', '<p>General v1</p>')
        self.set_default('1', 'diagnosticReading', '<p>Lectura v1</p>')

        res = self.save_yearbook({
            'readingDiagnosticAnalysis': '<p>Lectura propia del coordinador</p>',
            'activities': [{
                'id': 'ambleCoins',
                'name': 'AmbLeMonedas',
                'description': '<p>Propia del coordinador</p>',
                'images': [],
            }],
        })
        self.assertEqual(res.status_code, 200)
        self.approve_pending(res)

        # Aunque cambie la descripcion general, prevalece la del coordinador
        self.set_default('1', 'ambleCoins', '<p>General v2</p>')
        self.set_default('1', 'diagnosticReading', '<p>Lectura v2</p>')

        yb = self.get_yearbook()
        acts = dict((a['id'], a) for a in yb['lapse1']['activities'])
        self.assertEqual(acts['ambleCoins']['description'], '<p>Propia del coordinador</p>')
        self.assertEqual(yb['lapse1']['readingDiagnosticAnalysis'], '<p>Lectura propia del coordinador</p>')

    def test_saving_only_images_does_not_freeze_default_description(self):
        self.set_default('1', 'ambleCoins', '<p>General v1</p>')
        self.set_default('1', 'diagnosticReading', '<p>Lectura v1</p>')

        # Coordinador sube imagen en ambleCoins sin modificar los textos generales
        res = self.save_yearbook({
            'readingDiagnosticAnalysis': '<p>Lectura v1</p>',
            'activities': [{
                'id': 'ambleCoins',
                'name': 'AmbLeMonedas',
                'description': '<p>General v1</p>',
                'images': ['resources/images/test-photo.jpg'],
            }],
        })
        self.assertEqual(res.status_code, 200)
        req = self.approve_pending(res)

        # No debe haber congelado el analisis de lectura ni la descripcion en el PECA ni en YearbookApproval
        self.assertNotIn('readingDiagnosticAnalysis', req.detail.get('lapse1', {}))
        self.peca.reload()
        self.assertEqual(self.peca.lapse1.ambleCoins.yearbook.description or '', '')
        self.assertEqual(self.peca.yearbook.lapse1.readingDiagnosticAnalysis or '', '')

        approval_record = YearbookApproval.objects(pecaId=str(self.peca.id), approval__id=str(req.id)).first()
        self.assertIsNotNone(approval_record)
        history_lapse1 = approval_record.approval.detail.get('lapse1', {})
        self.assertEqual(history_lapse1.get('readingDiagnosticAnalysis', ''), '')
        history_acts = dict((a['id'], a) for a in history_lapse1.get('activities', []))
        self.assertEqual(history_acts['ambleCoins'].get('description', ''), '')

        # Si luego cambia la descripcion general, este PECA hereda la nueva version
        self.set_default('1', 'ambleCoins', '<p>General v2</p>')
        self.set_default('1', 'diagnosticReading', '<p>Lectura v2</p>')
        yb = self.get_yearbook()
        acts = dict((a['id'], a) for a in yb['lapse1']['activities'])
        self.assertEqual(acts['ambleCoins']['description'], '<p>General v2</p>')
        self.assertEqual(yb['lapse1']['readingDiagnosticAnalysis'], '<p>Lectura v2</p>')

    def test_clearing_custom_description_falls_back_to_default(self):
        self.set_default('1', 'ambleCoins', '<p>General v1</p>')
        self.peca.lapse1.ambleCoins.yearbook.description = '<p>Propia</p>'
        self.peca.save()

        # Coordinador borra el texto en Quill (envia HTML vacio)
        res = self.save_yearbook({
            'activities': [{
                'id': 'ambleCoins',
                'name': 'AmbLeMonedas',
                'description': '<p><br></p>',
                'images': [],
            }],
        })
        self.assertEqual(res.status_code, 200)
        self.approve_pending(res)

        self.peca.reload()
        self.assertEqual(self.peca.lapse1.ambleCoins.yearbook.description or '', '')
        yb = self.get_yearbook()
        acts = dict((a['id'], a) for a in yb['lapse1']['activities'])
        self.assertEqual(acts['ambleCoins']['description'], '<p>General v1</p>')


if __name__ == '__main__':
    unittest.main()
