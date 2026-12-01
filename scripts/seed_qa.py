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
                       student_ids: List[str]) -> None:
    """
    Record lapse 1 reading and math diagnostics for the first students of a section, so the
    diagnostics report and the yearbook have results.

    :param api: Authenticated API client.
    :param peca_id: PECA project id.
    :param section_id: Section of the students.
    :param student_ids: Student ids of that section, in creation order.
    """
    from app.models.peca_project_model import PecaProject

    for student_id, (words, multiplications, operations) in zip(student_ids, DIAGNOSTICS):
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
            moment = base + timedelta(minutes=index)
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
    enable_lapse_activities(app)
    locations = get_locations()
    actors = create_actors(locations)
    modules = create_learning_modules()
    projects = create_projects(actors)
    create_training_progress(actors, modules)
    create_peca_content(app, projects['with_peca'], locations)
    create_custom_activity(app, projects['with_peca'][0])
    create_requests(app, projects, actors, locations)
    init_lazy_singletons(app)
    freeze_timestamps(db_name)
    print('Seed completed in {}. Superadmin: {} / {}; other users: {}'.format(
        db_name, SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD, USER_PASSWORD))


if __name__ == '__main__':
    main()
