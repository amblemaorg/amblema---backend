# -*- coding: utf-8 -*-
# app/tests/integration/vademecum_teachers_admin_test.py
"""Listado administrativo de docentes con acceso a Vademécum (/vademecum/admin/teachers)."""

import unittest
from datetime import datetime

from bson import ObjectId

from app.models.peca_project_model import PecaProject
from app.models.user_model import User
from app.models.vademecum import VademecumAuthorization, VademecumTeacherAccount
from app.tests.fixtures import create_school_year
from app.tests.integration.vademecum_base import VademecumAdminTestBase


def _teacher_row(email, firstName="Ana", lastName="Perez", cardId="12345678",
                 phone="04141112233", status="1", isDeleted=False):
    return {
        "id": ObjectId(),
        "firstName": firstName,
        "lastName": lastName,
        "email": email,
        "cardId": cardId,
        "phone": phone,
        "status": status,
        "isDeleted": isDeleted,
    }


def _section_row(grade, teacherRow, isDeleted=False):
    return {
        "id": ObjectId(),
        "grade": grade,
        "name": "A",
        "isDeleted": isDeleted,
        "teacher": {
            "id": str(teacherRow["id"]),
            "firstName": teacherRow["firstName"],
            "lastName": teacherRow["lastName"],
        },
    }


