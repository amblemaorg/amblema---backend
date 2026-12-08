# -*- coding: utf-8 -*-
# app/tests/integration/vademecum_access_request_test.py
"""Solicitudes de acceso y autorizaciones por año escolar (API-05)."""

import json
import unittest
from datetime import datetime
from unittest import mock

from app.tests.fixtures import create_school_year, enroll_vademecum_teacher
from app.tests.integration.vademecum_base import VademecumAdminTestBase

SEND_VERIFICATION = "app.services.vademecum.account_service.send_email"
SEND_NOTICE = "app.services.vademecum.access_request_service.send_email"
EMAIL = "luis.gomez@gmail.com"


class VademecumAccessRequestTest(VademecumAdminTestBase):

    def setUp(self):
        super(VademecumAccessRequestTest, self).setUp()
        self.year = create_school_year(name="2026 - 2027", start=datetime(2026, 10, 14),
                                       end=datetime(2027, 8, 31))
        for target in (SEND_VERIFICATION, SEND_NOTICE):
            patcher = mock.patch(target, return_value=True)
            setattr(self, "mail_" + target.split(".")[-2], patcher.start())
            self.addCleanup(patcher.stop)

    def payload(self, **extra):
        data = {"firstName": "Luis", "lastName": u"Gómez", "email": "Luis.Gomez@gmail.com ",
                "cardId": "V-12345678", "phone": "04141234567",
                "institution": u"U.E. Los Robles"}
        data.update(extra)
        return data

    def request_access(self, **extra):
        return self.client.post("/vademecum/access-requests",
                                data=json.dumps(self.payload(**extra)),
                                content_type="application/json")

    def bo(self, method, path, data=None, headers=None):
        return self.client.open("/vademecum/admin" + path, method=method,
                                headers=self.adminHeaders if headers is None else headers,
                                data=json.dumps(data) if data is not None else None,
                                content_type="application/json")

    def assert_error(self, res, httpStatus, field, code):
        self.assertEqual(res.status_code, httpStatus, res.get_data(as_text=True))
        self.assertEqual(res.get_json()[field][0]["status"], code)

    # --- Solicitud pública ---

    def test_request_is_stored_without_school(self):
        res = self.request_access()
        self.assertEqual(res.status_code, 201, res.get_data(as_text=True))
        self.assertEqual(res.get_json()["status"], "pending")
        from app.models.vademecum import VademecumAccessRequest, VademecumTeacherAccount
        stored = VademecumAccessRequest.objects.get(id=res.get_json()["id"])
        self.assertEqual((stored.email, stored.institution, stored.schoolYear.id),
                         (EMAIL, u"U.E. Los Robles", self.year.id))
        self.assertIsNone(stored.account)
        self.assertEqual(VademecumTeacherAccount.objects.count(), 0)

    def test_request_stores_extended_profile_fields(self):
        res = self.request_access(
            gender="Femenino",
            role="Docente de aula",
            studentCount=32,
            state="Miranda",
            municipality="Chacao",
            classroomNotes=u"Trabajo con 3.º grado en lectura comprensiva.",
        )
        self.assertEqual(res.status_code, 201, res.get_data(as_text=True))
        records = self.bo("GET", "/access-requests?status=pending").get_json()["records"]
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["gender"], "Femenino")
        self.assertEqual(rec["role"], "Docente de aula")
        self.assertEqual(rec["studentCount"], 32)
        self.assertEqual(rec["state"], "Miranda")
        self.assertEqual(rec["municipality"], "Chacao")
        self.assertEqual(rec["classroomNotes"], u"Trabajo con 3.º grado en lectura comprensiva.")

    def test_request_validation(self):
        res = self.request_access(firstName="", institution="", email="x")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(set(res.get_json()), {"firstName", "institution", "email"})
        with mock.patch.dict(self.app.config, {"RECAPTCHA_SECRET_KEY": "secret"}):
            self.assert_error(self.request_access(), 400, "general", "105")

    def test_enrolled_email_does_not_need_a_request(self):
        enroll_vademecum_teacher(self.year, EMAIL)
        self.assert_error(self.request_access(), 409, "email", "106")

    def test_only_one_pending_request_or_authorization_per_year(self):
        self.request_access()
        self.assert_error(self.request_access(), 409, "email", "107")
        requestId = self.bo("GET", "/access-requests").get_json()["records"][0]["id"]
        self.bo("POST", "/access-requests/{}/approve".format(requestId))
        self.assert_error(self.request_access(), 409, "email", "107")

    def test_without_current_year_answers_117(self):
        self.year.status = "2"
        self.year.save()
        self.assert_error(self.request_access(), 409, "general", "117")

    # --- Revisión ---

    def first_request_id(self):
        self.request_access()
        return self.bo("GET", "/access-requests?status=pending").get_json()["records"][0]["id"]

    def test_list_filters_and_searches(self):
        self.request_access()
        self.request_access(email="ana@test.com", firstName="Ana", cardId="V-999")
        body = self.bo("GET", "/access-requests?status=pending").get_json()
        self.assertEqual([r["email"] for r in body["records"]], [EMAIL, "ana@test.com"])
        self.assertEqual(body["records"][0]["schoolYear"],
                         {"id": str(self.year.id), "name": "2026 - 2027"})
        self.assertIsNone(body["records"][0]["reviewedBy"])
        self.assertEqual(set(body["records"][0]),
                         {"id", "firstName", "lastName", "email", "cardId", "phone",
                          "gender", "institution", "role", "studentCount", "state",
                          "municipality", "classroomNotes", "schoolYear", "status",
                          "rejectionReason", "reviewedBy", "reviewedAt", "createdAt"})
        found = self.bo("GET", "/access-requests?q=v-999").get_json()["records"]
        self.assertEqual([r["email"] for r in found], ["ana@test.com"])
        self.assertEqual(
            self.bo("GET", "/access-requests?schoolYearId={}".format(self.year.id)).status_code,
            200)
        for query in ("?status=x", "?schoolYearId=x", "?q=" + "a" * 101, "?page=x",
                      "?page=0", "?pageSize=101"):
            self.assertEqual(self.bo("GET", "/access-requests" + query).status_code, 400, query)

    def test_approve_creates_pending_account_authorization_and_emails_the_link(self):
        requestId = self.first_request_id()
        res = self.bo("POST", "/access-requests/{}/approve".format(requestId))
        self.assertEqual(res.status_code, 200, res.get_data(as_text=True))
        body = res.get_json()
        self.assertEqual((body["status"], body["reviewedBy"]["id"]),
                         ("approved", str(self.admin.id)))
        from app.models.vademecum import VademecumAuthorization, VademecumTeacherAccount
        account = VademecumTeacherAccount.objects.get(email=EMAIL)
        self.assertEqual((account.status, account.firstName), ("pending", "Luis"))
        authorization = VademecumAuthorization.objects.get(account=account.id)
        self.assertEqual(authorization.schoolYear.id, self.year.id)
        self.assertEqual(self.mail_account_service.call_count, 1)
        self.assertIn("/verificar-email?token=", self.mail_account_service.call_args[0][0])
        self.assert_error(self.bo("POST", "/access-requests/{}/approve".format(requestId)),
                          409, "general", "118")

    def test_approve_reuses_an_active_account_and_notifies(self):
        from mongoengine import NotUniqueError
        from app.models.vademecum import VademecumAccessRequest, VademecumTeacherAccount
        from app.services.vademecum.access_request_service import AccessRequestService
        account = VademecumTeacherAccount(email=EMAIL, firstName="Luis", lastName="G",
                                          status="1", emailVerifiedAt=datetime.utcnow())
        account.set_password("clave-segura")
        account.save()
        requestId = self.first_request_id()
        self.bo("POST", "/access-requests/{}/approve".format(requestId))
        account.reload()
        self.assertEqual(account.status, "1")
        self.assertEqual(self.mail_account_service.call_count, 0)
        self.assertIn("aprobado", self.mail_access_request_service.call_args[0][2])

        # Cuenta borrada lógicamente se reactiva como pending; colisión concurrente la recupera
        deletedAcc = VademecumTeacherAccount(email="borrada@test.com", firstName="B",
                                             lastName="C", status="1", isDeleted=True)
        deletedAcc.set_password("clave-segura")
        deletedAcc.save()
        reqDeleted = VademecumAccessRequest(email="borrada@test.com", firstName="B", lastName="C",
                                            institution="UE", schoolYear=self.year)
        restored = AccessRequestService()._account_for(reqDeleted)
        self.assertEqual((restored.isDeleted, restored.status), (False, "pending"))

        reqRace = VademecumAccessRequest(email="race@test.com", firstName="R", lastName="C",
                                         institution="UE", schoolYear=self.year)
        raceAcc = VademecumTeacherAccount(email="race@test.com", firstName="R", lastName="C")
        realFirst = VademecumTeacherAccount.objects
        calls = []

        def fake_objects(**kw):
            calls.append(kw)
            if len(calls) == 1:
                return mock.MagicMock(first=lambda: None)
            return mock.MagicMock(first=lambda: raceAcc)

        with mock.patch.object(VademecumTeacherAccount, "objects", side_effect=fake_objects), \
                mock.patch.object(VademecumTeacherAccount, "save",
                                  side_effect=NotUniqueError("dup")):
            self.assertIs(AccessRequestService()._account_for(reqRace), raceAcc)

    def test_reject_requires_reason_and_emails_it(self):
        requestId = self.first_request_id()
        self.assert_error(self.bo("POST", "/access-requests/{}/reject".format(requestId),
                                     {"reason": ""}), 400, "reason", "2")
        res = self.bo("POST", "/access-requests/{}/reject".format(requestId),
                         {"reason": u"No es docente"})
        self.assertEqual((res.get_json()["status"], res.get_json()["rejectionReason"]),
                         ("rejected", u"No es docente"))
        self.assert_error(self.bo("POST", "/access-requests/{}/reject".format(requestId),
                                     {"reason": u"Otra vez"}), 409, "general", "118")
        self.assertIn(u"No es docente", self.mail_access_request_service.call_args[0][1])
        from app.models.vademecum import VademecumTeacherAccount
        self.assertEqual(VademecumTeacherAccount.objects.count(), 0)
        # Rechazada no bloquea una nueva solicitud
        self.assertEqual(self.request_access().status_code, 201)

    def test_email_failure_does_not_undo_the_review(self):
        from app.services.vademecum.access_request_service import notify
        self.mail_access_request_service.return_value = ({"msg": "Gmail down"}, 400)
        requestId = self.first_request_id()
        res = self.bo("POST", "/access-requests/{}/reject".format(requestId),
                         {"reason": "x"})
        self.assertEqual(res.status_code, 200)
        self.mail_access_request_service.side_effect = RuntimeError("smtp down")
        self.assertFalse(notify("a@b.co", "A", "Subj", ["Texto"]))

    def test_review_requires_admin(self):
        requestId = self.first_request_id()
        coordinator = self.create_user("coord@test.com", "10000002", "coordinator")
        for path in ("/access-requests", "/authorizations"):
            self.assertEqual(self.bo("GET", path, headers=self.headers(coordinator))
                             .status_code, 403)
        self.assertEqual(self.bo("POST", "/access-requests/{}/approve".format(requestId),
                                    headers={}).status_code, 401)

    # --- Autorización: externo y vencimiento ---

    def activate(self):
        from app.models.vademecum import VademecumTeacherAccount
        account = VademecumTeacherAccount.objects.get(email=EMAIL)
        account.set_password("clave-segura")
        account.status = "1"
        account.emailVerifiedAt = datetime.utcnow()
        account.save()
        from app.services.vademecum.token_service import issue_access_token
        return issue_access_token(account)

    def me(self, token):
        return self.client.get("/vademecum/me",
                               headers={"Authorization": "Bearer " + token}).get_json()

    def test_authorized_teacher_appears_as_external_until_the_year_changes(self):
        requestId = self.first_request_id()
        self.bo("POST", "/access-requests/{}/approve".format(requestId))
        token = self.activate()
        self.assertEqual(self.me(token)["access"]["origin"], "external")
        records = self.bo("GET", "/authorizations").get_json()["records"]
        self.assertEqual([r["account"]["email"] for r in records], [EMAIL])
        self.assertEqual(records[0]["accessRequestId"], requestId)
        self.assertEqual(records[0]["schoolYear"]["id"], str(self.year.id))
        self.assertEqual(records[0]["approvedBy"]["id"], str(self.admin.id))
        self.assertEqual(set(records[0]),
                         {"id", "account", "schoolYear", "accessRequestId", "approvedBy",
                          "approvedAt", "revokedAt"})

        # Nuevo año vigente: la autorización anterior ya no da acceso
        self.year.status = "2"
        self.year.save()
        self.assertEqual(self.bo("GET", "/authorizations").get_json()["records"], [])
        self.assertEqual(self.bo("GET", "/authorizations?schoolYearId=x").status_code, 400)
        create_school_year(name="2027 - 2028", start=datetime(2027, 9, 15),
                           end=datetime(2028, 7, 31))
        self.assertEqual(self.me(token)["access"]["origin"], "none")
        self.assertEqual(self.bo("GET", "/authorizations").get_json()["records"], [])
        self.assertEqual(self.bo("GET", "/authorizations?page=0").status_code, 400)
        old = self.bo("GET", "/authorizations?schoolYearId={}".format(self.year.id))
        self.assertEqual(len(old.get_json()["records"]), 1)

    def test_revoke_keeps_the_record_and_removes_access(self):
        requestId = self.first_request_id()
        self.bo("POST", "/access-requests/{}/approve".format(requestId))
        token = self.activate()
        authorizationId = self.bo("GET", "/authorizations").get_json()["records"][0]["id"]
        res = self.bo("POST", "/authorizations/{}/revoke".format(authorizationId))
        self.assertIsNotNone(res.get_json()["revokedAt"])
        self.assertEqual(self.me(token)["access"]["origin"], "none")
        # Una nueva solicitud aprobada renueva la misma autorización del año
        requestId = self.first_request_id()
        self.bo("POST", "/access-requests/{}/approve".format(requestId))
        self.assertEqual(self.me(token)["access"]["origin"], "external")
        from app.models.vademecum import VademecumAuthorization
        self.assertEqual(VademecumAuthorization.objects.count(), 1)


if __name__ == "__main__":
    unittest.main()
