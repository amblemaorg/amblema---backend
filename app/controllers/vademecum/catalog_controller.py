# -*- coding: utf-8 -*-
# app/controllers/vademecum/catalog_controller.py
"""Catálogo público: /vademecum/catalog-options, /vademecum/sheets y sus imágenes."""

import os

from flask import current_app, g, request, send_from_directory
from flask_restful import Resource

from app.helpers.vademecum_auth import vademecum_teacher_optional, vademecum_teacher_required
from app.services.vademecum.catalog_service import CatalogService, not_found
from app.services.vademecum.download_service import DownloadService

IMAGE_MAX_AGE = 60 * 60 * 24 * 365  # la URL lleva ?v=, así que la caché puede ser larga


class CatalogOptionsController(Resource):
    def get(self):
        return CatalogService().catalog_options()


class SiteContentController(Resource):
    def get(self):
        return CatalogService().site_content()


class SheetListController(Resource):
    @vademecum_teacher_optional
    def get(self):
        return CatalogService().list_sheets(request.args, g.vademecum_account)


class HomeController(Resource):
    @vademecum_teacher_optional
    def get(self):
        return CatalogService().home(g.vademecum_account)


class SheetDetailController(Resource):
    @vademecum_teacher_optional
    def get(self, sheetId):
        return CatalogService().sheet_detail(sheetId, g.vademecum_account)


def _send_image(sheetId, kind, private=False):
    storage = current_app.config.get("VADEMECUM_STORAGE_PATH")
    relative = CatalogService().image_path(sheetId, kind)
    if not storage or not relative:
        return not_found()
    root = os.path.realpath(storage)
    path = os.path.realpath(os.path.join(root, relative))
    # La ruta viene de la BD, pero nunca se sirve nada fuera del almacenamiento
    if not path.startswith(root + os.sep) or not os.path.isfile(path):
        return not_found()
    response = send_from_directory(os.path.dirname(path), os.path.basename(path),
                                   mimetype="image/webp", cache_timeout=IMAGE_MAX_AGE)
    scope = "private" if private else "public"
    response.headers["Cache-Control"] = "{}, max-age={}".format(scope, IMAGE_MAX_AGE)
    return response


class SheetThumbnailController(Resource):
    @vademecum_teacher_required
    def get(self, sheetId):
        catalog = CatalogService()
        sheet = catalog.published_sheet(sheetId, fields=("id", "file.thumbnailPath"))
        if not sheet:
            return not_found()
        denied = DownloadService().ensure_view_access(g.vademecum_account, sheet)
        if denied:
            return denied
        return _send_image(sheetId, "thumbnail", private=True)


class SheetPreviewController(Resource):
    def get(self, sheetId):
        return _send_image(sheetId, "preview")


PAGE_IMAGE_MAX_AGE = 60 * 5  # caché privada breve del navegador; evita redescargar al reabrir


class SheetPageController(Resource):
    @vademecum_teacher_required
    def get(self, sheetId, pageNumber):
        catalog = CatalogService()
        sheet = catalog.published_sheet(sheetId, fields=("id", "file.pageCount", "file.pdfPath"))
        if not sheet:
            return not_found()
        denied = DownloadService().ensure_view_access(g.vademecum_account, sheet)
        if denied:
            return denied
        path = catalog.page_image_path_for_sheet(sheet, pageNumber)
        if not path:
            return not_found()
        response = send_from_directory(os.path.dirname(path), os.path.basename(path),
                                       mimetype="image/webp", cache_timeout=PAGE_IMAGE_MAX_AGE)
        response.headers["Cache-Control"] = "private, max-age={}".format(PAGE_IMAGE_MAX_AGE)
        return response
