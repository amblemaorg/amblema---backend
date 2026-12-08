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

# Public web content (only seeded with --with-webcontent). The front E2E suite copies
# these three values, so change them together with e2e-playwright/tests/data.ts.
WEB_ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              'seed_assets', 'webcontent')
WEB_ABOUT_US_TEXT = (
    'AmbLeMa es una herramienta socio-educativa de prueba que une a padrinos, '
    'coordinadores y escuelas para mejorar el ambiente, la lectura y la matemática '
    'en las comunidades. Este texto es sintético y solo sirve para las pruebas.')
# Newest first, i.e. the order of the public blog listing.
WEB_POST_TITLES = [
    'Taller de lectura en la escuela QA',
    'Olimpíadas de matemática con Quill 2',
    'Jornada ambiental del lapso uno',
    'Bienvenida al año escolar de prueba',
]
WEB_QUILL2_POST_TITLE = WEB_POST_TITLES[1]

# Approved yearbook (only seeded with --with-yearbook). The front E2E suite copies the text
# constants, so change them together with e2e-playwright/tests/data.ts.
YEARBOOK_ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   'seed_assets', 'yearbook')
YEARBOOK_HISTORICAL_REVIEW = (
    'La U.E. Los Samanes de prueba se fundó hace décadas a la sombra de un samán centenario. '
    'Este texto es sintético y solo sirve para las pruebas.')
YEARBOOK_SPONSOR_CONTENT = 'Padrino de prueba: apoya la escuela con materiales de lectura.'
YEARBOOK_COORDINATOR_CONTENT = 'Coordinador de prueba: acompaña a la escuela durante el año.'
YEARBOOK_SCHOOL_CONTENT = 'Escuela de prueba: tres secciones que aprenden entre samanes.'
YEARBOOK_GROUP_PHOTO_CONTENT = 'Foto de grupo de prueba de toda la escuela.'
YEARBOOK_READING_ANALYSIS = 'Análisis de lectura del amblemario QA'
YEARBOOK_MATH_ANALYSIS = 'Análisis de matemática del amblemario QA'
YEARBOOK_LOGIC_ANALYSIS = 'Análisis de lógica del amblemario QA'
# Lapse 1 activities with yearbook content, keyed by the name the yearbook shows. Each one
# has a description and these images (files of seed_assets/yearbook). ``initialWorkshop``
# and ``olympics`` are standard activities (``olympics`` is the math olympics, the id the
# yearbook uses for it); the third one is the custom activity of create_custom_activity.
YEARBOOK_ACTIVITY_DESCRIPTIONS = {
    'Taller inicial': 'Descripción del taller inicial del amblemario QA.',
    'Olimpíada Recreativas de Matemática': 'Descripción de la olimpíada de matemática del amblemario QA.',
    'Huerto escolar': 'Descripción del huerto escolar del amblemario QA.',
}
YEARBOOK_ACTIVITY_IMAGES = {
    'Taller inicial': ['activity1'],
    'Olimpíada Recreativas de Matemática': ['activity2', 'activity3'],
    'Huerto escolar': ['activity4'],
}
# Lapse 1 diagnostics of the second section's students (same tuple layout as DIAGNOSTICS).
SECOND_SECTION_DIAGNOSTICS = [(35, 10, 6), (48, 16, 10), (55, 22, 12)]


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


def school_coordinate(index: int) -> Dict[str, Any]:
    """
    Fixed map position of a seeded school, near Barquisimeto, one per index.

    The backend stores ``[latitude, longitude]`` in the ``coordinates`` of the point
    (see ``MAPointField``), so the E2E map tests read back exactly these numbers.

    :param index: 1-based school index.
    :return: GeoJSON point with ``coordinates = [latitude, longitude]``.
    """
    return {'type': 'Point',
            'coordinates': [round(10.06 + index / 100, 4), round(-69.33 - index / 100, 4)]}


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
            name=name, companyRif='30000000{}'.format(index), companyType=str(index),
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
            addressCity=municipality.name, coordinate=school_coordinate(index))))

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
    # Same as Project.updateStep: queues the "Confirmación AmbLeMa" request.
    project.checkWaitingAmblemaConfirmation()
    if project.checkConfirm():
        project.phase = '2'
    project.save()


LEARNING_MODULES = [
    ('Método AmbLeMa', 'Conoce el método AmbLeMa',
     [('¿Qué significa AmbLeMa?', 'Ambiente, Lectura y Matemática', 'Arte y Música',
       'Ambiente y Lenguaje', 'Ninguna', 'optionA')]),
    ('Rol del coordinador', 'El coordinador en el PECA',
     [('¿Quién acompaña a la escuela durante el año?', 'El padrino', 'El coordinador',
       'El ministerio', 'Nadie', 'optionB')]),
    ('Planificación por lapsos', 'Planificar el año escolar',
     [('¿Cuántos lapsos tiene el año escolar?', 'Dos', 'Cuatro', 'Tres', 'Uno', 'optionC')]),
]


def create_learning_modules() -> List[Any]:
    """
    Create the training modules ("Temas del Pensum"), one quiz question each.
    No images, so the screens do not reference missing files.

    :return: The created modules, ordered by priority.
    """
    from app.models.learning_module_model import LearningModule, Quiz

    modules = []
    for priority, (name, title, quizzes) in enumerate(LEARNING_MODULES, 1):
        module = LearningModule(
            name=name, title=title, description='Módulo de formación QA: ' + title,
            secondaryTitle='Objetivos del módulo', secondaryDescription='Contenido de prueba.',
            objectives=['Comprender ' + name.lower()], duration=1800 * priority,
            priority=priority)
        for question, option_a, option_b, option_c, option_d, correct in quizzes:
            module.quizzes.append(Quiz(question=question, optionA=option_a, optionB=option_b,
                                       optionC=option_c, optionD=option_d,
                                       correctOption=correct))
        module.save()
        modules.append(module)
    print('Learning modules: {}'.format(len(modules)))
    return modules


