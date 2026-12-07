# -*- coding: utf-8 -*-
# app/services/vademecum/teacher_admin_service.py
"""Docentes con acceso efectivo a Vademécum por año escolar (backoffice).

Incluye solo cuentas activas (`status="1"`, no borradas) en `vademecum_teacher_accounts`
que tengan acceso vigente en el año escolar:
- Docentes activos en matrícula PECA del año escolar (`origin="enrollment"`).
- Docentes externos con autorización vigente (no revocada) en ese año (`origin="external"`).

Si un correo está en matrícula y además tiene autorización externa en el mismo año,
prevalece matrícula (GES-02) y aparece una sola vez.
"""

import math

from bson import ObjectId

from app.models.peca_project_model import PecaProject
from app.models.school_year_model import SchoolYear
from app.models.user_model import User
from app.models.vademecum import VademecumAuthorization, VademecumTeacherAccount
from app.models.vademecum.constants import ORIGINS
from app.services.vademecum.catalog_service import (
    DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, MAX_QUERY_LENGTH, invalid, isoformat, object_id)
from app.services.vademecum.enrollment_service import (
    EnrollmentService, SCHOOL_USER_CLS, _as_object_id, _key, _sorted_grades, normalize_email)


def _year_ref(schoolYear):
    return {"id": str(schoolYear.id), "name": schoolYear.name} if schoolYear else None


def _page_args(args):
    try:
        page = int(args.get("page") or 1)
        pageSize = int(args.get("pageSize") or DEFAULT_PAGE_SIZE)
    except (TypeError, ValueError):
        return None, None, invalid("page")
    if page < 1:
        return None, None, invalid("page")
    if not 1 <= pageSize <= MAX_PAGE_SIZE:
        return None, None, invalid("pageSize")
    return page, pageSize, None


def _pagination(page, pageSize, total):
    pages = int(math.ceil(float(total) / pageSize)) if total else 0
    return {"page": page, "pageSize": pageSize, "total": total, "pages": pages}


def _empty_response(schoolYear, pageSize):
    return {
        "schoolYear": _year_ref(schoolYear),
        "records": [],
        "pagination": {"page": 1, "pageSize": pageSize, "total": 0, "pages": 0},
    }


def _matches_query(record, q_lower):
    fields = (
        record.get("email") or "",
        record.get("firstName") or "",
        record.get("lastName") or "",
        u"{} {}".format(record.get("firstName") or "", record.get("lastName") or "").strip(),
        record.get("cardId") or "",
    )
    return any(q_lower in value.lower() for value in fields if value)


