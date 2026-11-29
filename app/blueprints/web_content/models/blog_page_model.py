# -*- coding: utf-8 -*-
# app/blueprints/web_content/models/blog_page_model.py


from mongoengine import EmbeddedDocument, StringField
from marshmallow import Schema, fields, post_load, EXCLUDE

from app.helpers.ma_schema_validators import not_blank, validate_image, Length
from app.helpers.ma_schema_fields import MAImageField


class BlogPage(EmbeddedDocument):
    backgroundImage = StringField()
    title = StringField(required=True)
    description = StringField(required=True)


"""
SCHEMAS FOR MODELS
"""


class BlogPageSchema(Schema):
    backgroundImage = MAImageField(validate=(validate_image), folder='webcontent')
    title = fields.Str(required=True, validate=(not_blank, Length(max=200)))
    description = fields.Str(
        required=True, validate=(not_blank, Length(max=500)))

    @post_load
    def make_document(self, data, **kwargs):
        return BlogPage(**data)

    class Meta:
        unknown = EXCLUDE