def answer_module(coordinator: Any, module: Any, correct: bool) -> None:
    """
    Answer a module quiz through the real scoring logic
    (``CoordinatorUser.tryAnswerLearningModule``).

    :param coordinator: Coordinator with a curriculum.
    :param module: Learning module to answer.
    :param correct: Whether every answer is the correct option.
    """
    from app.models.coordinator_user_model import Answer

    answers = []
    for quiz in module.quizzes:
        option = quiz.correctOption if correct else (
            'optionD' if quiz.correctOption != 'optionD' else 'optionA')
        answers.append(Answer(quizId=quiz.id, option=option))
    coordinator.tryAnswerLearningModule(module, answers)


def create_training_progress(actors: Dict[str, List[Any]], modules: List[Any]) -> None:
    """
    Give the coordinators different training states:

    - coordinators 1 and 2 (PECA projects): every module approved at first attempt;
    - coordinator 3 (project in steps): one approved at the second attempt, one failed,
      one pending;
    - coordinator 4: no curriculum, no progress.

    :param actors: Documents returned by :func:`create_actors`.
    :param modules: Modules returned by :func:`create_learning_modules`.
    """
    from app.models.shared_embedded_documents import Link

    coordinators = actors['coordinators']
    for coordinator in coordinators[:3]:
        coordinator.reload()
        coordinator.curriculum = Link(name='curriculum.pdf', url='https://example.invalid/cv.pdf')
        coordinator.save()
    for coordinator in coordinators[:2]:
        for module in modules:
            answer_module(coordinator, module, correct=True)
    third = coordinators[2]
    answer_module(third, modules[0], correct=False)
    answer_module(third, modules[0], correct=True)
    answer_module(third, modules[1], correct=False)
    print('Training: 2 coordinators instructed, 1 in progress, 1 without curriculum')


