# manage.py

from datetime import datetime
import os
import click

from app import create_app, db
from app.models.role_model import Role, Permission, ActionHandler
from app.models.entity_model import Entity
from app.models.user_model import User
from app.models.school_year_model import SchoolYear
from app.models.step_model import Step

app = create_app(config_instance=os.getenv('INSTANCE'))
app.app_context().push()


@app.cli.command("create_super_user")
@click.argument("email")
@click.argument("password")
def create_super_user(email, password):
    role = Role.objects(devName="superadmin").first()
    if not role:
        click.echo("Super admin role is required")
        return "Super admin role is required"
    user = User.objects(email=str(email).lower()).first()
    if not user:
        user = User(
            firstName="Super",
            lastName="Admin",
            name="Super Admin",
            email=str(email).lower(),
            password=str(password),
            cardType="1",
            cardId="00000000",
            birthdate=datetime.utcnow(),
            homePhone="07000000000",
            userType="0",
            phone="02322322323",
            role=role)
        user.setHashPassword()
        user.save()


@app.cli.command("refresh_projects")
def refresh_projects():
    from app.helpers.utilities_helpers import refresh_projects
    refresh_projects()


@app.cli.command("refresh_users_projects")
def refresh_users_projects():
    from app.helpers.utilities_helpers import refresh_users_projects
    refresh_users_projects()


@app.cli.command("refresh_home_page_counts")
def refresh_home_page_counts():
    from app.helpers.utilities_helpers import refresh_home_statistics
    refresh_home_statistics()


@app.cli.command("create_entity_actions")
def create_entity_actions():
    from app.helpers.handler_seeds import create_entities
    create_entities()


@app.cli.command("create_standard_roles")
def create_standard_roles():
    from app.helpers.handler_seeds import create_standard_roles
    return create_standard_roles()


@app.cli.command("refresh_role_permissions")
def refresh_role_permissions():
    from app.helpers.utilities_helpers import refresh_role_permissions
    return refresh_role_permissions()

@app.cli.command("add_teacher_coevaluation_permission")
def add_teacher_coevaluation_permission():
    from app.helpers.utilities_helpers import add_teacher_coevaluation_permission
    click.echo(add_teacher_coevaluation_permission())


@app.cli.command("copy_steps")
def copy_steps():
    from app.helpers.utilities_helpers import copy_steps
    return copy_steps()


@app.cli.command("create_states_municipalities")
def create_states_municipalities():
    from app.helpers.handler_seeds import create_states_and_municipalities
    return create_states_and_municipalities()


@app.cli.command("create_initial_steps")
def create_initial_steps():
    from app.helpers.handler_seeds import create_initial_steps
    return create_initial_steps()


@app.cli.command("create_initial_schoolyear")
@click.argument("startdate")
@click.argument("enddate")
def create_initial_schoolyear(startdate, enddate):
    """
    Script for create a initial school year
    Params:
      startDate: str yyyy-mm-dd
      endDate: str yyyy-mm-dd
    """
    ys, ms, ds = startdate.split("-")
    ye, me, de = enddate.split("-")
    schoolYear = SchoolYear(
        name="Año Escolar " + str(ys) + " - " + str(ye),
        startDate=startdate,
        endDate=enddate)
    schoolYear.save()


@app.cli.command("create_peca_setting")
def create_peca_setting():
    from app.models.school_year_model import SchoolYear
    schoolYear = SchoolYear.objects(isDeleted=False, status="1").first()
    if schoolYear:
        if not schoolYear.pecaSetting:
            schoolYear.initFirstPecaSetting()
            schoolYear.save()


@app.cli.command("ensure_vademecum_indexes")
def ensure_vademecum_indexes():
    from app.helpers.vademecum_seeds import ensure_vademecum_indexes as ensure
    click.echo(f'Vademecum: indexes ensured for {ensure()} models')


@app.cli.command("create_vademecum_seeds")
def create_vademecum_seeds():
    from app.helpers.vademecum_seeds import seed_vademecum
    click.echo(f'Vademecum seeds created: {seed_vademecum()}')


@app.cli.command("link_vademecum_area_types")
def link_vademecum_area_types():
    """Áreas sin tipo de ficha: se les dan todos los tipos activos (idempotente)."""
    from app.helpers.vademecum_seeds import link_vademecum_area_types as link
    click.echo(f'Vademecum area types: {link()}')


@app.cli.command("remove_vademecum_series")
def remove_vademecum_series():
    """Retiro de las series (2026-11-23): limpia una base con datos previos (idempotente)."""
    from app.helpers.vademecum_seeds import remove_vademecum_series as remove
    click.echo(f'Vademecum series removed: {remove()}')


@app.cli.command("ensure_vademecum_permission")
def ensure_vademecum_permission():
    """BO-01: entidad "Vademécum" y su acción, activa en superadmin y admin (idempotente)."""
    from app.helpers.vademecum_seeds import ensure_vademecum_permission as ensure
    click.echo(f'Vademecum permission: {ensure()}')


@app.cli.command("generate_vademecum_page_images")
def generate_vademecum_page_images():
    """Genera las caras 1..N (1200 px) que faltan en fichas ya subidas (idempotente)."""
    from app.models.vademecum import VademecumSheet
    from app.services.vademecum.sheet_media import regenerate_page_images
    generated = 0
    for sheet in VademecumSheet.objects(isDeleted=False, file__ne=None):
        generated += regenerate_page_images(sheet.file)
    click.echo(f'Vademecum page images generated: {generated}')


if __name__ == "__main__":
    app.cli()