class TeacherAdminService(object):

    def __init__(self, enrollmentService=None):
        self.enrollment = enrollmentService or EnrollmentService()

    def _school_year(self, args):
        schoolYearId = args.get("schoolYearId")
        if not schoolYearId:
            return self.enrollment.current_school_year(), None
        oid = object_id(schoolYearId)
        schoolYear = oid and SchoolYear.objects(id=oid).first()
        return (schoolYear, None) if schoolYear else (None, invalid("schoolYearId"))

    def list_teachers(self, args):
        schoolYear, failure = self._school_year(args)
        if failure:
            return failure
        page, pageSize, failure = _page_args(args)
        if failure:
            return failure

        origin = args.get("origin") or None
        if origin and origin not in ORIGINS:
            return invalid("origin")

        schoolId = args.get("schoolId") or None
        if schoolId and not object_id(schoolId):
            return invalid("schoolId")

        q = (args.get("q") or "").strip()
        if len(q) > MAX_QUERY_LENGTH:
            return invalid("q")

        if not schoolYear:
            return _empty_response(None, pageSize), 200

        byEmail = {}

        if origin in (None, "enrollment"):
            self._collect_enrolled(schoolYear, schoolId, byEmail)

        # Los externos no pertenecen a ninguna escuela PECA
        if origin in (None, "external") and not schoolId:
            excluded = set(byEmail.keys()) if origin is None else None
            self._collect_external(schoolYear, byEmail, excluded)

        records = list(byEmail.values())
        for record in records:
            record["schools"].sort(key=lambda s: (s["name"] or "").lower())

        if q:
            q_lower = q.lower()
            records = [r for r in records if _matches_query(r, q_lower)]

        records.sort(key=lambda r: (
            (r.get("firstName") or "").lower(),
            (r.get("lastName") or "").lower(),
            r.get("email") or "",
        ))

        total = len(records)
        start = (page - 1) * pageSize
        page_records = records[start:start + pageSize]

        return {
            "schoolYear": _year_ref(schoolYear),
            "records": page_records,
            "pagination": _pagination(page, pageSize, total),
        }, 200

    def _collect_enrolled(self, schoolYear, schoolId, byEmail):
        pecaQuery = {
            "schoolYear": {"$in": [schoolYear.id, str(schoolYear.id)]},
            "isDeleted": False,
        }
        if schoolId:
            pecaQuery["project.school.id"] = {"$in": [schoolId, ObjectId(schoolId)]}

        pecas = PecaProject._get_collection().find(
            pecaQuery,
            {"project.school.id": 1, "school.sections.grade": 1,
             "school.sections.isDeleted": 1, "school.sections.teacher.id": 1})

        schoolOids = {}
        gradesBySchoolTeacher = {}
        for peca in pecas:
            rawSchoolId = ((peca.get("project") or {}).get("school") or {}).get("id")
            sid = _key(rawSchoolId)
            oid = _as_object_id(rawSchoolId)
            if not oid:
                continue
            schoolOids[sid] = oid
            for section in (peca.get("school") or {}).get("sections") or []:
                teacher = section.get("teacher") or {}
                tid = _key(teacher.get("id"))
                if not section.get("isDeleted") and section.get("grade") and tid:
                    gradesBySchoolTeacher.setdefault((sid, tid), []).append(section["grade"])

        if not schoolOids:
            return

        schoolsCursor = User._get_collection().find(
            {"_cls": SCHOOL_USER_CLS, "status": "1", "isDeleted": False,
             "_id": {"$in": list(schoolOids.values())}},
            {"name": 1, "code": 1, "teachers.id": 1, "teachers.email": 1,
             "teachers.firstName": 1, "teachers.lastName": 1,
             "teachers.cardId": 1, "teachers.phone": 1,
             "teachers.status": 1, "teachers.isDeleted": 1})

        # (email, schoolId) -> acumulado de grados (un email puede repetirse en la misma escuela)
        enrolledByEmail = {}
        schoolMapByEmail = {}
        for school in schoolsCursor:
            sid = _key(school["_id"])
            schoolName = (school.get("name") or "").strip()
            schoolCode = (school.get("code") or "").strip() or None
            for teacher in school.get("teachers") or []:
                if teacher.get("status") != "1" or teacher.get("isDeleted"):
                    continue
                email = normalize_email(teacher.get("email"))
                if not email:
                    continue
                tid = _key(teacher.get("id"))
                grades = gradesBySchoolTeacher.get((sid, tid), [])

                entry = enrolledByEmail.get(email)
                if not entry:
                    entry = {
                        "email": email,
                        "firstName": (teacher.get("firstName") or "").strip(),
                        "lastName": (teacher.get("lastName") or "").strip(),
                        "cardId": teacher.get("cardId") or None,
                        "phone": teacher.get("phone") or None,
                        "origin": "enrollment",
                        "schools": [],
                        "accountId": None,
                        "accountStatus": None,
                        "lastLoginAt": None,
                        "authorizedAt": None,
                    }
                    enrolledByEmail[email] = entry
                else:
                    if not entry["firstName"] and teacher.get("firstName"):
                        entry["firstName"] = teacher.get("firstName").strip()
                    if not entry["lastName"] and teacher.get("lastName"):
                        entry["lastName"] = teacher.get("lastName").strip()
                    if not entry["cardId"] and teacher.get("cardId"):
                        entry["cardId"] = teacher.get("cardId")
                    if not entry["phone"] and teacher.get("phone"):
                        entry["phone"] = teacher.get("phone")

                schoolsForEmail = schoolMapByEmail.setdefault(email, {})
                schoolEntry = schoolsForEmail.get(sid)
                if not schoolEntry:
                    schoolEntry = {
                        "id": sid,
                        "name": schoolName,
                        "code": schoolCode,
                        "grades": list(grades),
                    }
                    schoolsForEmail[sid] = schoolEntry
                    entry["schools"].append(schoolEntry)
                elif grades:
                    schoolEntry["grades"].extend(grades)

        if not enrolledByEmail:
            return

        # Solo docentes con cuenta activa en Vademécum (tienen acceso efectivo al portal)
        accountsCursor = VademecumTeacherAccount._get_collection().find(
            {"email": {"$in": list(enrolledByEmail.keys())}, "status": "1", "isDeleted": False},
            {"email": 1, "firstName": 1, "lastName": 1, "status": 1, "lastLoginAt": 1})
        for account in accountsCursor:
            email = normalize_email(account.get("email"))
            entry = enrolledByEmail.get(email)
            if not entry:
                continue
            for s in entry["schools"]:
                s["grades"] = _sorted_grades(s["grades"])
            entry["accountId"] = str(account["_id"])
            entry["accountStatus"] = account.get("status")
            entry["lastLoginAt"] = isoformat(account.get("lastLoginAt"))
            if not entry["firstName"] and account.get("firstName"):
                entry["firstName"] = account.get("firstName").strip()
            if not entry["lastName"] and account.get("lastName"):
                entry["lastName"] = account.get("lastName").strip()
            byEmail[email] = entry

    def _enrolled_emails(self, schoolYear):
        pecas = PecaProject._get_collection().find(
            {"schoolYear": {"$in": [schoolYear.id, str(schoolYear.id)]}, "isDeleted": False},
            {"project.school.id": 1})
        schoolOids = []
        seen = set()
        for peca in pecas:
            oid = _as_object_id(((peca.get("project") or {}).get("school") or {}).get("id"))
            if oid and oid not in seen:
                seen.add(oid)
                schoolOids.append(oid)
        if not schoolOids:
            return set()
        schoolsCursor = User._get_collection().find(
            {"_cls": SCHOOL_USER_CLS, "status": "1", "isDeleted": False,
             "_id": {"$in": schoolOids}},
            {"teachers.email": 1, "teachers.status": 1, "teachers.isDeleted": 1})
        emails = set()
        for school in schoolsCursor:
            for teacher in school.get("teachers") or []:
                if teacher.get("status") == "1" and not teacher.get("isDeleted"):
                    email = normalize_email(teacher.get("email"))
                    if email:
                        emails.add(email)
        return emails

    def _collect_external(self, schoolYear, byEmail, excludedEmails=None):
        authDocs = list(VademecumAuthorization._get_collection().find(
            {"schoolYear": schoolYear.id, "revokedAt": None},
            {"account": 1, "approvedAt": 1}))
        if not authDocs:
            return

        if excludedEmails is None:
            excludedEmails = self._enrolled_emails(schoolYear)

        approvedByAccount = {}
        accountIds = []
        for doc in authDocs:
            aid = doc.get("account")
            if aid:
                accountIds.append(aid)
                approvedByAccount[str(aid)] = doc.get("approvedAt")

        if not accountIds:
            return

        accountsCursor = VademecumTeacherAccount._get_collection().find(
            {"_id": {"$in": accountIds}, "status": "1", "isDeleted": False},
            {"email": 1, "firstName": 1, "lastName": 1, "status": 1, "lastLoginAt": 1})

        for account in accountsCursor:
            email = normalize_email(account.get("email"))
            if not email or email in byEmail or email in excludedEmails:
                # Si ya está en matrícula este año, prevalece matrícula
                continue
            aid = str(account["_id"])
            byEmail[email] = {
                "email": email,
                "firstName": (account.get("firstName") or "").strip(),
                "lastName": (account.get("lastName") or "").strip(),
                "cardId": None,
                "phone": None,
                "origin": "external",
                "schools": [],
                "accountId": aid,
                "accountStatus": account.get("status") or "pending",
                "lastLoginAt": isoformat(account.get("lastLoginAt")),
                "authorizedAt": isoformat(approvedByAccount.get(aid)),
            }
