# -*- coding: utf-8 -*-
"""
Seed the local ``amblema_qa`` database with deterministic test data for the
E2E suites of the stack upgrade (backoffice and public front).

Run it inside the backend container started with ``docker-compose.e2e.yml``::

    docker exec -w /home amblema_development_back python scripts/seed_qa.py --reset

Safety rules:

- It refuses to run unless the configured database name ends with ``_qa``.
- Every e-mail address uses the reserved ``example.invalid`` domain.
- Users and projects are created through the models (as ``app/tests/fixtures.py``
  does), so no registration e-mail is triggered. Teachers, sections and students
  go through the real API (Flask test client + JWT) to get the same validations
  as in normal use.
"""

import argparse
import json
import os
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pymongo.uri_parser import parse_uri  # noqa: E402

from app import create_app  # noqa: E402

QA_DB_SUFFIX = '_qa'
EMAIL_DOMAIN = 'example.invalid'
SUPERADMIN_EMAIL = 'qa-superadmin@' + EMAIL_DOMAIN
SUPERADMIN_PASSWORD = 'QaAdm26!'
# The backoffice login only accepts passwords of exactly 8 characters.
USER_PASSWORD = 'QaUser26'
SCHOOL_YEAR_START = '2026-09-15'
SCHOOL_YEAR_END = '2027-07-31'
LOCATIONS = [('Lara', 'Iribarren'), ('Zulia', 'Maracaibo'), ('Miranda', 'Sucre')]


def qa_email(local_part: str) -> str:
    """
    Build a non-deliverable e-mail address for seeded users.

    :param local_part: Part of the address before the ``@``.
    :return: The address under the reserved ``example.invalid`` domain.
    """
    return '{}@{}'.format(local_part, EMAIL_DOMAIN)


def assert_qa_database(app: Any) -> str:
    """
    Abort unless the app is connected to a database whose name ends with ``_qa``.

    :param app: Flask application already configured.
    :return: The database name.
    """
    host = app.config['MONGODB_SETTINGS']['host'] or ''
    db_name = parse_uri(host).get('database') or ''
    if not db_name.endswith(QA_DB_SUFFIX):
        sys.exit('Refusing to seed: database "{}" does not end with "{}".'.format(
            db_name, QA_DB_SUFFIX))
    return db_name


def reset_database(db_name: str) -> None:
    """
    Drop the QA database so the seed starts from a known state.

    :param db_name: Name of the database to drop; must end with ``_qa``.
    """
    from mongoengine.connection import get_connection

    if not db_name.endswith(QA_DB_SUFFIX):
        sys.exit('Refusing to drop "{}".'.format(db_name))
    get_connection().drop_database(db_name)
    print('Dropped database {}'.format(db_name))


def bootstrap() -> None:
    """
    Create the catalogs the application needs to work (same as the
    ``manage.py`` bootstrap commands), the active school year and the superadmin.
    """
    from app.helpers.handler_seeds import (
        create_entities, create_initial_steps, create_standard_roles,
        create_states_and_municipalities)
    from app.models.role_model import Role
    from app.models.school_year_model import SchoolYear
    from app.models.user_model import User

    if Role.objects.count():
        print('Bootstrap already present, skipping')
        return
    create_entities()
    create_standard_roles()
    create_states_and_municipalities()

    start_year = SCHOOL_YEAR_START.split('-')[0]
    end_year = SCHOOL_YEAR_END.split('-')[0]
    school_year = SchoolYear(
        name='Año Escolar {} - {}'.format(start_year, end_year),
        startDate=SCHOOL_YEAR_START, endDate=SCHOOL_YEAR_END)
    school_year.save()
    # Steps require an active school year.
    create_initial_steps()
    school_year.reload()
    if not school_year.pecaSetting:
        school_year.initFirstPecaSetting()
        school_year.save()

    superadmin = User(
        firstName='Super', lastName='Admin', name='Super Admin',
        email=SUPERADMIN_EMAIL, password=SUPERADMIN_PASSWORD, cardType='1',
        cardId='00000000', birthdate=datetime(1985, 1, 1), homePhone='02120000000',
        userType='0', phone='04120000000',
        role=Role.objects(devName='superadmin').first())
    superadmin.setHashPassword()
    superadmin.save()
    print('Bootstrap created (catalogs, school year, superadmin)')


def get_locations() -> List[Tuple[Any, Any]]:
    """
    Pick the seeded states and municipalities used by the test actors.

    :return: List of ``(state, municipality)`` pairs.
    """
    from app.models.state_model import Municipality, State

    pairs = []
    for state_name, municipality_name in LOCATIONS:
        state = State.objects(name=state_name).first() or State.objects.first()
        municipality = (Municipality.objects(state=state, name=municipality_name).first()
                        or Municipality.objects(state=state).first())
        pairs.append((state, municipality))
    return pairs


def save_with_password(document: Any) -> Any:
    """
    Hash the plain password of a user document and save it.

    :param document: Any ``User`` subclass instance with ``password`` set.
    :return: The saved document.
    """
    document.setHashPassword()
    document.save()
    return document