def create_projects(actors: Dict[str, List[Any]]) -> Dict[str, Any]:
    """
    Create projects in different states of the workflow.

    - Two complete projects with every step approved and their PECA.
    - One complete project still in the steps phase.
    - One project with only a coordinator and one with only a school.

    :param actors: Documents returned by :func:`create_actors`.
    :return: Projects keyed by scenario (``with_peca`` is a list).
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

    in_steps = Project(coordinator=coordinators[2], sponsor=sponsors[2], school=schools[2])
    in_steps.save()
    coordinator_only = Project(coordinator=coordinators[3])
    coordinator_only.save()
    school_only = Project(school=schools[4])
    school_only.save()

    print('Projects: {} with PECA (phase={}), 1 in steps, 1 coordinator-only, 1 school-only'.format(
        len(with_peca), ','.join(p.phase for p in with_peca)))
    return {'with_peca': with_peca, 'in_steps': in_steps,
            'coordinator_only': coordinator_only, 'school_only': school_only}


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
        return self._check('POST', url, res)

    def put(self, url: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        PUT a JSON payload and fail loudly on any non-2xx response.

        :param url: API path.
        :param payload: JSON body.
        :return: Decoded JSON response.
        """
        res = self.client.put(url, data=json.dumps(payload), headers=self.headers,
                              content_type='application/json')
        return self._check('PUT', url, res)

    def patch(self, url: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        PATCH a JSON payload and fail loudly on any non-2xx response.

        :param url: API path.
        :param payload: JSON body.
        :return: Decoded JSON response.
        """
        res = self.client.patch(url, data=json.dumps(payload), headers=self.headers,
                                content_type='application/json')
        return self._check('PATCH', url, res)

    def post_multipart(self, url: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        POST a multipart form (file uploads) and fail loudly on any non-2xx response.

        :param url: API path.
        :param payload: Form fields; files as ``(BytesIO, filename)`` tuples.
        :return: Decoded JSON response.
        """
        res = self.client.post(url, data=payload, headers=self.headers,
                               content_type='multipart/form-data')
        return self._check('POST', url, res)

    def put_multipart(self, url: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        PUT a multipart form and fail loudly on any non-2xx response.

        :param url: API path.
        :param payload: Form fields.
        :return: Decoded JSON response.
        """
        res = self.client.put(url, data=payload, headers=self.headers,
                              content_type='multipart/form-data')
        return self._check('PUT', url, res)

    @staticmethod
    def _check(method: str, url: str, res: Any) -> Dict[str, Any]:
        """
        Abort the seed on any non-2xx response.

        :param method: HTTP method, for the error message.
        :param url: API path, for the error message.
        :param res: Flask test client response.
        :return: Decoded JSON response.
        """
        if res.status_code >= 300:
            sys.exit('{} {} -> {}: {}'.format(method, url, res.status_code, res.data[:500]))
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
        first_section_students = []
        first_section_id = None
        for s_index in range(n_sections):
            section = api.post('/pecaprojects/sections/{}'.format(peca_id), {
                'grade': str(s_index + 1), 'name': 'A', 'teacher': teacher_ids[s_index]})
            first_section_id = first_section_id or section['id']
            for first, last, gender in STUDENT_NAMES[:5 if p_index == 0 else 3]:
                card_id += 1
                student = api.post('/pecaprojects/students/{}/{}'.format(peca_id, section['id']), {
                    'firstName': first, 'lastName': last,
                    'birthdate': datetime(2016 - s_index, 3, 10).strftime('%Y-%m-%d %H:%M:%SZ'),
                    'gender': gender, 'cardId': str(card_id)})
                if section['id'] == first_section_id:
                    first_section_students.append(student['id'])
                students += 1
        enroll_olympics(api, peca_id, first_section_id, first_section_students)
        if p_index == 0:
            # Before the diagnostics: each one refreshes the pending yearbook request.
            request_yearbook(api, peca_id, str(project.coordinator.pk))
        record_diagnostics(api, peca_id, first_section_id, first_section_students)
        print('PECA {}: {} teachers, {} sections, {} students'.format(
            school.name, len(teacher_ids), n_sections, students))


# Lapse 1 diagnostics of the first section's students: (wordsPerMin, multiplicationsPerMin,
# operationsPerMin). Averages are not whole numbers (e.g. 137/3), so the reports show
# decimals in their locale format.
DIAGNOSTICS = [(40, 12, 7), (45, 15, 9), (52, 20, 11)]
DIAGNOSTIC_DATE = datetime(2026, 10, 15, 12, 0)


def record_diagnostics(api: 'ApiClient', peca_id: str, section_id: str,
                       student_ids: List[str],
                       results: Optional[List[Tuple[int, int, int]]] = None) -> None:
    """
    Record lapse 1 reading and math diagnostics for the first students of a section, so the
    diagnostics report and the yearbook have results.

    :param api: Authenticated API client.
    :param peca_id: PECA project id.
    :param section_id: Section of the students.
    :param student_ids: Student ids of that section, in creation order.
    :param results: ``(wordsPerMin, multiplicationsPerMin, operationsPerMin)`` per student;
        defaults to :data:`DIAGNOSTICS`.
    """
    from app.models.peca_project_model import PecaProject

    for student_id, (words, multiplications, operations) in zip(student_ids, results or DIAGNOSTICS):
        base = '/pecaprojects/diagnostics/{{}}/1/{}/{}/{}'.format(peca_id, section_id, student_id)
        api.post(base.format('reading'), {'wordsPerMin': words})
        api.post(base.format('math'), {'multiplicationsPerMin': multiplications,
                                       'operationsPerMin': operations})

    # The API stamps the diagnostics with utcnow(); pin them so the reports do not depend
    # on the time the seed ran.
    peca = PecaProject.objects(id=peca_id).first()
    section = peca.school.sections.filter(id=section_id).first()
    for student in section.students:
        if str(student.id) in student_ids:
            for field in ('readingDate', 'mathDate', 'logicDate'):
                if student.lapse1[field]:
                    student.lapse1[field] = DIAGNOSTIC_DATE
    peca.save()


def request_yearbook(api: 'ApiClient', peca_id: str, coordinator_id: str) -> None:
    """
    Send the PECA yearbook for approval with the three lapse 1 diagnostic analyses, so
    "Validar información" lists a yearbook request whose bar charts have data. Must run
    before :func:`record_diagnostics`: every diagnostic refreshes the pending request's
    ``diagnosticSummary``.

    :param api: Authenticated API client.
    :param peca_id: PECA project id.
    :param coordinator_id: Coordinator who sends the request.
    """
    api.post('/pecaprojects/yearbook/{}?userId={}'.format(peca_id, coordinator_id), {
        'lapse1': {
            'readingDiagnosticAnalysis': '<p>Análisis de lectura QA</p>',
            'mathDiagnosticAnalysis': '<p>Análisis de matemática QA</p>',
            'logicDiagnosticAnalysis': '<p>Análisis de lógica QA</p>',
            'activities': [],
        }})


def create_custom_activity(app: Any, project: Any) -> None:
    """
    Create a custom lapse 1 activity with a two-item checklist and tick one item in the
    given project's PECA, so the PECA report has an activity row (50 %). Approval type 2
    (checklist) computes the percent on save; type 3 would need a cron.

    :param app: Flask application.
    :param project: Project with an active PECA (the activity is added to every PECA).
    """
    api = ApiClient(app)
    activity = api.post_multipart('/pecasetting/activities/1', {
        'name': 'Huerto escolar', 'hasText': 'false', 'hasDate': 'false',
        'hasFile': 'false', 'hasVideo': 'false', 'hasUpload': 'false',
        'hasChecklist': 'true', 'approvalType': '2', 'status': '1', 'order': '10',
        'checklist': json.dumps([{'name': 'Preparar terreno'}, {'name': 'Sembrar'}])})
    checklist = [{'id': item['id'], 'name': item['name'], 'checked': index == 0}
                 for index, item in enumerate(activity['checklist'])]
    api.put_multipart('/pecaprojects/activities/{}/1/{}?userId={}'.format(
        project.schoolYears[-1].pecaId, activity['id'], project.coordinator.pk),
        {'checklist': json.dumps(checklist)})
    print('Custom activity: {} ({}/{} checked in {})'.format(
        activity['name'], 1, len(checklist), project.school.name))


# Olympics results of the first section's students, in enrollment order:
# (status, statusRegional, result). Status "3" = qualified; result "1/2/3" = gold/silver/bronze.
OLYMPICS_RESULTS = [('3', '1', '1'), ('3', '1', '2'), ('2', '2', None)]


def enroll_olympics(api: 'ApiClient', peca_id: str, section_id: str,
                    student_ids: List[str]) -> None:
    """
    Enroll the first students of a section in the math olympics (lapse 1) and the reading
    olympics (lapse 2), with medals, so the olympics report has data.

    :param api: Authenticated API client.
    :param peca_id: PECA project id.
    :param section_id: Section of the students.
    :param student_ids: Student ids of that section, in creation order.
    """
    for lapse, olympics_type in (('1', 'math'), ('2', 'reading')):
        base = '/pecaprojects/olympics/{}/{}'.format(peca_id, lapse)
        for student_id, (status, regional, result) in zip(student_ids, OLYMPICS_RESULTS):
            api.post('{}?type={}'.format(base, olympics_type),
                     {'section': section_id, 'student': student_id})
            api.put('{}/{}?type={}'.format(base, student_id, olympics_type),
                    {'status': status, 'statusRegional': regional, 'result': result})


def create_requests(app: Any, projects: Dict[str, Any], actors: Dict[str, List[Any]],
                    locations: List[Tuple[Any, Any]]) -> None:
    """
    Create pending requests for every "Solicitudes" screen of the backoffice.

    Only creation is done here: approving a request (status ``'2'``) creates users and
    sends registration e-mails, so approvals belong to the E2E flows.

    - Proyecto: public contact forms of a school, a sponsor and a coordinator.
    - Creación de usuario: find-school/sponsor/coordinator requests.
    - Validar información: step approvals with an uploaded PDF.
    - Confirmación AmbLeMa: created by :func:`approve_all_steps`.

    :param app: Flask application.
    :param projects: Projects returned by :func:`create_projects`.
    :param actors: Documents returned by :func:`create_actors`.
    :param locations: ``(state, municipality)`` pairs for the addresses.
    """
    import io

    from app.models.step_model import Step

    api = ApiClient(app)
    state, municipality = locations[0]
    address = {'addressState': str(state.pk), 'addressMunicipality': str(municipality.pk),
               'addressCity': municipality.name, 'address': 'Calle Solicitud 1'}
    school_fields = {
        'phone': '02515550001', 'schoolType': '1', 'principalFirstName': 'Marlene',
        'principalLastName': 'Mejía', 'principalEmail': qa_email('qa-solicitud-directora'),
        'principalPhone': '04145550001', 'nTeachers': 18, 'nAdministrativeStaff': 4,
        'nLaborStaff': 3, 'nStudents': 320, 'nGrades': 6, 'nSections': 12, 'schoolShift': '1'}
    sponsor_fields = {
        'rif': '400000001', 'companyType': '1', 'companyPhone': '02125550001',
        'contactFirstName': 'Laura', 'contactLastName': 'Contacto',
        'contactPhone': '04245550001'}
    coordinator_fields = {
        'cardType': '1', 'birthdate': '1992-05-10 00:00:00', 'gender': '2',
        'addressHome': 'Casa 7', 'phone': '04165550001', 'homePhone': '02515550002',
        'profession': 'Docente'}

    # Proyecto (public contact forms).
    request_coordinate = {'latitude': 10.1, 'longitude': -69.4}
    school_contact = dict(address, name='U.E. Contacto Escuela', code='QAC01',
                          coordinate=request_coordinate,
                          email=qa_email('qa-contacto-escuela'), hasSponsor=False,
                          **school_fields)
    api.post('/schoolscontacts', school_contact)
    sponsor_contact = dict(address, name='Comercial Contacto C.A.',
                           email=qa_email('qa-contacto-padrino'), hasSchool=False,
                           contactEmail=qa_email('qa-contacto-padrino-persona'),
                           **sponsor_fields)
    api.post('/sponsorscontacts', sponsor_contact)
    coordinator_contact = dict(address, firstName='Rosa', lastName='Contacto', cardId='25000001',
                               email=qa_email('qa-contacto-coordinador'), isReferred=False,
                               **coordinator_fields)
    api.post('/coordinatorscontacts', coordinator_contact)

    # Creación de usuario (find requests made from a project).
    coordinator_only = projects['coordinator_only']
    requester = str(coordinator_only.coordinator.pk)
    api.post('/requestsfindschool', dict(
        address, **school_fields, project=str(coordinator_only.pk), user=requester,
        name='U.E. Buscada por Coordinador', code='QAF01', email=qa_email('qa-busca-escuela'),
        coordinate=request_coordinate))
    api.post('/requestsfindsponsor', dict(
        address, **sponsor_fields, project=str(coordinator_only.pk), user=requester,
        name='Padrino Buscado C.A.', email=qa_email('qa-busca-padrino')))
    school_only = projects['school_only']
    api.post('/requestsfindcoordinator', dict(
        address, **coordinator_fields, project=str(school_only.pk), user=str(school_only.school.pk),
        firstName='Coordinador', lastName='Buscado', name='Coordinador Buscado',
        cardId='25000002', email=qa_email('qa-busca-coordinador')))

    # Validar información (steps that need an uploaded document).
    in_steps = projects['in_steps']
    for dev_name, user in (('coordinatorSendCurriculum', in_steps.coordinator),
                           ('sponsorAgreementSchool', in_steps.sponsor)):
        step = Step.objects(devName=dev_name, isDeleted=False).first()
        api.post_multipart('/requestsstepapproval', {
            'project': str(in_steps.pk), 'user': str(user.pk), 'stepId': str(step.pk),
            'stepUploadedFile': (io.BytesIO(b'%PDF-1.4 QA seed document'), dev_name + '.pdf')})

    print('Requests: 3 contact, 3 find, 2 step approvals (+ AmbLeMa confirmations)')


def data_uri(directory: str, name: str) -> str:
    """
    Read a PNG asset as a data URI, the same format the backoffice and the front send when
    an image is uploaded.

    :param directory: Folder that holds the asset.
    :param name: File name without extension.
    :return: ``data:image/png;base64,...`` string.
    """
    import base64

    with open(os.path.join(directory, name + '.png'), 'rb') as image_file:
        return 'data:image/png;base64,' + base64.b64encode(image_file.read()).decode('ascii')


def web_image(name: str) -> str:
    """
    Read a generated PNG from ``scripts/seed_assets/webcontent`` as a data URI.

    :param name: File name without extension (``green``, ``blue``, ``orange``, ``purple``).
    :return: ``data:image/png;base64,...`` string.
    """
    return data_uri(WEB_ASSETS_DIR, name)


def yearbook_image(name: str) -> str:
    """
    Read a generated PNG from ``scripts/seed_assets/yearbook`` as a data URI.

    :param name: File name without extension (``historical``, ``section1``, ``activity1``...).
    :return: ``data:image/png;base64,...`` string.
    """
    return data_uri(YEARBOOK_ASSETS_DIR, name)


def store_sponsor_logo(name: str, file_name: str) -> str:
    """
    Copy a generated PNG into the web content image folder and return its stored path.
    ``SponsorSchema.image`` has no ``folder`` metadata, so a data URI cannot be uploaded
    through it (``KeyError: 'folder'``); the page accepts an already stored path.

    :param name: Asset file name without extension.
    :param file_name: Target file name (with extension) inside ``resources/images/webcontent``.
    :return: Path stored in the sponsor, as the upload helper would return it.
    """
    import shutil

    from resources.images import path_images

    folder = os.path.join(path_images, 'webcontent')
    os.makedirs(folder, exist_ok=True)
    shutil.copyfile(os.path.join(WEB_ASSETS_DIR, name + '.png'), os.path.join(folder, file_name))
    return '/resources/images/webcontent/' + file_name


def web_testimonials(prefix: str, images: List[str]) -> List[Dict[str, Any]]:
    """
    Build two synthetic testimonials.

    :param prefix: Label inserted in the description to tell the pages apart.
    :param images: Image names (see :func:`web_image`), one per testimonial.
    :return: Testimonial payloads (description under 197 characters).
    """
    people = [('Marta', 'Ejemplo', 'Docente'), ('Carlos', 'Muestra', 'Directivo')]
    return [{'firstName': first, 'lastName': last, 'function': function,
             'image': web_image(image),
             'description': 'Testimonio de prueba de {} número {}: la herramienta ayuda '
                            'a la comunidad escolar.'.format(prefix, number)}
            for number, ((first, last, function), image) in enumerate(zip(people, images), 1)]


QUILL2_POST_HTML = (
    '<p>Resumen de las <strong>olimpíadas</strong> de <em>matemática</em> de la escuela de prueba.</p>'
    '<ol><li data-list="bullet"><span class="ql-ui" contenteditable="false"></span>Primera estación de juegos</li>'
    '<li data-list="bullet"><span class="ql-ui" contenteditable="false"></span>Segunda estación de cálculo</li></ol>'
    '<ol><li data-list="ordered"><span class="ql-ui" contenteditable="false"></span>Inscripción de los grupos</li>'
    '<li data-list="ordered"><span class="ql-ui" contenteditable="false"></span>Entrega de medallas</li></ol>'
    '<p>Más información en <a href="https://example.invalid/olimpiadas" target="_blank">la página del evento</a>.</p>')


def create_web_content(app: Any, projects: Dict[str, Any]) -> None:
    """
    Seed the public web content (home, about us, sponsors, coordinators, blog hero and
    posts) through the same endpoints the backoffice uses, and check that the public
    school pages have data. Images are uploaded as data URIs; their file names are made
    deterministic so two seed runs produce identical documents.

    :param app: Flask application.
    :param projects: Projects returned by :func:`create_projects`.
    """
    import hashlib
    from unittest import mock

    from app.helpers import web_hero_defaults
    from app.helpers.handler_images import upload_image
    from app.helpers.web_hero_defaults import (
        COORDINATOR_DESCRIPTION, COORDINATOR_TITLE, SPONSOR_DESCRIPTION, SPONSOR_TITLE)

    api = ApiClient(app)
    original_upload = upload_image

    def deterministic_upload(image_base64: str, folder: str, *args: Any, **kwargs: Any) -> str:
        """
        Upload through the real helper but name the file after a hash of its content, so the
        stored path does not depend on the order marshmallow loads the fields in.

        :param image_base64: Data URI of the image.
        :param folder: Folder inside ``resources/images``.
        """
        digest = hashlib.sha1(image_base64.encode('ascii')).hexdigest()[:12]
        with mock.patch('app.helpers.handler_images.ObjectId', lambda: 'qa-web-' + digest):
            return original_upload(image_base64, folder, *args, **kwargs)

    def slide(image: str, description: str) -> Dict[str, str]:
        return {'image': web_image(image), 'description': description}

    pillars = {
        'environmentText': 'Ambiente: cuidamos los espacios de la escuela y aprendemos a '
                           'conservar el agua y la biodiversidad de nuestra comunidad.',
        'readingText': 'Lectura: fomentamos la comprensión lectora con círculos de lectura, '
                       'bibliotecas de aula y olimpíadas de lengua.',
        'mathText': 'Matemática: practicamos el cálculo y la lógica con juegos y '
                    'olimpíadas recreativas para todos los grados.',
        'aulaActivaText': 'Aula Activa AmbLeMa: un espacio donde niños y docentes aprenden '
                          'haciendo, con materiales sencillos y mucha participación.',
    }
    home = dict(pillars, slider=[slide('green', 'Escuelas que crecen juntas'),
                                 slide('blue', 'Aprender con ambiente')],
                aboutUsText=WEB_ABOUT_US_TEXT,
                testimonials=web_testimonials('la portada', ['orange', 'purple']))
    about = dict(pillars, slider=[slide('purple', 'Quiénes somos'), slide('orange', 'Nuestro método')],
                 aboutUsText=WEB_ABOUT_US_TEXT,
                 aulaActivaGallery=[slide('green', 'Aula Activa uno'),
                                    slide('blue', 'Aula Activa dos')],
                 awards=[{'title': 'Premio Escuela Verde de prueba', 'image': web_image('green'),
                          'image2': web_image('blue'), 'image3': web_image('orange'),
                          'description': 'Reconocimiento sintético a la labor de las escuelas '
                                         'que aplican el método en su comunidad.',
                          'description2': 'Segunda descripción del premio de prueba.'},
                         {'title': 'Premio Lectura Viva de prueba', 'image': web_image('purple'),
                          'image2': web_image('orange'), 'image3': web_image('green'),
                          'description': 'Reconocimiento sintético a los círculos de lectura '
                                         'de las escuelas participantes.'}])
    steps = ['Primer paso de prueba: conocer el método y firmar el acuerdo.',
             'Segundo paso de prueba: acompañar a la escuela durante el año escolar.',
             'Tercer paso de prueba: revisar los resultados con la comunidad.']
    sponsor = {
        'backgroundImage': web_image('blue'), 'title': SPONSOR_TITLE,
        'description': SPONSOR_DESCRIPTION, 'steps': steps,
        'testimonials': web_testimonials('un padrino', ['green', 'blue']),
        'sponsors': [{'id': 'qa-sponsor-{}'.format(n), 'name': 'Padrino de prueba {}'.format(n),
                      'image': store_sponsor_logo(img, 'qa-sponsor-{}.png'.format(n)),
                      'webSite': 'https://example.invalid/padrino-{}'.format(n),
                      'position': n}
                     for n, img in enumerate(['orange', 'purple', 'green', 'blue'], 1)]}
    coordinator = {
        'backgroundImage': web_image('orange'), 'title': COORDINATOR_TITLE,
        'description': COORDINATOR_DESCRIPTION, 'steps': steps,
        'testimonials': web_testimonials('un coordinador', ['purple', 'orange'])}

    with mock.patch('app.helpers.ma_schema_fields.upload_image', deterministic_upload):
        for page, payload in (('homePage', home), ('aboutUsPage', about),
                              ('sponsorPage', sponsor), ('coordinatorPage', coordinator)):
            api.post('/webcontent?page=' + page, {page: payload})
        # Blog hero: the texts the application defaults to, plus its background image.
        api.post('/webcontent?page=blogPage', {'blogPage': {
            'backgroundImage': web_image('green'), 'title': web_hero_defaults.BLOG_TITLE,
            'description': web_hero_defaults.BLOG_DESCRIPTION}})

        # Oldest post first: the listing sorts by -createdAt and freeze_timestamps spaces
        # the posts one day apart in creation order.
        bodies = {WEB_QUILL2_POST_TITLE: QUILL2_POST_HTML}
        for number, title in enumerate(reversed(WEB_POST_TITLES), 1):
            api.post('/webcontent/posts', {
                'title': title, 'tag': str((number - 1) % 4 + 1), 'status': '1',
                'image': web_image(['green', 'blue', 'orange', 'purple'][number - 1]),
                'image2': web_image(['purple', 'orange', 'blue', 'green'][number - 1]),
                'text': bodies.get(title, '<p>Texto de prueba de la entrada número {}. '
                                          'Contenido sintético para las capturas.</p>'.format(number))})

    # The home counters (schools, sponsors, coordinators...) are normally refreshed by the
    # nightly job; call its helper directly (never the /cron endpoints) so they are not 0.
    from app.helpers.utilities_helpers import refresh_home_statistics
    refresh_home_statistics()

    api_check = ApiClient(app)
    for page in ('homePage', 'aboutUsPage', 'sponsorPage', 'coordinatorPage'):
        res = api_check.client.get('/webcontent?page=' + page)
        if res.status_code != 200:
            sys.exit('GET /webcontent?page={} -> {}'.format(page, res.status_code))
    listing = api_check.client.get('/schoolspage').get_json()
    if not listing['records']:
        sys.exit('GET /schoolspage returned no schools: the public map would be empty.')
    school = listing['records'][0]
    detail = api_check.client.get('/schoolspage/' + school['slug'])
    if detail.status_code != 200:
        sys.exit('GET /schoolspage/{} -> {}'.format(school['slug'], detail.status_code))
    print('Web content: 4 pages, blog hero, {} posts; public school {} ({} listed)'.format(
        len(WEB_POST_TITLES), school['slug'], len(listing['records'])))


def approve_yearbook_request(api: 'ApiClient', request_id: str) -> None:
    """
    Approve a yearbook request as the superadmin, with the same call as "Validar información"
    in the backoffice. The model hook copies the data into the PECA yearbook.

    :param api: Authenticated API client (superadmin).
    :param request_id: Id of the ``RequestContentApproval`` of type ``"7"``.
    """
    api.put('/requestscontentapproval/{}'.format(request_id), {'status': '2'})


def create_yearbook(app: Any, project: Any) -> None:
    """
    Complete the pending yearbook request of a project (the one :func:`request_yearbook`
    created) with images and texts, approve it, enable the yearbook download and record
    diagnostics for the second section, so the yearbook and its PDF have more than one
    section with tables. Everything goes through the API.

    :param app: Flask application.
    :param project: Project with an active PECA and a pending yearbook request.
    """
    from app.models.peca_project_model import PecaProject
    from app.models.request_content_approval_model import RequestContentApproval

    api = ApiClient(app)
    peca_id = str(project.schoolYears[-1].pecaId)
    peca = PecaProject.objects(id=peca_id).first()
    pending = RequestContentApproval.objects(
        project__id=peca.project.id, type='7', status='1', isDeleted=False).first()
    if not pending:
        sys.exit('No pending yearbook request for PECA {}'.format(peca_id))

    sections = sorted(peca.school.sections.filter(isDeleted=False),
                      key=lambda section: (section.grade, section.name))
    custom = [activity for activity in peca.lapse1.activities
              if activity.name == 'Huerto escolar']
    if not custom:
        sys.exit('Custom activity "Huerto escolar" not found in lapse 1')
    activity_ids = {'Taller inicial': 'initialWorkshop',
                    'Olimpíada Recreativas de Matemática': 'olympics',
                    'Huerto escolar': str(custom[0].id)}

    def entity(name: str, image: str, content: str) -> Dict[str, Any]:
        """
        Build a yearbook entity (historical review, sponsor, school or coordinator).

        :param name: Entity title.
        :param image: Asset name in ``seed_assets/yearbook``.
        :param content: Entity text.
        :return: Payload fragment.
        """
        return {'name': name, 'image': yearbook_image(image), 'content': content}

    api.post('/pecaprojects/yearbook/{}?userId={}'.format(peca_id, project.coordinator.pk), {
        'requestId': str(pending.id),
        'historicalReview': entity('Reseña histórica', 'historical',
                                   YEARBOOK_HISTORICAL_REVIEW),
        'sponsor': entity('Padrino', 'sponsor', YEARBOOK_SPONSOR_CONTENT),
        'school': entity('Escuela', 'school', YEARBOOK_SCHOOL_CONTENT),
        'coordinator': entity('Coordinador', 'coordinator', YEARBOOK_COORDINATOR_CONTENT),
        'groupPhoto': {'name': 'Foto de grupo', 'image': yearbook_image('group'),
                       'content': YEARBOOK_GROUP_PHOTO_CONTENT, 'groupedSections': []},
        'sections': [{'id': str(section.id), 'image': yearbook_image('section{}'.format(index))}
                     for index, section in enumerate(sections, 1)],
        'lapse1': {
            'readingDiagnosticAnalysis': '<p>{}</p>'.format(YEARBOOK_READING_ANALYSIS),
            'mathDiagnosticAnalysis': '<p>{}</p>'.format(YEARBOOK_MATH_ANALYSIS),
            'logicDiagnosticAnalysis': '<p>{}</p>'.format(YEARBOOK_LOGIC_ANALYSIS),
            'activities': [
                {'id': activity_ids[name], 'name': name, 'description': description,
                 'images': [yearbook_image(image) for image in YEARBOOK_ACTIVITY_IMAGES[name]]}
                for name, description in YEARBOOK_ACTIVITY_DESCRIPTIONS.items()],
        },
        # The front reads lapse 2 and 3 of the approved request without a guard: without
        # them the yearbook page of the PECA never renders.
        'lapse2': {'activities': []},
        'lapse3': {'activities': []},
        })
    approve_yearbook_request(api, str(pending.id))
    api.patch('/pecaprojects/{}/yearbook-download'.format(peca_id),
              {'yearbookDownloadEnabled': True})

    second_section = sections[1]
    record_diagnostics(api, peca_id, str(second_section.id),
                       [str(student.id) for student in second_section.students][:3],
                       SECOND_SECTION_DIAGNOSTICS)

    detail = api.client.get('/pecaprojects/{}'.format(peca_id), headers=api.headers).get_json()
    history = detail['yearbook']['approvalHistory']
    if detail['yearbook']['isInApproval'] or not history or history[-1]['status'] != '2':
        sys.exit('The seeded yearbook was not approved: {}'.format(detail['yearbook']))
    print('Yearbook: approved with images ({}), download enabled, diagnostics in section 2'
          .format(project.school.name))


def approve_pending_yearbooks(app: Any) -> int:
    """
    Approve every pending yearbook request (type ``"7"``, status ``"1"``) as the superadmin.
    Used by the front E2E suite instead of starting the backoffice.

    :param app: Flask application.
    :return: Number of requests approved.
    """
    from app.models.request_content_approval_model import RequestContentApproval

    api = ApiClient(app)
    pending = RequestContentApproval.objects(type='7', status='1', isDeleted=False)
    request_ids = [str(request.id) for request in pending]
    for request_id in request_ids:
        approve_yearbook_request(api, request_id)
    return len(request_ids)


def clean_upload_folders(db_name: str) -> None:
    """
    Delete the upload folders of the school years in the QA database, so uploads made by the
    E2E suites do not pile up between runs. The development database shares
    ``resources/``, so only the folders named after a school year id of ``db_name`` go.

    :param db_name: QA database name; must end with ``_qa``.
    """
    import re
    import shutil

    from mongoengine.connection import get_connection

    from resources.files import files_path
    from resources.images import path_images

    if not db_name.endswith(QA_DB_SUFFIX):
        sys.exit('Refusing to touch "{}".'.format(db_name))
    removed = 0
    for document in get_connection()[db_name]['school_years'].find({}, {'_id': 1}):
        school_year_id = str(document['_id'])
        if not re.fullmatch(r'[0-9a-f]{24}', school_year_id):
            continue
        for root in (path_images, files_path):
            folder = os.path.join(root, 'school_years', school_year_id)
            if os.path.isdir(folder):
                shutil.rmtree(folder)
                removed += 1
    print('Removed {} upload folder(s) of the {} school years'.format(removed, db_name))


def freeze_timestamps(db_name: str) -> None:
    """
    Replace every ``createdAt``/``updatedAt`` with fixed dates so screenshots are
    reproducible between seed runs (creation order is kept, one minute apart).

    :param db_name: QA database name; must end with ``_qa``.
    """
    from datetime import timedelta

    from mongoengine.connection import get_connection

    if not db_name.endswith(QA_DB_SUFFIX):
        sys.exit('Refusing to touch "{}".'.format(db_name))
    database = get_connection()[db_name]
    base = datetime(2026, 10, 1, 9, 0, 0)
    for name in database.list_collection_names():
        collection = database[name]
        stamped = collection.find({'createdAt': {'$exists': True}}, {'_id': 1}).sort('_id', 1)
        for index, document in enumerate(stamped):
            # Blog posts are spaced one day apart so the public listing shows distinct dates.
            step = timedelta(days=1) if name == 'posts' else timedelta(minutes=1)
            moment = base + step * index
            collection.update_one({'_id': document['_id']},
                                  {'$set': {'createdAt': moment, 'updatedAt': moment}})
    # Nested dates shown by the backoffice (quiz attempts of the coordinators).
    database['users'].update_many(
        {'learning.attempts.0': {'$exists': True}},
        {'$set': {'learning.$[].attempts.$[].createdAt': base}})


ACTIVE_LAPSE_ACTIVITIES = {
    '1': ['initialWorkshop', 'lapsePlanning', 'annualConvention', 'ambleCoins', 'mathOlympic'],
    '2': ['lapsePlanning', 'ambleCoins', 'readingolympics', 'specialLapseActivity'],
    '3': ['lapsePlanning', 'annualPreparation', 'mathOlympic'],
}


def enable_lapse_activities(app: Any) -> None:
    """
    Activate a subset of the standard PECA activities per lapse through the same call
    as the backoffice toggle (``POST /pecasetting/activities``). Only active activities
    appear in the "Ajustes del PECA > Lapso N" menu.

    :param app: Flask application.
    """
    api = ApiClient(app)
    for lapse, dev_names in sorted(ACTIVE_LAPSE_ACTIVITIES.items()):
        for order, dev_name in enumerate(dev_names, 1):
            api.post('/pecasetting/activities', {
                'id': dev_name, 'lapse': lapse, 'isStandard': True, 'status': '1',
                'order': order})
    print('Lapse activities enabled: {}'.format(
        ', '.join('{}={}'.format(k, len(v)) for k, v in sorted(ACTIVE_LAPSE_ACTIVITIES.items()))))


def init_lazy_singletons(app: Any) -> None:
    """
    Trigger the singleton documents the API creates on its first GET, through the same
    endpoints the backoffice calls, so a read-only E2E run leaves amblema_qa untouched
    (document counts before == after). Currently: the olympics history.

    :param app: Flask application.
    """
    api = ApiClient(app)
    res = api.client.get('/pecasetting/olympicshistory', headers=api.headers)
    if res.status_code >= 300:
        sys.exit('GET /pecasetting/olympicshistory -> {}'.format(res.status_code))


def main(argv: Optional[List[str]] = None) -> None:
    """
    Entry point.

    :param argv: Command line arguments (defaults to ``sys.argv``).
    """
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--reset', action='store_true',
                        help='drop amblema_qa before seeding (recommended)')
    parser.add_argument('--with-webcontent', action='store_true',
                        help='also seed the public web content (home, about us, sponsors, '
                             'coordinators, blog posts) for the front E2E suite')
    parser.add_argument('--with-yearbook', action='store_true',
                        help='also complete and approve the yearbook of the first PECA, with '
                             'images, and enable its download (requires --reset)')
    parser.add_argument('--approve-yearbook', action='store_true',
                        help='approve every pending yearbook request of an already seeded '
                             'database and exit (incompatible with --reset)')
    args = parser.parse_args(argv)
    if args.with_yearbook and not args.reset:
        parser.error('--with-yearbook requires --reset')
    if args.approve_yearbook and (args.reset or args.with_yearbook or args.with_webcontent):
        parser.error('--approve-yearbook cannot be combined with other seed options')

    app = create_app(config_instance=os.getenv('INSTANCE', 'development'))
    app.app_context().push()
    db_name = assert_qa_database(app)

    if args.approve_yearbook:
        print('Approved {} yearbook request(s) in {}'.format(
            approve_pending_yearbooks(app), db_name))
        return

    if args.reset:
        clean_upload_folders(db_name)
        reset_database(db_name)

    from app.models.user_model import User
    if User.objects(email=qa_email('qa-admin')).first():
        sys.exit('Seed data already present in {}. Use --reset to rebuild it.'.format(db_name))

    bootstrap()
    enable_lapse_activities(app)
    locations = get_locations()
    actors = create_actors(locations)
    modules = create_learning_modules()
    projects = create_projects(actors)
    create_training_progress(actors, modules)
    create_peca_content(app, projects['with_peca'], locations)
    create_custom_activity(app, projects['with_peca'][0])
    if args.with_yearbook:
        create_yearbook(app, projects['with_peca'][0])
    create_requests(app, projects, actors, locations)
    if args.with_webcontent:
        create_web_content(app, projects)
    init_lazy_singletons(app)
    freeze_timestamps(db_name)
    print('Seed completed in {}. Superadmin: {} / {}; other users: {}'.format(
        db_name, SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD, USER_PASSWORD))


if __name__ == '__main__':
    main()
