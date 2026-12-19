# app/services/peca_project_service.py


from functools import reduce
import operator
import json

from flask import current_app
from marshmallow import ValidationError
from mongoengine import Q

from app.models.school_year_model import SchoolYear
from app.models.peca_project_model import PecaProject
from app.models.peca_yearbook_model import Yearbook
from app.models.yearbook_approval_model import YearbookApproval
from app.models.peca_project_print_option_model import PecaProjectPrintOptionModel
from app.schemas.peca_project_schema import PecaProjectSchema, SchoolSchema
from app.models.peca_project_print_option_model import ActivityModel, SectionModel
from app.schemas.peca_project_print_option_schema import PecaProjectPrintOption, ActivitySchema, SectionSchema
from app.schemas.peca_yearbook_schema import YearbookSchema
from app.helpers.handler_files import validate_files, upload_files
from app.helpers.document_metadata import getFileFields
from app.helpers.error_helpers import RegisterNotFound
from app.helpers.ma_schema_fields import serialize_links
from app.schemas.shared_schemas import ApprovalSchema

import logging
_logger = logging.getLogger(__name__)


class PecaProjectService():

    def getAll(self, filters=None):
        if filters:
            filterList = []
            for f in filters:
                if f['field'] == 'school':
                    filterList.append(Q(**{'project__school': f['value']}))
                else:
                    filterList.append(Q(**{f['field']: f['value']}))

            records = PecaProject.objects(isDeleted=False).filter(
                reduce(operator.and_, filterList)).exclude('school')
        else:
            records = PecaProject.objects(isDeleted=False).exclude('school')

        schema = PecaProjectSchema(exclude=('school',))
        return {"records": schema.dump(records, many=True)}, 200

    def getPrintOptions(self,id):
        peca = PecaProject.objects(id=id, isDeleted=False).only("id").first()
        if not peca:
            raise RegisterNotFound(message="Record not found",
                                   status_code=404,
                                   payload={"recordId": id})
        printOption = PecaProjectPrintOptionModel.objects(id_peca=id).first()
        try:
            if not printOption:
                printOption = PecaProjectPrintOptionModel(id_peca=id)
            schemaPrint = PecaProjectPrintOption()
            #schema = YearbookSchema()
            #yearbook = peca.yearbook
            printOptions = schemaPrint.dump(printOption)
            #yearbook = schema.dump(yearbook)
            pages = [x['name'] for x in printOptions['sectionsPrint']]
            data = {}
            activities = {"lapse1" : [], "lapse2" : [], "lapse3" : []}
            for activity in printOptions['activitiesPrint']:
                if activity['lapse'] == 'lapse1':
                    activities['lapse1'].append(
                        {"name": activity['name'],"print": activity['print'], "expandGallery": activity['expandGallery']})
                elif activity['lapse'] == 'lapse2':
                    activities['lapse2'].append(
                        {"name": activity['name'],"print": activity['print'], "expandGallery": activity['expandGallery']})
                elif activity['lapse'] == 'lapse3':
                    activities['lapse3'].append(
                        {"name": activity['name'],"print": activity['print'], "expandGallery": activity['expandGallery']})
            data = {"activitiesPrint" : activities,"disablePages" : pages,"index" : printOptions['index'], "diagnosticPrint" : printOptions.get('diagnosticPrint', True), "groupedGradesPrint" : printOptions.get('groupedGradesPrint', [])}
            
            return data, 200
        except ValidationError as err:
            return err.normalized_messages(), 400

    def savePrintOptions(self, id, jsonData):
        peca = PecaProject.objects(id=id, isDeleted=False).only('yearbook').first()
        
        if not peca:
            raise RegisterNotFound(message="Record not found",
                                   status_code=404,
                                   payload={"recordId": id})
        printOption = PecaProjectPrintOptionModel.objects(id_peca=id).first()
        try:
            if not printOption:
                printOption = PecaProjectPrintOptionModel(id_peca=id)
            printSchema = PecaProjectPrintOption()
            printOptions = printSchema.dump(printOption)
            schema = YearbookSchema()
            keys = [x for x in jsonData.keys()]
            keysBase = [x for x in printOptions.keys()]
            if 'groupedGradesPrint' not in keysBase:
                keysBase.append('groupedGradesPrint')
            _logger.warning(keysBase)
            for key in keys:
                if key not in keysBase:
                    return {'status': 0, 'message': "no correct field"}, 400

                if key == 'index':
                    printOption.index = jsonData[key]
                    continue

                if key == 'diagnosticsPrint':
                    printOption.diagnosticsPrint = jsonData[key]
                    continue

                if key == 'activitiesPrint':
                    preventDuplicate = []
                    schemaActivity = ActivitySchema()
                    activitiesExist = [schemaActivity.dump(x)['name'] for x in printOptions[key]]
                    for activityJson in jsonData[key]:
                        if activityJson['name'] in preventDuplicate:
                            continue
                        preventDuplicate.append(activityJson['name'])
                        if activityJson['name'] in activitiesExist:
                            printOption.activitiesPrint.pop(activitiesExist.index(activityJson['name']))
                        activity = ActivityModel(name=activityJson['name'], printOption=activityJson['print'], expandGallery=activityJson['expandGallery'], lapse=activityJson['lapse'])
                        printOption.activitiesPrint.append(activity)
                    continue

                if key == 'sectionsPrint':
                    preventDuplicate = []
                    schemaSection = SectionSchema()
                    sectionsExist = [schemaSection.dump(x)['name'] for x in printOptions[key]]
                    for sectionJson in jsonData[key]:
                        if sectionJson['name'] in preventDuplicate:
                            continue
                        preventDuplicate.append(sectionJson['name'])
                        if sectionJson['name'] in sectionsExist:
                            printOption.sectionsPrint.pop(sectionsExist.index(sectionJson['name']))
                            if sectionJson['print'] == True:
                                continue
                        section = SectionModel(name=sectionJson['name'], printOption=sectionJson['print'])
                        printOption.sectionsPrint.append(section)
                    continue

                if key == 'groupedGradesPrint':
                    printOption.groupedGradesPrint = jsonData[key]
                    continue
            try:
                _logger.warning("PRE-GUARDADO")
                printOption.save()
                _logger.warning("GUARDADO")
                return printSchema.dump(printOption), 200
            except Exception as e:
                    return {'status': 0, 'message': str(e)}, 400
        except ValidationError as err:
                return err.normalized_messages(), 400

    def get(self, id):
        from app.models.school_user_model import SchoolUser
        from app.models.sponsor_user_model import SponsorUser
        from app.models.coordinator_user_model import CoordinatorUser
        from app.schemas.school_user_schema import TeacherTestimonialSchema
        from app.schemas.teacher_schema import TeacherSchema
        from app.schemas.shared_schemas import ImageStatusSchema
        from app.schemas.monitoring_activity_schema import MonitoringActivitySchema
        from app.schemas.environmental_project_schema import EnvironmentalProjectSchema
        from app.models.project_model import Project

        peca = PecaProject.objects(
            isDeleted=False, id=id).first()
        if peca:
            schema = PecaProjectSchema()
            schoolYear = peca.schoolYear.fetch()
            project = Project.objects(id=peca.project.id, isDeleted=False).only(
                'stepsProgress').first()
            amblemaConfirmation = project.stepsProgress.steps.filter(
                devName='amblemaConfirmation', tag='1').first()
            peca.school.sections = peca.school.sections.filter(isDeleted=False)
            peca.school.sections = sorted(peca.school.sections, key = lambda i: (i["grade"], i["name"]))
            for section in peca.school.sections:
                section.students = section.students.filter(isDeleted=False)
            data = schema.dump(peca)
            # field for see go to steps option in peca menu
            data['steps'] = str(
                project.id) if amblemaConfirmation and amblemaConfirmation.status == "3" else False
            data['monitoringActivities'] = MonitoringActivitySchema().dump(
                schoolYear.pecaSetting.monitoringActivities)
            # Only what this method and getYearbookData read: the master
            # students list (SchoolUser.students) is heavy and not used here,
            # PECA students come from peca.school.sections
            school = SchoolUser.objects(
                id=peca.project.school.id).only(
                    'teachers', 'slider', 'teachersTestimonials',
                    'historicalReview', 'image', 'name', 'yearbook').first()
            teachers = list(school.teachers.filter(isDeleted=False))
            # En años escolares no activos se incluyen los docentes eliminados que
            # siguen asignados a secciones de este PECA, para conservar el histórico
            if schoolYear.status != "1":
                linkedIds = set(
                    str(section.teacher.id) for section in peca.school.sections
                    if section.teacher and section.teacher.id)
                teachers += [
                    teacher for teacher in school.teachers.filter(isDeleted=True)
                    if str(teacher.id) in linkedIds]
            data['school']['teachers'] = TeacherSchema().dump(
                teachers, many=True)
            data['school']['slider'] = ImageStatusSchema().dump(
                school.slider, many=True)
            data['school']['teachersTestimonials'] = TeacherTestimonialSchema().dump(
                school.teachersTestimonials
            )
            # status "2" en la actividad del PECA significa tanto "desactivada en la configuracion"
            # como "pendiente de aprobacion": se filtra por la configuracion del ano escolar para
            # ocultar las desactivadas sin ocultar las que esperan aprobacion.
            from app.services.yearbook_order_service import YearbookOrderService
            yearbookOrderService = YearbookOrderService()
            menuStandardMap = (
                ('initialWorkshop', 'initialWorkshop'),
                ('ambleCoins', 'ambleCoins'),
                ('lapsePlanning', 'lapsePlanning'),
                ('annualConvention', 'annualConvention'),
                ('olympics', 'olympics'),
                ('readingOlympics', 'readingolympics'),
                ('specialActivity', 'specialActivity'),
            )
            for i in range(1,4):
                settingLapse = schoolYear.pecaSetting['lapse{}'.format(i)] if schoolYear.pecaSetting else None
                activeIds = set(
                    str(act.id) for act in (settingLapse.activities if settingLapse else [])
                    if act.status == "1" and not act.isDeleted)
                lapseData = data["lapse{}".format(i)]
                activities = [
                    activity for activity in lapseData["activities"]
                    if activity["id"] in activeIds or activity["status"] in ("1", "3")]
                menuOrderMap, nextOrder = yearbookOrderService.getPecaMenuOrderMap(
                    schoolYear.pecaSetting, str(i))
                if menuOrderMap:
                    for fieldName, ybKey in menuStandardMap:
                        if isinstance(lapseData.get(fieldName), dict):
                            lapseData[fieldName]['order'] = menuOrderMap.get(ybKey, nextOrder)
                    if isinstance(lapseData.get('annualPreparation'), dict):
                        lapseData['annualPreparation']['order'] = nextOrder
                    for activity in activities:
                        activity['order'] = menuOrderMap.get(activity['id'], nextOrder)
                lapseData["activities"] = sorted(
                    activities, key=lambda d: d['order'])

            sponsor = SponsorUser.objects.get(id=peca.project.sponsor.id)
            coordinator = CoordinatorUser.objects.get(
                id=peca.project.coordinator.id)
            
            # Fetch the last approval from the new YearbookApproval collection
            last_approval = YearbookApproval.objects(pecaId=str(peca.id)).order_by('-createdAt').first()
            if last_approval:
                lastApprovalData = ApprovalSchema().dump(last_approval.approval)
                # The request snapshot repeats every section with its students;
                # the PECA only reads id/image from these sections (students are
                # already in school.sections). Stored request is not modified.
                detail = lastApprovalData.get('detail') or {}
                for section in detail.get('sections') or []:
                    if isinstance(section, dict):
                        section.pop('students', None)
                data["yearbook"]["approvalHistory"] = [lastApprovalData]
            else:
                 data["yearbook"]["approvalHistory"] = []

            data['yearbook'] = self.getYearbookData(peca, school,sponsor,coordinator, data['yearbook'])
            return data, 200
        else:
            raise RegisterNotFound(message="Record not found",
                                   status_code=404,
                                   payload={"recordId": id})

    def initPecaSetting(self, peca):
        from app.models.school_year_model import SchoolYear
        from app.models.peca_initial_workshop_model import InitialWorkshopPeca
        from app.models.peca_lapse_planning_model import LapsePlanningPeca
        from app.models.peca_amblecoins_model import AmblecoinsPeca, AmbleSection
        from app.models.peca_olympics_model import Olympics
        from app.models.peca_project_model import Lapse
        from app.models.peca_annual_preparation_model import AnnualPreparationPeca
        from app.models.peca_annual_convention_model import AnnualConventionPeca
        from app.models.peca_activities_model import ActivityPeca
        from app.models.peca_special_lapse_activity_model import SpecialActivityPeca
        from app.models.peca_environmental_project_model import EnvironmentalProjectPeca
        from app.schemas.peca_environmental_project_schema import EnvironmentalProjectPecaSchema
        from app.schemas.environmental_project_schema import EnvironmentalProjectSchema
        from app.models.shared_embedded_documents import CheckElement


        schoolYear = SchoolYear.objects(
            isDeleted=False, status="1").only('pecaSetting').first()

        for i in range(1, 4):
            peca['lapse{}'.format(i)] = Lapse()
            pecaSettingLapse = schoolYear.pecaSetting['lapse{}'.format(i)]

            if pecaSettingLapse.initialWorkshop.status == "1":
                peca['lapse{}'.format(i)].initialWorkshop = InitialWorkshopPeca(
                    order=pecaSettingLapse.initialWorkshop.order
                )
            else:
                peca['lapse{}'.format(i)].initialWorkshop = None

            if pecaSettingLapse.ambleCoins.status == "1":
                peca['lapse{}'.format(i)].ambleCoins = AmblecoinsPeca(
                    teachersMeetingFile=pecaSettingLapse.ambleCoins.teachersMeetingFile,
                    teachersMeetingDescription=pecaSettingLapse.ambleCoins.teachersMeetingDescription,
                    piggyBankDescription=pecaSettingLapse.ambleCoins.piggyBankDescription,
                    piggyBankSlider=pecaSettingLapse.ambleCoins.piggyBankSlider,
                    order=pecaSettingLapse.ambleCoins.order
                )
            else:
                peca['lapse{}'.format(i)].ambleCoins = None
            
            if pecaSettingLapse.lapsePlanning.status == "1":
                peca['lapse{}'.format(i)].lapsePlanning = LapsePlanningPeca(
                    proposalFundationFile=pecaSettingLapse.lapsePlanning.proposalFundationFile,
                    proposalFundationDescription=pecaSettingLapse.lapsePlanning.proposalFundationDescription,
                    meetingDescription=pecaSettingLapse.lapsePlanning.meetingDescription,
                    order=pecaSettingLapse.lapsePlanning.order
                )
            else:
                peca['lapse{}'.format(i)].lapsePlanning = None

            if pecaSettingLapse.mathOlympic.status == "1":
                peca['lapse{}'.format(i)].olympics = Olympics(
                    file = pecaSettingLapse.mathOlympic.file,
                    description = pecaSettingLapse.mathOlympic.description,
                    date = pecaSettingLapse.mathOlympic.date,
                    order = pecaSettingLapse.mathOlympic.order
                )
                if pecaSettingLapse.mathOlympic.date:
                    peca.scheduleActivity(
                            devName="olympics__date",
                            activityId="mathOlympic",
                            subject="Olimpíada Recreativas de Matemática",
                            startTime=pecaSettingLapse.mathOlympic.date,
                            description=pecaSettingLapse.mathOlympic.description
                        )
            else:
                peca['lapse{}'.format(i)].olympics = None

            # Años escolares creados antes de las olimpíadas de lectura no tienen readingOlympics
            if pecaSettingLapse.readingOlympics and pecaSettingLapse.readingOlympics.status == "1":
                peca['lapse{}'.format(i)].readingOlympics = Olympics(
                    file = pecaSettingLapse.readingOlympics.file,
                    description = pecaSettingLapse.readingOlympics.description,
                    date = pecaSettingLapse.readingOlympics.date,
                    order = pecaSettingLapse.readingOlympics.order
                )
                if pecaSettingLapse.readingOlympics.date:
                    peca.scheduleActivity(
                            devName="readingOlympics__date",
                            activityId="readingolympics",
                            subject="Olimpíada Recreativas de Lengua",
                            startTime=pecaSettingLapse.readingOlympics.date,
                            description=pecaSettingLapse.readingOlympics.description
                        )
            else:
                peca['lapse{}'.format(i)].readingOlympics = None

            if pecaSettingLapse.annualPreparation.status == "1":
                peca['lapse{}'.format(i)].annualPreparation = AnnualPreparationPeca(
                    step1Description=pecaSettingLapse.annualPreparation.step1Description,
                    step2Description=pecaSettingLapse.annualPreparation.step2Description,
                    step3Description=pecaSettingLapse.annualPreparation.step3Description,
                    step4Description=pecaSettingLapse.annualPreparation.step4Description,
                    order=pecaSettingLapse.annualPreparation.order
                )
            else:
                peca['lapse{}'.format(i)].annualPreparation = None

            if pecaSettingLapse.annualConvention.status == "1":
                annualConvention = AnnualConventionPeca(
                    order=pecaSettingLapse.annualConvention.order
                )
                for element in pecaSettingLapse.annualConvention.checklist:
                    annualConvention.checklist.append(
                        CheckElement(
                            id=str(element.id),
                            name=element.name,
                            checked=False
                        ))
                peca['lapse{}'.format(i)].annualConvention = annualConvention
            else:
                peca['lapse{}'.format(i)].annualConvention = None

            if pecaSettingLapse.specialLapseActivity.status == "1":
                specialActivity = SpecialActivityPeca(
                    order=pecaSettingLapse.specialLapseActivity.order
                )
                peca['lapse{}'.format(i)].specialActivity = specialActivity
            else:
                peca['lapse{}'.format(i)].specialActivity = None

            for activity in pecaSettingLapse.activities.filter(isDeleted=False):
                if activity.status == "1":
                    actPeca = ActivityPeca(
                            id=str(activity.id),
                            name=activity.name,
                            devName=activity.devName,
                            hasText=activity.hasText,
                            hasDate=activity.hasDate,
                            hasFile=activity.hasFile,
                            hasVideo=activity.hasVideo,
                            hasChecklist=activity.hasChecklist,
                            hasUpload=activity.hasUpload,
                            text=activity.text,
                            file=activity.file,
                            video=activity.video,
                            approvalType=activity.approvalType,
                            isStandard=activity.isStandard,
                            status=activity.status,
                            createdAt=activity.createdAt,
                            updatedAt=activity.updatedAt,
                            order=activity.order
                        )
                    if activity.hasChecklist:
                        for check in activity.checklist:
                            actPeca.checklist.append(
                                CheckElement(name=check.name, id=check.id))
                    peca['lapse{}'.format(i)].activities.append(
                        actPeca
                    )
            if schoolYear.pecaSetting.environmentalProject and schoolYear.pecaSetting.environmentalProject.name:
                envProjectStg = EnvironmentalProjectSchema().dump(schoolYear.pecaSetting.environmentalProject)
                envProjectData = EnvironmentalProjectPecaSchema().load(envProjectStg)
                envProject = EnvironmentalProjectPeca()
                for field in envProjectData.keys():
                    envProject[field] = envProjectData[field]
                peca.environmentalProject = envProject

    def getYearbookData(self, peca, school, sponsor, coordinator, data):

        if not peca.yearbook.historicalReview.image:
            data['historicalReview']['content'] = school.historicalReview.content
            data['historicalReview']['image'] = serialize_links(
                school.historicalReview.image)
        if not peca.yearbook.school.image:
            data['school']['name'] = school.name
            data['school']['image'] = serialize_links(
                school.image)
            data['school']['content'] = school.yearbook.content
        if not peca.yearbook.sponsor.image:
            data['sponsor']['name'] = sponsor.name
            data['sponsor']['image'] = serialize_links(
                sponsor.image)
            data['sponsor']['content'] = sponsor.yearbook.content
        if not peca.yearbook.coordinator.image:
            data['coordinator']['name'] = coordinator.name
            data['coordinator']['image'] = serialize_links(
                coordinator.image)
            data['coordinator']['content'] = coordinator.yearbook.content

        data['lapse1']['diagnosticSummary'] = []
        data['lapse1']['activities'] = []
        data['lapse2']['diagnosticSummary'] = []
        data['lapse2']['activities'] = []
        data['lapse3']['diagnosticSummary'] = []
        data['lapse3']['activities'] = []

        for section in sorted(
                peca.school.sections.filter(isDeleted=False), key=lambda x: (x['grade'], x['name'])):

            summary = section.diagnostics
            for i in range(1, 4):
                data['lapse{}'.format(i)]['diagnosticSummary'].append(
                    {
                        'grade': section.grade,
                        'name': section.name,
                        'wordsPerMin': summary['lapse{}'.format(i)]['wordsPerMin'],
                        'wordsPerMinIndex': summary['lapse{}'.format(i)]['wordsPerMinIndex'],
                        'wordsPerMinCount': summary['lapse{}'.format(i)]['wordsPerMinCount'],
                        'multiplicationsPerMin': summary['lapse{}'.format(i)]['multiplicationsPerMin'],
                        'multiplicationsPerMinIndex': summary['lapse{}'.format(i)]['multiplicationsPerMinIndex'],
                        'multiplicationsPerMinCount': summary['lapse{}'.format(i)]['multiplicationsPerMinCount'],
                        'operationsPerMin': summary['lapse{}'.format(i)]['operationsPerMin'],
                        'operationsPerMinIndex': summary['lapse{}'.format(i)]['operationsPerMinIndex'],
                        'operationsPerMinCount': summary['lapse{}'.format(i)]['operationsPerMinCount']
                    }
                )
        from app.models.environmental_diagnostic_model import EnvironmentalDiagnosticEvaluator

        def get_ind_val(item):
            if not item: return 0.0
            if isinstance(item, dict):
                if 'average' in item and item['average'] is not None:
                    try: return float(item['average'])
                    except (ValueError, TypeError): pass
                if 'value' in item and item['value'] is not None:
                    try: return float(item['value'])
                    except (ValueError, TypeError): pass
            elif isinstance(item, (int, float, str)):
                try: return float(item)
                except (ValueError, TypeError): pass
            return 0.0

        evaluators = EnvironmentalDiagnosticEvaluator.objects(
            pecaId=str(peca.id),
            hasEvaluated=True,
            isDeleted=False
        ).all()

        for i in range(1, 4):
            lapse_key = 'lapse{}'.format(i)
            lapse_evals = [e for e in evaluators if str(e.lapse) == str(i)]
            if lapse_evals:
                avg1 = round(sum(get_ind_val(e.results.get('cleanlinessAndCareOfSpaces')) for e in lapse_evals) / len(lapse_evals), 2)
                avg2 = round(sum(get_ind_val(e.results.get('wasteManagement')) for e in lapse_evals) / len(lapse_evals), 2)
                avg3 = round(sum(get_ind_val(e.results.get('biodiversityConservation')) for e in lapse_evals) / len(lapse_evals), 2)
                avg4 = round(sum(get_ind_val(e.results.get('waterUse')) for e in lapse_evals) / len(lapse_evals), 2)
                avg5 = round(sum(get_ind_val(e.results.get('communityRelations')) for e in lapse_evals) / len(lapse_evals), 2)
                data[lapse_key]['environmentalSummary'] = [avg1, avg2, avg3, avg4, avg5]
            else:
                data[lapse_key]['environmentalSummary'] = [0, 0, 0, 0, 0]

        for i in range(1, 4):
            lapse = peca['lapse{}'.format(i)]
            lapseData = data['lapse{}'.format(i)]

            if lapse.initialWorkshop:
                lapseData['activities'].append(
                    {
                        'id': 'initialWorkshop',
                        'name': 'Taller inicial',
                        'description': lapse.initialWorkshop.yearbook.description,
                        'images': serialize_links(lapse.initialWorkshop.yearbook.images),
                        'order': lapse.initialWorkshop.order
                    }
                )

            if lapse.ambleCoins:
                lapseData['activities'].append(
                    {
                        'id': 'ambleCoins',
                        'name': 'AmbLeMonedas',
                        'description': lapse.ambleCoins.yearbook.description,
                        'images': serialize_links(lapse.ambleCoins.yearbook.images),
                        'order': lapse.ambleCoins.order
                    }
                )
            if lapse.lapsePlanning:
                lapseData['activities'].append(
                    {
                        'id': 'lapsePlanning',
                        'name': 'Planificación de lapso',
                        'description': lapse.lapsePlanning.yearbook.description,
                        'images': serialize_links(lapse.lapsePlanning.yearbook.images),
                        'order': lapse.lapsePlanning.order
                    }
                )
            if lapse.annualConvention:
                lapseData['activities'].append(
                    {
                        'id': 'annualConvention',
                        'name': 'Convención anual',
                        'description': lapse.annualConvention.yearbook.description,
                        'images': serialize_links(lapse.annualConvention.yearbook.images),
                        'order': lapse.annualConvention.order
                    }
                )
            if lapse.olympics:
                lapseData['activities'].append(
                    {
                        'id': 'olympics',
                        'name': 'Olimpíada Recreativas de Matemática',
                        'description': lapse.olympics.yearbook.description,
                        'images': serialize_links(lapse.olympics.yearbook.images),
                        'order': lapse.olympics.order
                    }
                )
            if lapse.readingOlympics:
                lapseData['activities'].append(
                    {
                        'id': 'readingolympics',
                        'name': 'Olimpíada Recreativas de Lengua',
                        'description': lapse.readingOlympics.yearbook.description,
                        'images': serialize_links(lapse.readingOlympics.yearbook.images),
                        'order': lapse.readingOlympics.order
                    }
                )
            if lapse.specialActivity:
                lapseData['activities'].append(
                    {
                        'id': 'specialActivity',
                        'name': 'Actividad especial de lapso {}'.format(i),
                        'description': lapse.specialActivity.yearbook.description,
                        'images': serialize_links(lapse.specialActivity.yearbook.images),
                        'order': lapse.specialActivity.order
                    }
                )
            for activity in lapse.activities:
                if activity.status == "1" or activity.status == "3":    
                    lapseData['activities'].append(
                        {
                            'id': str(activity.id),
                            'name': activity.name,
                            'description': activity.yearbook.description,
                            'images': serialize_links(activity.yearbook.images),
                            'order': activity.order
                        }
                    )
            lapseData['activities'] = sorted(lapseData['activities'], key=lambda d: d['order'])

        # Fallback a descripciones generales configuradas en el año escolar del PECA
        from app.services.yearbook_order_service import (
            YearbookOrderService, DIAGNOSTIC_FIELD_MAP, normalize_html_description)
        schoolYear = SchoolYear.objects(id=peca.schoolYear.id).only('pecaSetting').first()
        defaults = YearbookOrderService().getDescriptionsMap(
            schoolYear.pecaSetting if schoolYear else None)
        for i in range(1, 4):
            lapseStr = str(i)
            lapseDefaults = defaults.get(lapseStr, {})
            if not lapseDefaults:
                continue
            lapseData = data['lapse{}'.format(i)]
            for diagKey, fieldName in DIAGNOSTIC_FIELD_MAP.items():
                if not normalize_html_description(lapseData.get(fieldName)) and diagKey in lapseDefaults:
                    lapseData[fieldName] = lapseDefaults[diagKey]
            for act in lapseData['activities']:
                if not normalize_html_description(act.get('description')) and act['id'] in lapseDefaults:
                    act['description'] = lapseDefaults[act['id']]
        
        return data