def role(dev_name: str) -> Any:
    """
    Get a standard role by its developer name.

    :param dev_name: Role ``devName`` (superadmin, admin, coordinator, sponsor, school).
    :return: The role document.
    """
    from app.models.role_model import Role

    return Role.objects(devName=dev_name).first()


def create_actors(locations: List[Tuple[Any, Any]]) -> Dict[str, List[Any]]:
    """
    Create admin, coordinators, sponsors and schools.

    :param locations: ``(state, municipality)`` pairs to spread the actors over.
    :return: Created documents grouped by actor type.
    """
    from app.models.admin_user_model import AdminUser
    from app.models.coordinator_user_model import CoordinatorUser
    from app.models.school_user_model import SchoolUser
    from app.models.sponsor_user_model import SponsorUser

    admin = save_with_password(AdminUser(
        firstName='Ana', lastName='Administradora', name='Ana Administradora',
        cardType='1', cardId='10000001', phone='04120000001', function='Coordinación QA',
        email=qa_email('qa-admin'), password=USER_PASSWORD, userType='1',
        role=role('admin')))

    coordinators = []
    for index, (first, last) in enumerate(
            [('Carla', 'Rojas'), ('Pedro', 'Silva'), ('María', 'Torres'), ('Jesús', 'Mora')], 1):
        state, municipality = locations[(index - 1) % len(locations)]
        coordinators.append(save_with_password(CoordinatorUser(
            firstName=first, lastName=last, cardType='1', cardId='2000000{}'.format(index),
            birthdate=datetime(1990, index, 1), gender=str(index % 2 + 1),
            homePhone='0251000000{}'.format(index), addressHome='Calle {}'.format(index),
            email=qa_email('qa-coordinador{}'.format(index)), password=USER_PASSWORD,
            userType='2', phone='0414000000{}'.format(index), role=role('coordinator'),
            addressState=state, addressMunicipality=municipality, isReferred=False)))

    sponsors = []
    for index, name in enumerate(
            ['Alimentos del Valle C.A.', 'Tecnología Andina S.A.', 'Fundación Horizonte'], 1):
        state, municipality = locations[(index - 1) % len(locations)]
        sponsors.append(save_with_password(SponsorUser(
            name=name, companyRif='J30000000{}'.format(index), companyType=str(index),
            companyPhone='0212000000{}'.format(index), contactFirstName='Contacto',
            contactLastName='Padrino {}'.format(index),
            contactPhone='0424000000{}'.format(index), addressHome='Av. {}'.format(index),
            email=qa_email('qa-padrino{}'.format(index)), password=USER_PASSWORD,
            userType='3', role=role('sponsor'), addressState=state,
            addressMunicipality=municipality)))

    schools = []
    for index, name in enumerate(
            ['U.E. Los Samanes', 'U.E. Simón Rodríguez', 'E.B. La Esperanza',
             'U.E. Andrés Bello', 'E.B. Rafael Urdaneta'], 1):
        state, municipality = locations[(index - 1) % len(locations)]
        schools.append(save_with_password(SchoolUser(
            name=name, code='QA00{}'.format(index), phone='0251100000{}'.format(index),
            schoolType='1', principalFirstName='Directora',
            principalLastName='Escuela {}'.format(index),
            principalEmail=qa_email('qa-directora{}'.format(index)),
            principalPhone='0416000000{}'.format(index), nTeachers=10 + index,
            nAdministrativeStaff=2, nLaborStaff=3, nStudents=150 + index * 10, nGrades=6,
            nSections=6 + index, schoolShift='1',
            email=qa_email('qa-escuela{}'.format(index)), password=USER_PASSWORD,
            userType='4', role=role('school'), addressState=state,
            addressMunicipality=municipality, address='Calle {} con Av. Principal'.format(index),
            addressCity=municipality.name)))

    print('Actors: 1 admin, {} coordinators, {} sponsors, {} schools'.format(
        len(coordinators), len(sponsors), len(schools)))
    return {'admin': [admin], 'coordinators': coordinators, 'sponsors': sponsors,
            'schools': schools}


def approve_all_steps(project: Any) -> None:
    """
    Approve every step of a project and move it to the PECA phase when complete.

    :param project: Project document with initialized ``stepsProgress``.
    """
    for step in project.stepsProgress.steps:
        step.approve()
    project.stepsProgress.updateProgress()
    if project.checkConfirm():
        project.phase = '2'
    project.save()


def create_projects(actors: Dict[str, List[Any]]) -> List[Any]:
    """
    Create projects in different states of the workflow.

    - Two complete projects with every step approved and their PECA.
    - One complete project still in the steps phase.
    - One project with only a coordinator.

    :param actors: Documents returned by :func:`create_actors`.
    :return: The projects that got a PECA.
    """
    from app.models.project_model import Project

    coordinators = actors['coordinators']
    sponsors = actors['sponsors']
    schools = actors['schools']

    with_peca = []
    for index in range(2):
        project = Project(coordinator=coordinators[index], sponsor=sponsors[index],
                          school=schools[index])
        project.save()
        approve_all_steps(project)
        project.createPeca()
        project.reload()
        with_peca.append(project)

    Project(coordinator=coordinators[2], sponsor=sponsors[2], school=schools[2]).save()
    Project(coordinator=coordinators[3]).save()

    print('Projects: {} with PECA (phase={}), 1 in steps phase, 1 coordinator-only'.format(
        len(with_peca), ','.join(p.phase for p in with_peca)))
    return with_peca


