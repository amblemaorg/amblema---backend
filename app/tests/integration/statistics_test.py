# app/tests/integration/statistics_test.py


import unittest
from app.tests.base import drop_testing_database
import json
from datetime import datetime

from app import create_app, db

from app.models.school_year_model import SchoolYear
from app.models.coordinator_user_model import CoordinatorUser
from app.models.school_user_model import SchoolUser
from app.models.sponsor_user_model import SponsorUser
from app.models.project_model import Project
from app.models.peca_project_model import PecaProject
from app.models.role_model import Role
from app.models.state_model import State, Municipality
from app.helpers.handler_seeds import create_standard_roles
from app.models.teacher_model import Teacher


class StatisticsTest(unittest.TestCase):
    def setUp(self):
        """Define test variables and initialize app."""
        self.app = create_app(config_instance="testing")
        self.app.app_context().push()
        from app import db
        self.db = db
        self.client = self.app.test_client

        self.schoolYear = SchoolYear(
            name="Test",
            startDate="2020-02-14",
            endDate="2020-09-14")
        self.schoolYear.initFirstPecaSetting()
        self.schoolYear.save()

        create_standard_roles()

        self.state = State(
            name="Lara"
        )
        self.state.save()

        self.municipality = Municipality(
            state=self.state,
            name="Iribarren"
        )
        self.municipality.save()

    def test_user_counts(self):

        self.coordinator = CoordinatorUser(
            firstName="Test",
            lastName="Test",
            cardType="1",
            cardId="20922842",
            birthdate=datetime.utcnow(),
            gender="1",
            homePhone="02343432323",
            addressHome="House 34A",
            email="testemail@test.com",
            password="12345678",
            userType="2",
            phone="02322322323",
            role=Role.objects(devName="coordinator").first(),
            addressState=self.state,
            addressMunicipality=self.municipality,
            isReferred=False
        )
        self.coordinator.save()

        self.sponsor = SponsorUser(
            name="Test",
            companyRif="303993833",
            companyType="2",
            companyPhone="02343432323",
            contactFirstName="Danel",
            contactLastName="Ortega",
            contactPhone="04244664646",
            addressHome="House 34A",
            email="testemail@test.com",
            password="12345678",
            userType="3",
            role=Role.objects(devName="sponsor").first(),
            addressState=self.state,
            addressMunicipality=self.municipality
        )
        self.sponsor.save()

        self.school = SchoolUser(
            name="School",
            code="0002",
            phone="02343432323",
            schoolType="1",
            principalFirstName="Danel",
            principalLastName="Ortega",
            principalEmail="testemail@test.com",
            principalPhone="04244664646",
            nTeachers=20,
            nAdministrativeStaff=20,
            nLaborStaff=20,
            nStudents=20,
            nGrades=20,
            nSections=20,
            schoolShift="1",
            email="someschoolemail@test.com",
            password="12345678",
            userType="3",
            role=Role.objects(devName="school").first(),
            addressState=self.state,
            addressMunicipality=self.municipality,
            teachers=[
                Teacher(
                        firstName="Arelis",
                        lastName="Crespo",
                        cardType="1",
                        cardId="20928888",
                        gender="1",
                        email="arelis@test.com",
                        phone="04122222233",
                        addressState=str(self.state.pk),
                        addressMunicipality=str(self.municipality.pk),
                        address="19th street",
                        addressCity="Barquisimeto",
                        status="1"
                ),
                Teacher(
                    firstName="Yurancy",
                    lastName="Gonzalez",
                    cardType="1",
                    cardId="20928889",
                    gender="1",
                    email="yugonz@test.com",
                    phone="04122222233",
                    addressState=str(self.state.pk),
                    addressMunicipality=str(self.municipality.pk),
                    address="19th street",
                    addressCity="Barquisimeto",
                    status="1"
                )
            ]
        )
        self.school.save()

        # create project
        self.project = Project(
            coordinator=self.coordinator,
            sponsor=self.sponsor,
            school=self.school
        )
        self.project.save()

        # create peca project
        self.pecaProject = PecaProject(
            schoolYear=self.schoolYear,
            schoolYearName=self.schoolYear.name,
            project={
                "id": str(self.project.id),
                "code": str(self.project.code),
                "coordinator": {
                    "id": str(self.project.coordinator.id),
                    "name": self.project.coordinator.firstName + " " + self.project.coordinator.lastName
                },
                "sponsor": {
                    "id": str(self.project.sponsor.id),
                    "name": self.project.sponsor.name
                },
                "school": {
                    "id": str(self.project.school.id),
                    "name": self.project.school.name
                }
            },
            school={
                "name": self.school.name,
                "code": self.school.code,
                "addressState": str(self.state.id),
                "addressMunicipality": str(self.municipality.id),
                "principalFirstName": self.school.principalFirstName,
                "principalLastName": self.school.principalLastName,
                "principalEmail": self.school.principalEmail,
                "principalPhone": self.school.principalPhone,
                "nTeachers": self.school.nTeachers,
                "nGrades": self.school.nGrades,
                "nStudents": self.school.nStudents,
                "nAdministrativeStaff": self.school.nAdministrativeStaff,
                "nLaborStaff": self.school.nLaborStaff
            }

        )
        self.pecaProject.save()

        res = self.client().get(
            '/statistics/usersummary')
        self.assertEqual(res.status_code, 200)

        result = json.loads(res.data.decode('utf8').replace("'", '"'))
        self.assertEqual(1,
                         result['schools'])
        self.assertEqual(1,
                         result['coordinators'])
        self.assertEqual(1,
                         result['sponsors'])
        self.assertEqual(2,
                         result['teachers'])

    def test_user_report(self):

        self.coordinatorInstructed = CoordinatorUser(
            firstName="Test",
            lastName="Test",
            cardType="1",
            cardId="20922842",
            birthdate=datetime.utcnow(),
            gender="1",
            homePhone="02343432323",
            addressHome="House 34A",
            email="testemail@test.com",
            password="12345678",
            userType="2",
            phone="02322322323",
            role=Role.objects(devName="coordinator").first(),
            addressState=self.state,
            addressMunicipality=self.municipality,
            instructed=True,
            isReferred=False
        )
        self.coordinatorInstructed.save()

        self.coordinatorInactive = CoordinatorUser(
            firstName="Test",
            lastName="Test",
            cardType="1",
            cardId="20922842",
            birthdate=datetime.utcnow(),
            gender="1",
            homePhone="02343432323",
            addressHome="House 34A",
            email="testemail@test.com",
            password="12345678",
            userType="2",
            phone="02322322323",
            role=Role.objects(devName="coordinator").first(),
            addressState=self.state,
            addressMunicipality=self.municipality,
            status="2",
            isReferred=False
        )
        self.coordinatorInactive.save()

        self.sponsor = SponsorUser(
            name="Test",
            companyRif="303993833",
            companyType="2",
            companyPhone="02343432323",
            contactFirstName="Danel",
            contactLastName="Ortega",
            contactPhone="04244664646",
            addressHome="House 34A",
            email="testemail@test.com",
            password="12345678",
            userType="3",
            role=Role.objects(devName="sponsor").first(),
            addressState=self.state,
            addressMunicipality=self.municipality
        )
        self.sponsor.save()

        self.school = SchoolUser(
            name="School",
            code="0002",
            phone="02343432323",
            schoolType="1",
            principalFirstName="Danel",
            principalLastName="Ortega",
            principalEmail="testemail@test.com",
            principalPhone="04244664646",
            nTeachers=20,
            nAdministrativeStaff=20,
            nLaborStaff=20,
            nStudents=20,
            nGrades=20,
            nSections=20,
            schoolShift="1",
            email="someschoolemail@test.com",
            password="12345678",
            userType="3",
            role=Role.objects(devName="school").first(),
            addressState=self.state,
            addressMunicipality=self.municipality,
            teachers=[
                Teacher(
                    firstName="Arelis",
                    lastName="Crespo",
                    cardType="1",
                    cardId="20928888",
                    gender="1",
                    email="arelis@test.com",
                    phone="04122222233",
                    addressState=str(self.state.pk),
                    addressMunicipality=str(self.municipality.pk),
                    address="19th street",
                    addressCity="Barquisimeto",
                    status="1"
                ),
                Teacher(
                    firstName="Yurancy",
                    lastName="Gonzalez",
                    cardType="1",
                    cardId="20928889",
                    gender="1",
                    email="yugonz@test.com",
                    phone="04122222233",
                    addressState=str(self.state.pk),
                    addressMunicipality=str(self.municipality.pk),
                    address="19th street",
                    addressCity="Barquisimeto",
                    status="2"
                )
            ]
        )
        self.school.save()

        # create project
        self.project = Project(
            coordinator=self.coordinatorInstructed,
            sponsor=self.sponsor,
            school=self.school
        )
        self.project.save()

        # create peca project
        self.pecaProject = PecaProject(
            schoolYear=self.schoolYear,
            schoolYearName=self.schoolYear.name,
            project={
                "id": str(self.project.id),
                "code": str(self.project.code),
                "coordinator": {
                    "id": str(self.project.coordinator.id),
                    "name": self.project.coordinator.firstName + " " + self.project.coordinator.lastName
                },
                "sponsor": {
                    "id": str(self.project.sponsor.id),
                    "name": self.project.sponsor.name
                },
                "school": {
                    "id": str(self.project.school.id),
                    "name": self.project.school.name
                }
            },
            school={
                "name": self.school.name,
                "code": self.school.code,
                "addressState": str(self.state.id),
                "addressMunicipality": str(self.municipality.id),
                "principalFirstName": self.school.principalFirstName,
                "principalLastName": self.school.principalLastName,
                "principalEmail": self.school.principalEmail,
                "principalPhone": self.school.principalPhone,
                "nTeachers": self.school.nTeachers,
                "nGrades": self.school.nGrades,
                "nStudents": self.school.nStudents,
                "nAdministrativeStaff": self.school.nAdministrativeStaff,
                "nLaborStaff": self.school.nLaborStaff
            }

        )
        self.pecaProject.save()

        # sponsor
        res = self.client().get(
            '/statistics/usersreport/0')
        self.assertEqual(res.status_code, 200)

        result = json.loads(res.data.decode('utf8').replace("'", '"'))
        self.assertEqual(1,
                         len(result['users']))
        # coordinator
        res = self.client().get(
            '/statistics/usersreport/1?status=1')
        self.assertEqual(res.status_code, 200)

        result = json.loads(res.data.decode('utf8').replace("'", '"'))
        self.assertEqual(1,
                         len(result['users']))
        res = self.client().get(
            '/statistics/usersreport/1?instructed=1')
        self.assertEqual(res.status_code, 200)

        result = json.loads(res.data.decode('utf8').replace("'", '"'))
        self.assertEqual(1,
                         len(result['users']))

        res = self.client().get(
            '/statistics/usersreport/1?status=2?instructed=false')
        self.assertEqual(res.status_code, 200)

        result = json.loads(res.data.decode('utf8').replace("'", '"'))
        self.assertEqual(0,
                         len(result['users']))

        # teachers

        # enable annual preparation for lapse1
        requestData = dict(
            step1Description="Some 1 description",
            step2Description="Some 2 description",
            step3Description="Some 3 description",
            step4Description="Some 4 description"
        )
        res = self.client().post(
            '/pecasetting/annualpreparation/1',
            data=requestData,
            content_type='multipart/form-data')
        self.assertEqual(res.status_code, 200)

        requestData = {
            "id": 'annualPreparation',
            "lapse": "1",
            "isStandard": True,
            "status": "1"
        }
        res = self.client().post(
            '/pecasetting/activities',
            data=json.dumps(requestData),
            content_type='application/json')
        self.assertEqual(res.status_code, 200)

        # add teachers to annual preparation
        requestData = {
            "teachersIds": [
                str(self.school.teachers[0].id),
                str(self.school.teachers[1].id)
            ],
        }
        res = self.client().post(
            '/pecaprojects/annualpreparation/{}'.format(self.pecaProject.id),
            data=json.dumps(requestData),
            content_type='application/json')
        self.assertEqual(res.status_code, 200)

        # confirm teacher 2
        requestData = {
            "annualPreparationStatus": "2"
        }
        res = self.client().put(
            '/pecaprojects/annualpreparation/{}/{}'.format(
                self.pecaProject.id,
                self.school.teachers[1].id),
            data=json.dumps(requestData),
            content_type='application/json')
        self.assertEqual(res.status_code, 200)

        res = self.client().get(
            '/statistics/usersreport/3?status=2&annualPreparationStatus=2')
        self.assertEqual(res.status_code, 200)

        result = json.loads(res.data.decode('utf8').replace("'", '"'))
        self.assertEqual(1,
                         len(result['users']))
        res = self.client().get(
            '/statistics/usersreport/3?status=1&annualPreparationStatus=1')
        self.assertEqual(res.status_code, 200)

        result = json.loads(res.data.decode('utf8').replace("'", '"'))
        self.assertEqual(1,
                         len(result['users']))
        self.assertEqual(str(self.pecaProject.id),
                         result['users'][0]['pecaId'])

        res = self.client().get(
            '/statistics/usersreport/3')
        self.assertEqual(res.status_code, 200)

        result = json.loads(res.data.decode('utf8').replace("'", '"'))
        self.assertEqual(2,
                         len(result['users']))

    def test_user_reports_multi_state_filter(self):
        state2 = State(name="Zulia")
        state2.save()
        mun2 = Municipality(state=state2, name="Maracaibo")
        mun2.save()
        state3 = State(name="Miranda")
        state3.save()

        coord1 = CoordinatorUser(
            firstName="Coord1", lastName="Lara", cardType="1", cardId="20922843",
            birthdate=datetime.utcnow(), gender="1", homePhone="02343432323",
            addressHome="H1", email="coord1@test.com", password="12345678",
            userType="2", phone="02322322323",
            role=Role.objects(devName="coordinator").first(),
            addressState=self.state, addressMunicipality=self.municipality,
            isReferred=False)
        coord1.save()
        coord2 = CoordinatorUser(
            firstName="Coord2", lastName="Zulia", cardType="1", cardId="20922844",
            birthdate=datetime.utcnow(), gender="1", homePhone="02343432324",
            addressHome="H2", email="coord2@test.com", password="12345678",
            userType="2", phone="02322322324",
            role=Role.objects(devName="coordinator").first(),
            addressState=state2, addressMunicipality=mun2,
            isReferred=False)
        coord2.save()

        school1 = SchoolUser(
            name="Escuela Lara", code="1001", phone="02343432323", schoolType="1",
            principalFirstName="Dir", principalLastName="Uno",
            principalEmail="dir1@test.com", principalPhone="04244664646",
            nTeachers=1, nAdministrativeStaff=1, nLaborStaff=1, nStudents=10,
            nGrades=1, nSections=1, schoolShift="1",
            email="esc1@test.com", password="12345678", userType="4",
            role=Role.objects(devName="school").first(),
            addressState=self.state, addressMunicipality=self.municipality,
            teachers=[
                Teacher(
                    firstName="Doc", lastName="Lara", cardType="1", cardId="20928881",
                    gender="1", email="doc1@test.com", phone="04242342321",
                    addressState=self.state, addressMunicipality=self.municipality,
                    address="C1", status="1"),
                Teacher(
                    firstName="Doc", lastName="Zulia", cardType="1", cardId="20928882",
                    gender="2", email="doc2@test.com", phone="04242342322",
                    addressState=state2, addressMunicipality=mun2,
                    address="C2", status="1"),
            ])
        school1.save()
        school2 = SchoolUser(
            name="Escuela Zulia", code="1002", phone="02343432324", schoolType="1",
            principalFirstName="Dir", principalLastName="Dos",
            principalEmail="dir2@test.com", principalPhone="04244664647",
            nTeachers=1, nAdministrativeStaff=1, nLaborStaff=1, nStudents=10,
            nGrades=1, nSections=1, schoolShift="1",
            email="esc2@test.com", password="12345678", userType="4",
            role=Role.objects(devName="school").first(),
            addressState=state2, addressMunicipality=mun2)
        school2.save()

        project = Project(code="PRJ-MS1", school=school1)
        project.save()
        peca = PecaProject(
            schoolYear=self.schoolYear,
            schoolYearName=self.schoolYear.name,
            project={
                "id": str(project.id),
                "code": str(project.code),
                "school": {"id": str(school1.id), "name": school1.name},
            })
        peca.save()

        # Coordinadores (userType=1): 1 estado, 2 estados, estado sin datos, id inválido
        res = self.client().get('/statistics/usersreport/1?status=1&state={}'.format(self.state.id))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(json.loads(res.data)['users']), 1)

        res = self.client().get(
            '/statistics/usersreport/1?status=1&state={},{}'.format(self.state.id, state2.id))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(json.loads(res.data)['users']), 2)

        res = self.client().get('/statistics/usersreport/1?status=1&state={}'.format(state3.id))
        self.assertEqual(len(json.loads(res.data)['users']), 0)

        res = self.client().get('/statistics/usersreport/1?status=1&state=invalid-id')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(json.loads(res.data)['users']), 0)

        # Escuelas (userType=2): 1 estado y 2 estados
        res = self.client().get('/statistics/usersreport/2?status=1&state={}'.format(state2.id))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(json.loads(res.data)['users']), 1)

        res = self.client().get(
            '/statistics/usersreport/2?status=1&state={},{}'.format(self.state.id, state2.id))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(json.loads(res.data)['users']), 2)

        # Docentes (userType=3): 1 estado, 2 estados, estado sin datos
        res = self.client().get('/statistics/usersreport/3?status=1&state={}'.format(self.state.id))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(json.loads(res.data)['users']), 1)

        res = self.client().get(
            '/statistics/usersreport/3?status=1&state={},{}'.format(self.state.id, state2.id))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(json.loads(res.data)['users']), 2)

        res = self.client().get('/statistics/usersreport/3?status=1&state={}'.format(state3.id))
        self.assertEqual(len(json.loads(res.data)['users']), 0)

    def tearDown(self):
        """teardown all initialized variables."""
        drop_testing_database(self.db)


if __name__ == "__main__":
    unittest.main()
