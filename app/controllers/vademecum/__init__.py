# -*- coding: utf-8 -*-
# app/controllers/vademecum/__init__.py
"""Recursos REST del módulo Vademécum. Se registran todos desde register_vademecum_resources."""


def _routes(path):
    """Cada ruta con y sin barra final, como el resto de la API."""
    return (path, path + "/")


def register_vademecum_resources(api):
    from app.controllers.vademecum.auth_controller import (
        ActiveSchoolsController, RegisterController, VerifyEmailController,
        ResendVerificationController)

    api.add_resource(ActiveSchoolsController, *_routes("/vademecum/auth/schools"))
    api.add_resource(RegisterController, *_routes("/vademecum/auth/register"))
    api.add_resource(VerifyEmailController, *_routes("/vademecum/auth/verify-email"))
    api.add_resource(ResendVerificationController,
                     *_routes("/vademecum/auth/resend-verification"))

    from app.controllers.vademecum.session_controller import (
        LoginController, RefreshController, ForgotPasswordController, ResetPasswordController,
        MeController, MePasswordController)

    api.add_resource(LoginController, *_routes("/vademecum/auth/login"))
    api.add_resource(RefreshController, *_routes("/vademecum/auth/refresh"))
    api.add_resource(ForgotPasswordController, *_routes("/vademecum/auth/forgot-password"))
    api.add_resource(ResetPasswordController, *_routes("/vademecum/auth/reset-password"))
    api.add_resource(MeController, *_routes("/vademecum/me"))
    api.add_resource(MePasswordController, *_routes("/vademecum/me/password"))

    from app.controllers.vademecum.catalog_controller import (
        CatalogOptionsController, SiteContentController, HomeController, SheetListController,
        SheetDetailController, SheetThumbnailController, SheetPreviewController,
        SheetPageController)

    api.add_resource(CatalogOptionsController, *_routes("/vademecum/catalog-options"))
    api.add_resource(HomeController, *_routes("/vademecum/home"))
    api.add_resource(SiteContentController, *_routes("/vademecum/site-content"))
    api.add_resource(SheetListController, *_routes("/vademecum/sheets"))
    api.add_resource(SheetDetailController, *_routes("/vademecum/sheets/<string:sheetId>"))
    api.add_resource(SheetThumbnailController,
                     "/vademecum/sheets/<string:sheetId>/thumbnail.webp")
    api.add_resource(SheetPreviewController, "/vademecum/sheets/<string:sheetId>/preview.webp")
    api.add_resource(SheetPageController,
                     "/vademecum/sheets/<string:sheetId>/pages/<int:pageNumber>.webp")

    from app.controllers.vademecum.download_controller import SheetDownloadController

    api.add_resource(SheetDownloadController,
                     *_routes("/vademecum/sheets/<string:sheetId>/download"))

    from app.controllers.vademecum.admin_controller import (
        AdminSheetTypeListController, AdminSheetTypeController, AdminAreaListController,
        AdminAreaController, AdminSheetListController, AdminSheetPublishManyController,
        AdminSheetController, AdminSheetPublishController, AdminSheetUnpublishController,
        AdminSheetFileController, AdminSiteContentListController, AdminSiteContentController)

    admin = "/vademecum/admin"
    api.add_resource(AdminSheetTypeListController, *_routes(admin + "/sheet-types"))
    api.add_resource(AdminSheetTypeController,
                     *_routes(admin + "/sheet-types/<string:sheetTypeId>"))
    api.add_resource(AdminAreaListController, *_routes(admin + "/areas"))
    api.add_resource(AdminAreaController, *_routes(admin + "/areas/<string:areaId>"))
    api.add_resource(AdminSheetListController, *_routes(admin + "/sheets"))
    # /sheets/publish va antes de /sheets/<sheetId> para no tomar "publish" como id
    api.add_resource(AdminSheetPublishManyController, *_routes(admin + "/sheets/publish"))
    api.add_resource(AdminSheetController, *_routes(admin + "/sheets/<string:sheetId>"))
    api.add_resource(AdminSheetPublishController,
                     *_routes(admin + "/sheets/<string:sheetId>/publish"))
    api.add_resource(AdminSheetUnpublishController,
                     *_routes(admin + "/sheets/<string:sheetId>/unpublish"))
    api.add_resource(AdminSheetFileController, admin + "/sheets/<string:sheetId>/file")
    api.add_resource(AdminSiteContentListController, *_routes(admin + "/site-content"))
    api.add_resource(AdminSiteContentController,
                     *_routes(admin + "/site-content/<string:key>"))

    from app.controllers.vademecum.access_controller import (
        AccessRequestController, AdminAccessRequestListController,
        AdminAccessRequestApproveController, AdminAccessRequestRejectController,
        AdminAuthorizationListController, AdminAuthorizationRevokeController,
        AdminTeacherListController)

    api.add_resource(AccessRequestController, *_routes("/vademecum/access-requests"))
    api.add_resource(AdminAccessRequestListController, *_routes(admin + "/access-requests"))
    api.add_resource(AdminAccessRequestApproveController,
                     *_routes(admin + "/access-requests/<string:requestId>/approve"))
    api.add_resource(AdminAccessRequestRejectController,
                     *_routes(admin + "/access-requests/<string:requestId>/reject"))
    api.add_resource(AdminAuthorizationListController, *_routes(admin + "/authorizations"))
    api.add_resource(AdminAuthorizationRevokeController,
                     *_routes(admin + "/authorizations/<string:authorizationId>/revoke"))
    api.add_resource(AdminTeacherListController, *_routes(admin + "/teachers"))

    from app.controllers.vademecum.indicator_controller import (
        AdminIndicatorsController, AdminIndicatorTeachersController,
        AdminIndicatorTeachersExportController, AdminIndicatorTeacherDownloadsController)

    api.add_resource(AdminIndicatorsController, *_routes(admin + "/indicators"))
    api.add_resource(AdminIndicatorTeachersController, *_routes(admin + "/indicators/teachers"))
    api.add_resource(AdminIndicatorTeachersExportController,
                     *_routes(admin + "/indicators/teachers/export"))
    api.add_resource(AdminIndicatorTeacherDownloadsController,
                     *_routes(admin + "/indicators/teachers/<string:accountId>/downloads"))

    from app.controllers.vademecum.library_controller import (
        MyDownloadsController, MyFavoritesController, MyFavoriteController)

    api.add_resource(MyDownloadsController, *_routes("/vademecum/me/downloads"))
    api.add_resource(MyFavoritesController, *_routes("/vademecum/me/favorites"))
    api.add_resource(MyFavoriteController, *_routes("/vademecum/me/favorites/<string:sheetId>"))

    from app.controllers.vademecum.rating_controller import (
        MyRatingController, SheetCommentsController, AdminRatingListController,
        AdminRatingApproveController, AdminRatingHideController)

    api.add_resource(MyRatingController, *_routes("/vademecum/me/ratings/<string:sheetId>"))
    api.add_resource(SheetCommentsController,
                     *_routes("/vademecum/sheets/<string:sheetId>/comments"))
    api.add_resource(AdminRatingListController, *_routes(admin + "/ratings"))
    api.add_resource(AdminRatingApproveController,
                     *_routes(admin + "/ratings/<string:ratingId>/approve"))
    api.add_resource(AdminRatingHideController,
                     *_routes(admin + "/ratings/<string:ratingId>/hide"))