class ApiClient(object):
    """Authenticated wrapper around the Flask test client."""

    def __init__(self, app: Any) -> None:
        """
        Log in as the QA superadmin.

        :param app: Flask application.
        """
        self.client = app.test_client()
        res = self.client.post('/auth/login', data=json.dumps(
            {'email': SUPERADMIN_EMAIL, 'password': SUPERADMIN_PASSWORD}),
            content_type='application/json')
        if res.status_code != 200:
            sys.exit('Superadmin login failed: {}'.format(res.data))
        self.headers = {'Authorization': 'Bearer ' + res.get_json()['access_token']}

    def post(self, url: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        POST a JSON payload and fail loudly on any non-2xx response.

        :param url: API path.
        :param payload: JSON body.
        :return: Decoded JSON response.
        """
        res = self.client.post(url, data=json.dumps(payload), headers=self.headers,
                               content_type='application/json')
        if res.status_code >= 300:
            sys.exit('POST {} -> {}: {}'.format(url, res.status_code, res.data[:500]))
        return res.get_json()


STUDENT_NAMES = [
    ('Luis', 'Pérez', '1'), ('Ana', 'Gómez', '2'), ('José', 'Díaz', '1'),
    ('Valentina', 'Rivas', '2'), ('Miguel', 'Castro', '1'), ('Sofía', 'Méndez', '2'),
]


def create_peca_content(app: Any, projects: List[Any],
                        locations: List[Tuple[Any, Any]]) -> None:
    """
    Add teachers, sections and students to each PECA through the API.

    :param app: Flask application.
    :param projects: Projects with an active PECA.
    :param locations: ``(state, municipality)`` pairs for the teachers' address.
    """
    api = ApiClient(app)
    card_id = 30000000
    for p_index, project in enumerate(projects):
        peca_id = project.schoolYears[-1].pecaId
        school = project.school
        state, municipality = locations[p_index % len(locations)]
        n_sections = 3 if p_index == 0 else 1

        teacher_ids = []
        for t_index in range(n_sections):
            card_id += 1
            api.post('/schools/teachers/{}'.format(school.pk), {
                'firstName': 'Docente{}'.format(t_index + 1),
                'lastName': 'Escuela{}'.format(p_index + 1),
                'cardType': '1', 'cardId': str(card_id), 'gender': str(t_index % 2 + 1),
                'email': qa_email('qa-docente{}-{}'.format(p_index + 1, t_index + 1)),
                'phone': '04120001{:03d}'.format(card_id % 1000),
                'addressState': str(state.pk), 'addressMunicipality': str(municipality.pk),
                'address': 'Calle Docente', 'addressCity': 'Ciudad QA', 'status': '1'})
            school.reload()
            teacher_ids.append(str(school.teachers[-1].id))

        students = 0
        for s_index in range(n_sections):
            section = api.post('/pecaprojects/sections/{}'.format(peca_id), {
                'grade': str(s_index + 1), 'name': 'A', 'teacher': teacher_ids[s_index]})
            for first, last, gender in STUDENT_NAMES[:5 if p_index == 0 else 3]:
                card_id += 1
                api.post('/pecaprojects/students/{}/{}'.format(peca_id, section['id']), {
                    'firstName': first, 'lastName': last,
                    'birthdate': datetime(2016 - s_index, 3, 10).strftime('%Y-%m-%d %H:%M:%SZ'),
                    'gender': gender, 'cardId': str(card_id)})
                students += 1
        print('PECA {}: {} teachers, {} sections, {} students'.format(
            school.name, len(teacher_ids), n_sections, students))


def main(argv: Optional[List[str]] = None) -> None:
    """
    Entry point.

    :param argv: Command line arguments (defaults to ``sys.argv``).
    """
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--reset', action='store_true',
                        help='drop amblema_qa before seeding (recommended)')
    args = parser.parse_args(argv)

    app = create_app(config_instance=os.getenv('INSTANCE', 'development'))
    app.app_context().push()
    db_name = assert_qa_database(app)

    if args.reset:
        reset_database(db_name)

    from app.models.user_model import User
    if User.objects(email=qa_email('qa-admin')).first():
        sys.exit('Seed data already present in {}. Use --reset to rebuild it.'.format(db_name))

    bootstrap()
    locations = get_locations()
    actors = create_actors(locations)
    projects = create_projects(actors)
    create_peca_content(app, projects, locations)
    print('Seed completed in {}. Superadmin: {} / {}; other users: {}'.format(
        db_name, SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD, USER_PASSWORD))


if __name__ == '__main__':
    main()
