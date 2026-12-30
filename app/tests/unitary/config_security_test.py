# -*- coding: utf-8 -*-
import unittest
from unittest import mock

from flask import Flask
from flask_cors import CORS

from app.services.vademecum import access_request_service, account_service, recaptcha_service

from instance.config import (
    Config,
    DevelopmentConfig,
    ProductionConfig,
    QaConfig,
    StagingConfig,
    SupportConfig,
    TestingConfig,
    parse_cors_origins,
)


class ConfigSecurityTest(unittest.TestCase):
    def test_non_dev_configs_disable_debug(self):
        self.assertFalse(Config.DEBUG)
        self.assertFalse(QaConfig.DEBUG)
        self.assertFalse(StagingConfig.DEBUG)
        self.assertFalse(ProductionConfig.DEBUG)
        self.assertFalse(SupportConfig.DEBUG)

    def test_dev_and_testing_configs_keep_debug(self):
        self.assertTrue(DevelopmentConfig.DEBUG)
        self.assertTrue(TestingConfig.DEBUG)

    def test_production_cors_origins_are_restricted_by_default(self):
        self.assertNotEqual(ProductionConfig.CORS_ORIGINS, '*')
        self.assertIsInstance(ProductionConfig.CORS_ORIGINS, list)
        self.assertIn('https://amblema.org', ProductionConfig.CORS_ORIGINS)
        self.assertIn('https://backoffice.amblema.org', ProductionConfig.CORS_ORIGINS)
        self.assertIn('https://vademecum.amblema.org', ProductionConfig.CORS_ORIGINS)

    def test_parse_cors_origins(self):
        self.assertEqual(parse_cors_origins(None, '*'), '*')
        self.assertEqual(parse_cors_origins('   ', ['https://a.test']), ['https://a.test'])
        self.assertEqual(parse_cors_origins('*', ['https://a.test']), '*')
        self.assertEqual(
            parse_cors_origins(' https://amblema.org/ , https://vademecum.amblema.org/ , https://amblema.org '),
            ['https://amblema.org', 'https://vademecum.amblema.org'],
        )

    def test_cors_blocks_unlisted_origin_when_restricted(self):
        app = Flask(__name__)
        CORS(
            app,
            origins=['https://vademecum.amblema.org'],
            expose_headers=['X-Vademecum-Download-Id', 'X-Vademecum-Redownload'],
        )

        @app.route('/ping')
        def ping():
            return 'ok', 200

        client = app.test_client()

        allowed = client.get('/ping', headers={'Origin': 'https://vademecum.amblema.org'})
        self.assertEqual(allowed.headers.get('Access-Control-Allow-Origin'), 'https://vademecum.amblema.org')

        blocked = client.get('/ping', headers={'Origin': 'https://evil.example'})
        self.assertIsNone(blocked.headers.get('Access-Control-Allow-Origin'))

    def test_send_account_email_escapes_html_fields(self):
        account = mock.Mock(id='1', email='docente@test.local', firstName='<script>alert(1)</script>')
        with mock.patch.object(account_service, 'send_email', return_value=True) as send_mock:
            ok = account_service.send_account_email(
                account,
                u'Activa tu cuenta',
                u'Usa el enlace <img src=x>',
                u'Entrar "ahora"',
                u'https://vademecum.test/verificar-email?token=abc&x="1"',
                48,
            )
        self.assertTrue(ok)
        html, text, _, _ = send_mock.call_args[0]
        self.assertNotIn('<script>', html)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', html)
        self.assertIn('&lt;img src=x&gt;', html)
        self.assertIn('Entrar &#34;ahora&#34;', html)
        self.assertIn('<script>alert(1)</script>', text)

    def test_notify_escapes_html_fields(self):
        with mock.patch.object(access_request_service, 'send_email', return_value=True) as send_mock:
            ok = access_request_service.notify(
                'docente@test.local',
                '<b>Ana</b>',
                u'Solicitud',
                [u'Motivo: <a href="http://evil.test">clic</a>'],
            )
        self.assertTrue(ok)
        html, text, _, _ = send_mock.call_args[0]
        self.assertNotIn('<b>Ana</b>', html)
        self.assertIn('&lt;b&gt;Ana&lt;/b&gt;', html)
        self.assertNotIn('<a href="http://evil.test">', html)
        self.assertIn('&lt;a href=&#34;http://evil.test&#34;&gt;clic&lt;/a&gt;', html)
        self.assertIn('<b>Ana</b>', text)

    def test_recaptcha_v3_score_validation(self):
        app = Flask(__name__)
        app.config['RECAPTCHA_SECRET_KEY'] = 'secret'
        app.config['RECAPTCHA_MIN_SCORE'] = 0.5
        with app.app_context():
            with mock.patch.object(recaptcha_service.requests, 'post') as post_mock:
                post_mock.return_value.json.return_value = {'success': True, 'score': 0.2}
                self.assertFalse(recaptcha_service.recaptcha_is_valid('tok'))

                post_mock.return_value.json.return_value = {'success': True, 'score': 0.7}
                self.assertTrue(recaptcha_service.recaptcha_is_valid('tok'))

                # Respuesta v2 sin score sigue siendo válida si success=True
                post_mock.return_value.json.return_value = {'success': True}
                self.assertTrue(recaptcha_service.recaptcha_is_valid('tok'))


if __name__ == '__main__':
    unittest.main()