class VademecumTeachersAdminTest(VademecumAdminTestBase):

    def setUp(self):
        super(VademecumTeachersAdminTest, self).setUp()
        self.users = User._get_collection()
        self.pecas = PecaProject._get_collection()
        self.year = create_school_year(name="2026 - 2027", start=datetime(2026, 10, 14),
                                       end=datetime(2027, 8, 31), status="1")
        self.oldYear = create_school_year(name="2025 - 2026", start=datetime(2025, 9, 29),
                                          end=datetime(2026, 10, 14), status="2")

    def add_school(self, name, teachers, sections=(), year=None, status="1",
                   isDeleted=False, withPeca=True):
        schoolId = self.users.insert_one({
            "_cls": "User.SchoolUser",
            "name": name,
            "code": name[:4].upper(),
            "email": "{}@escuela.test".format(name.lower().replace(" ", "")),
            "status": status,
            "isDeleted": isDeleted,
            "teachers": list(teachers),
        }).inserted_id
        if withPeca:
            self.pecas.insert_one({
                "schoolYear": (year or self.year).id,
                "project": {
                    "id": str(ObjectId()),
                    "school": {"id": str(schoolId), "name": name, "code": name[:4].upper()},
                },
                "school": {"name": name, "sections": list(sections)},
                "isDeleted": False,
            })
        return str(schoolId)

    def add_account(self, email, firstName="Luis", lastName="Gomez", status="1",
                    lastLoginAt=None):
        account = VademecumTeacherAccount(
            email=email,
            firstName=firstName,
            lastName=lastName,
            status=status,
            lastLoginAt=lastLoginAt,
        ).save()
        return account

    def authorize(self, account, year=None, revokedAt=None):
        return VademecumAuthorization(
            account=account,
            schoolYear=(year or self.year),
            approvedBy=self.admin,
            revokedAt=revokedAt,
        ).save()

    def get_teachers(self, query="", headers=None):
        path = "/vademecum/admin/teachers" + ("?" + query if query else "")
        return self.client.get(path, headers=self.adminHeaders if headers is None else headers)

    def test_requires_admin_permission(self):
        res = self.get_teachers(headers={})
        self.assertEqual(res.status_code, 401)

    def test_lists_only_teachers_with_active_access(self):
        ana = _teacher_row("Ana@School.edu ", firstName="Ana", lastName="Diaz", cardId="V-100")
        pedro = _teacher_row("pedro@school.edu", firstName="Pedro", lastName="Ruiz", cardId="V-200")
        pendiente = _teacher_row("pend@school.edu", firstName="Pend", lastName="Doc")
        bloqueado = _teacher_row("bloq@school.edu", firstName="Bloq", lastName="Doc")
        inactivo = _teacher_row("inactivo@school.edu", firstName="No", lastName="Sale", status="2")
        schoolId = self.add_school("Escuela Uno", [ana, pedro, pendiente, bloqueado, inactivo],
                                   [_section_row("3", ana), _section_row("1", ana)])

        # Ana tiene cuenta activa; Pedro no se ha registrado; pend/bloq no tienen acceso activo
        anaAccount = self.add_account("ana@school.edu", firstName="Ana", lastName="Diaz",
                                      status="1", lastLoginAt=datetime(2026, 11, 20, 14, 30))
        self.add_account("pend@school.edu", firstName="Pend", lastName="Doc", status="pending")
        self.add_account("bloq@school.edu", firstName="Bloq", lastName="Doc", status="2")

        # Externo autorizado activo + externo pendiente (no debe salir) + externo revocado (no debe salir)
        extAcc = self.add_account("ext@gmail.com", firstName="Carla", lastName="Mora", status="1")
        self.authorize(extAcc)
        extPend = self.add_account("extpend@gmail.com", firstName="Sin", lastName="Activar",
                                   status="pending")
        self.authorize(extPend)
        revokedAcc = self.add_account("rev@gmail.com", firstName="Rev", lastName="Ok", status="1")
        self.authorize(revokedAcc, revokedAt=datetime(2026, 11, 1))

        # Escuela sin PECA este año no aporta docentes aunque tengan cuenta activa
        self.add_school("Sin Peca", [_teacher_row("sinpeca@school.edu")], withPeca=False)
        self.add_account("sinpeca@school.edu", firstName="Sin", lastName="Peca", status="1")

        res = self.get_teachers()
        self.assertEqual(res.status_code, 200, res.get_data(as_text=True))
        body = res.get_json()
        self.assertEqual(body["schoolYear"]["id"], str(self.year.id))
        self.assertEqual(body["pagination"]["total"], 2)

        byEmail = {r["email"]: r for r in body["records"]}
        self.assertEqual(set(byEmail.keys()), {"ana@school.edu", "ext@gmail.com"})

        self.assertEqual(byEmail["ana@school.edu"]["origin"], "enrollment")
        self.assertEqual(byEmail["ana@school.edu"]["accountStatus"], "1")
        self.assertEqual(byEmail["ana@school.edu"]["accountId"], str(anaAccount.id))
        self.assertEqual(byEmail["ana@school.edu"]["schools"][0]["id"], schoolId)
        self.assertEqual(byEmail["ana@school.edu"]["schools"][0]["grades"], ["1", "3"])

        self.assertEqual(byEmail["ext@gmail.com"]["origin"], "external")
        self.assertEqual(byEmail["ext@gmail.com"]["accountStatus"], "1")
        self.assertEqual(byEmail["ext@gmail.com"]["schools"], [])
        self.assertIsNotNone(byEmail["ext@gmail.com"]["authorizedAt"])

    def test_enrollment_takes_precedence_over_external_authorization(self):
        ana = _teacher_row("ana@school.edu", firstName="Ana", lastName="Diaz")
        self.add_school("Escuela Uno", [ana])
        anaAcc = self.add_account("ana@school.edu", firstName="Ana", lastName="Diaz")
        self.authorize(anaAcc)

        resAll = self.get_teachers()
        self.assertEqual(resAll.status_code, 200)
        records = resAll.get_json()["records"]
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["origin"], "enrollment")

        # Al filtrar solo externos, no debe aparecer como externo
        resExt = self.get_teachers("origin=external")
        self.assertEqual(resExt.status_code, 200)
        self.assertEqual(resExt.get_json()["records"], [])

    def test_filters_by_year_origin_school_and_query(self):
        t1 = _teacher_row("uno@s1.edu", firstName="Maria", lastName="Silva", cardId="V-555")
        t2 = _teacher_row("dos@s2.edu", firstName="Jose", lastName="Lara", cardId="V-777")
        s1 = self.add_school("Escuela Alfa", [t1])
        self.add_school("Escuela Beta", [t2])
        self.add_account("uno@s1.edu", firstName="Maria", lastName="Silva", status="1")
        self.add_account("dos@s2.edu", firstName="Jose", lastName="Lara", status="1")

        ext = self.add_account("externo@correo.com", firstName="Elena", lastName="Paz", status="1")
        self.authorize(ext)

        oldTeacher = _teacher_row("viejo@old.edu", firstName="Old", lastName="Doc")
        self.add_school("Escuela Vieja", [oldTeacher], year=self.oldYear)
        self.add_account("viejo@old.edu", firstName="Old", lastName="Doc", status="1")

        # Filtro por escuela
        res = self.get_teachers("schoolId=" + s1)
        self.assertEqual([r["email"] for r in res.get_json()["records"]], ["uno@s1.edu"])

        # Filtro por origen externo
        res = self.get_teachers("origin=external")
        self.assertEqual([r["email"] for r in res.get_json()["records"]], ["externo@correo.com"])

        # Externo + escuela => vacío
        res = self.get_teachers("origin=external&schoolId=" + s1)
        self.assertEqual(res.get_json()["records"], [])

        # Filtro por año anterior
        res = self.get_teachers("schoolYearId=" + str(self.oldYear.id))
        self.assertEqual([r["email"] for r in res.get_json()["records"]], ["viejo@old.edu"])

        # Búsqueda por cédula y nombre
        res = self.get_teachers("q=555")
        self.assertEqual([r["email"] for r in res.get_json()["records"]], ["uno@s1.edu"])
        res = self.get_teachers("q=elena+paz")
        self.assertEqual([r["email"] for r in res.get_json()["records"]], ["externo@correo.com"])

    def test_pagination_and_validation_errors(self):
        teachers = [_teacher_row("d{}@s.edu".format(i), firstName="Doc{:02d}".format(i))
                    for i in range(5)]
        self.add_school("Escuela Uno", teachers)
        for i in range(5):
            self.add_account("d{}@s.edu".format(i), firstName="Doc{:02d}".format(i), status="1")

        res = self.get_teachers("page=2&pageSize=2")
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertEqual(body["pagination"], {"page": 2, "pageSize": 2, "total": 5, "pages": 3})
        self.assertEqual(len(body["records"]), 2)

        for bad in ("schoolYearId=bad", "origin=otro", "schoolId=bad", "page=0", "pageSize=999"):
            err = self.get_teachers(bad)
            self.assertEqual(err.status_code, 400, bad)


if __name__ == "__main__":
    unittest.main()
