# -*- coding: utf-8 -*-
# app/schemas/vademecum/auth_schema.py
"""Validación de los payloads de autenticación del docente (GES-03)."""

import re

from marshmallow import EXCLUDE, Schema, ValidationError, fields, pre_load, validates_schema

from app.helpers.ma_schema_validators import Length, not_blank, validate_email

NAME_LENGTH = Length(max=60)
PASSWORD_LENGTH = Length(min=8, max=64)
PASSWORD_FIELDS = ("password", "currentPassword", "newPassword")
HAS_LETTER_RE = re.compile(u"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]")
HAS_DIGIT_RE = re.compile(r"\d")


def validate_password_strength(value):
    if not value or not value.strip():
        raise ValidationError({"status": "2", "msg": "Field can't be blank"})
    if not HAS_LETTER_RE.search(value) or not HAS_DIGIT_RE.search(value):
        raise ValidationError({
            "status": "5",
            "msg": "Password must include at least one letter and one number",
        })


class _Strict(Schema):
    class Meta:
        unknown = EXCLUDE

    @pre_load
    def strip_strings(self, data, **kwargs):
        if not isinstance(data, dict):
            return data
        return {k: (v.strip() if isinstance(v, str) and k not in PASSWORD_FIELDS else v)
                for k, v in data.items()}


class RegisterSchema(_Strict):
    firstName = fields.Str(load_default=None, allow_none=True, validate=(not_blank, NAME_LENGTH))
    lastName = fields.Str(load_default=None, allow_none=True, validate=(not_blank, NAME_LENGTH))
    schoolId = fields.Str(load_default=None, allow_none=True, validate=not_blank)
    email = fields.Str(required=True, validate=(not_blank, validate_email))
    recaptchaToken = fields.Str(load_default=None, allow_none=True)

    @validates_schema(skip_on_field_errors=False)
    def require_names_without_school(self, data, **kwargs):
        if data.get("schoolId"):
            return
        errors = {}
        if not data.get("firstName"):
            errors["firstName"] = [{"status": "2", "msg": "Missing data for required field."}]
        if not data.get("lastName"):
            errors["lastName"] = [{"status": "2", "msg": "Missing data for required field."}]
        if errors:
            raise ValidationError(errors)


class EmailSchema(_Strict):
    email = fields.Str(required=True, validate=(not_blank, validate_email))
    recaptchaToken = fields.Str(load_default=None, allow_none=True)


class TokenPasswordSchema(_Strict):
    token = fields.Str(required=True, validate=not_blank)
    password = fields.Str(
        required=True,
        validate=(not_blank, PASSWORD_LENGTH, validate_password_strength),
    )


class LoginSchema(_Strict):
    email = fields.Str(required=True, validate=(not_blank, validate_email))
    password = fields.Str(required=True, validate=not_blank)
    recaptchaToken = fields.Str(load_default=None, allow_none=True)


class ProfileSchema(_Strict):
    firstName = fields.Str(validate=(not_blank, NAME_LENGTH))
    lastName = fields.Str(validate=(not_blank, NAME_LENGTH))


class ChangePasswordSchema(_Strict):
    currentPassword = fields.Str(required=True, validate=not_blank)
    newPassword = fields.Str(
        required=True,
        validate=(not_blank, PASSWORD_LENGTH, validate_password_strength),
    )
