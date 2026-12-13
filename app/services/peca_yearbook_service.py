# app/services/peca_yearbook_service.py

from flask import current_app
from marshmallow import ValidationError
import copy
import os
import os.path

from app.models.peca_project_model import PecaProject
from app.models.peca_yearbook_model import Yearbook
from app.models.yearbook_approval_model import YearbookApproval
from app.schemas.peca_yearbook_schema import YearbookSchema
from app.helpers.error_helpers import RegisterNotFound
from app.models.school_user_model import SchoolUser
from app.models.sponsor_user_model import SponsorUser
from app.models.coordinator_user_model import CoordinatorUser
from app.models.user_model import User
from app.models.peca_activities_model import Approval
from app.models.request_content_approval_model import RequestContentApproval
from app.helpers.handler_images import upload_image
from resources.images import path_images
from app.services.peca_project_service import PecaProjectService
from app.services.yearbook_order_service import (
    YearbookOrderService, DIAGNOSTIC_FIELD_MAP, normalize_html_description)
from app.models.school_year_model import SchoolYear
from app.models.peca_yearbook_grouped_section_model import PecaYearbookGroupedSection


class YearbookService():

    filesPath = 'yearbook'

    @staticmethod
    def normalize_image(image):
        # Same prefix serialize_links adds; hasattr keeps py2.7 unicode working
        server_url = current_app.config.get('SERVER_URL') or ''
        if server_url and hasattr(image, 'startswith') and image.startswith(server_url):
            return image[len(server_url):]
        return image

    def activity_changed(self, current, activity, default_description=''):
        """Compares description and the images themselves (not only the count),
        so replacing a photo or clearing the description is detected.
        If the PECA has no custom description and the submitted one matches the
        school-year default, the description is treated as unchanged.
        """
        current_images = [self.normalize_image(img) for img in (current.images or [])]
        new_images = [self.normalize_image(img) for img in (activity.get("images") or [])]
        current_desc = normalize_html_description(current.description)
        new_desc = normalize_html_description(activity.get("description"))
        effective_desc = current_desc if current_desc else normalize_html_description(default_description)
        return effective_desc != new_desc or current_images != new_images

    def _prepare_activity_for_save(self, current, activity, default_description=''):
        """Normaliza HTML vacio a '' y evita congelar la descripcion general si solo cambiaron imagenes."""
        current_desc = normalize_html_description(current.description)
        new_desc = normalize_html_description(activity.get("description"))
        default_norm = normalize_html_description(default_description)
        prepared = dict(activity)
        if not new_desc:
            prepared["description"] = ''
        elif not current_desc and default_norm and new_desc == default_norm:
            prepared["description"] = ''
        return prepared

    def save(self, pecaId, userId, jsonData):

        peca = PecaProject.objects(
            isDeleted=False,
            id=pecaId,
        ).first()

        if peca:
            try:
                schema = YearbookSchema()
                pecaService = PecaProjectService()
                school = SchoolUser.objects(id=peca.project.school.id).first()
                sponsor = SponsorUser.objects(id=peca.project.sponsor.id).first()
                coordinator = CoordinatorUser.objects(id=peca.project.coordinator.id).first()

                user = User.objects(id=userId, isDeleted=False).first()
                if not user:
                    raise RegisterNotFound(message="Record not found",
                                           status_code=404,
                                           payload={"userId":  userId})

                folder = "school_years/{}/pecas/{}/{}".format(
                    peca.schoolYear.pk,
                    peca.pk,
                    self.filesPath
                )
                DIR = path_images + '/' + folder
                folder = folder + \
                    '/{}'.format(len([name for name in os.listdir(DIR)]) + 1
                                 if os.path.exists(DIR) else 1)
                if 'historicalReview' in jsonData and str(jsonData['historicalReview']['image']).startswith('data'):
                    jsonData['historicalReview']['image'] = upload_image(
                        jsonData['historicalReview']['image'], folder, None)
                if 'sponsor' in jsonData and str(jsonData['sponsor']['image']).startswith('data'):
                    jsonData['sponsor']['image'] = upload_image(
                        jsonData['sponsor']['image'], folder, None)
                if 'school' in jsonData and str(jsonData['school']['image']).startswith('data'):
                    jsonData['school']['image'] = upload_image(
                        jsonData['school']['image'], folder, None)
                if 'coordinator' in jsonData and str(jsonData['coordinator']['image']).startswith('data'):
                    jsonData['coordinator']['image'] = upload_image(
                        jsonData['coordinator']['image'], folder, None)
                if 'groupPhoto' in jsonData and str(jsonData['groupPhoto']['image']).startswith('data'):
                    jsonData['groupPhoto']['image'] = upload_image(
                        jsonData['groupPhoto']['image'], folder, None)
                
                if "sections" in jsonData: 
                    for section in jsonData['sections']:
                        found = False
                        for oldSection in peca.school.sections:
                            if str(oldSection.id) == section['id']:
                                found = True
                                section['name'] = oldSection.name
                                section['grade'] = oldSection.grade
                                break
                        if not found:
                            raise RegisterNotFound(message="Record not found",
                                                status_code=404,
                                                payload={"section": section['id']})
                        if str(section['image']).startswith('data'):
                            section['image'] = upload_image(
                                section['image'], folder, None)
                img_msg = []
                for lapse in [1, 2, 3]:
                    lapse_key = 'lapse{}'.format(lapse)
                    if lapse_key in jsonData:
                        for activity in range(len(jsonData[lapse_key]['activities'])):
                            act = jsonData[lapse_key]['activities'][activity]
                            images_save = []
                            for image in range(len(act['images'])):
                                img = act['images'][image]
                                if str(img).startswith('data'):
                                    imgd = upload_image(
                                        img, folder, None, True)
                                    if imgd != '' and imgd != None:
                                        images_save.append(imgd)
                                    else:
                                        img_msg.append('La imagen '+str(image+1)+' es corrupta')
                                else:
                                    images_save.append(img)
                                    
                            jsonData[lapse_key]['activities'][activity]['images'] = images_save
                schema.validate(jsonData)
                yearbook = peca.yearbook
                data_save = {}
                schoolYear = SchoolYear.objects(id=peca.schoolYear.id).only('pecaSetting').first()
                default_descriptions = YearbookOrderService().getDescriptionsMap(
                    schoolYear.pecaSetting if schoolYear else None)
                diag_key_by_field = dict((v, k) for k, v in DIAGNOSTIC_FIELD_MAP.items())
                
                for field in jsonData.keys():
                    if field != "pecaId" and field != "userId" and field != "status" and field != "sections" and field !="requestId" and field!="comments":
                        if field =="sponsor" or field =="coordinator" or field =="school" or field == "historicalReview" or field == "groupPhoto":
                            is_url = False
                            if jsonData[field]["image"] != None:
                                if jsonData[field]["image"].find(os.getenv('SERVER_URL')) != -1:
                                    is_url = True
                                    jsonData[field]["image"] = jsonData[field]["image"].replace(os.getenv('SERVER_URL')+"/", "") if jsonData[field]["image"] != None else None 
                            if yearbook[field]["image"] != jsonData[field]["image"] or yearbook[field]["content"] != jsonData[field]["content"] or (field == 'groupPhoto' and yearbook[field]["groupedSections"] != jsonData[field]["groupedSections"]):
                                if is_url:
                                    jsonData[field]["image"] = os.getenv('SERVER_URL')+"/"+jsonData[field]["image"]
                                data_save[field] = jsonData[field]
                                
                                # Add groupedSectionsContent for backoffice display
                                # Add groupedSectionsContent for backoffice display
                                if field == 'groupPhoto' and "groupedSections" in jsonData[field]:
                                    content_list = []
                                    # Filter and collect sections
                                    selected_sections = []
                                    for section_id in jsonData[field]["groupedSections"]:
                                        for school_section in peca.school.sections.filter(isDeleted=False):
                                            if str(school_section.id) == section_id:
                                                selected_sections.append(school_section)
                                                break
                                    
                                    # Sort sections by grade
                                    selected_sections.sort(key=lambda x: x.grade)
                                    
                                    # Map grades to names
                                    GRADE_MAP = {
                                        "0": "Preescolar",
                                        "1": "1er Grado",
                                        "2": "2do Grado",
                                        "3": "3er Grado",
                                        "4": "4to Grado",
                                        "5": "5to Grado",
                                        "6": "6to Grado"
                                    }

                                    for section in selected_sections:
                                        grade_name = GRADE_MAP.get(section.grade, section.grade)
                                        content_list.append("{} Sección {}".format(grade_name, section.name))
                                        
                                    data_save[field]["groupedSectionsContent"] = content_list
                        elif field == "lapse1" or field == "lapse2" or field == "lapse3":
                            data_save[field] = {}
                            lapse_num = field.replace("lapse", "")
                            lapse_defaults = default_descriptions.get(lapse_num, {})
                            for diag_field in (
                                "readingDiagnosticAnalysis",
                                "mathDiagnosticAnalysis",
                                "logicDiagnosticAnalysis",
                                "environmentalDiagnosticAnalysis",
                            ):
                                if diag_field in jsonData[field]:
                                    diag_key = diag_key_by_field[diag_field]
                                    current_val = normalize_html_description(yearbook[field][diag_field])
                                    new_val = normalize_html_description(jsonData[field][diag_field])
                                    default_val = normalize_html_description(lapse_defaults.get(diag_key, ''))
                                    effective_val = current_val if current_val else default_val
                                    if effective_val != new_val:
                                        data_save[field][diag_field] = new_val
                                    if not new_val or (not current_val and default_val and new_val == default_val):
                                        jsonData[field][diag_field] = ''
                            
                            if "diagnosticSummary" in jsonData[field]:
                                data_save[field]["diagnosticSummary"] = jsonData[field]["diagnosticSummary"]

                            data_save[field]["activities"] = []
                            standard_map = {
                                'initialWorkshop': peca[field].initialWorkshop,
                                'ambleCoins': peca[field].ambleCoins,
                                'lapsePlanning': peca[field].lapsePlanning,
                                'annualConvention': peca[field].annualConvention,
                                'olympics': peca[field].olympics,
                                'readingolympics': peca[field].readingOlympics,
                                'specialActivity': peca[field].specialActivity,
                            }
                            for activity in jsonData[field]['activities']:
                                act_default = lapse_defaults.get(activity['id'], '')
                                target_yearbook = None
                                if activity['id'] in standard_map:
                                    target = standard_map[activity['id']]
                                    target_yearbook = target.yearbook if target else None
                                else:
                                    for pecaAct in peca[field].activities:
                                        if activity['id'] == pecaAct.id:
                                            target_yearbook = pecaAct.yearbook
                                            break
                                if target_yearbook is not None:
                                    changed = self.activity_changed(target_yearbook, activity, act_default)
                                    prepared = self._prepare_activity_for_save(target_yearbook, activity, act_default)
                                    activity['description'] = prepared.get('description', '')
                                    if changed:
                                        data_save[field]["activities"].append(prepared)
                            
                        elif yearbook[field] != jsonData[field]:
                            data_save[field] = jsonData[field]

                    if field == "sections":
                        data_save[field] = jsonData[field]
                jsonData['pecaId'] = pecaId
                data_save['pecaId'] = pecaId
                try:
                    request = None
                    if "requestId" in jsonData:
                        if jsonData["requestId"] != "" and jsonData["requestId"]!=None:
                           request = RequestContentApproval.objects(id=jsonData["requestId"], project__id=peca.project.id, type="7", status="1", isDeleted=False).first()
                                        

                    if not request:
                        if yearbook.isInApproval:
                            return {
                                "status": "0",
                                "msg": "Record has a pending approval request"
                            }, 400
    
                        request = RequestContentApproval(
                            project=peca.project,
                            user=user,
                            type="7",
                            detail=data_save
                        ).save()
                        yearbook.isInApproval = True
                        
                        YearbookApproval(
                            pecaId=pecaId,
                            approval=Approval(
                                id=str(request.id),
                                user=user.id,
                                detail=jsonData
                            )
                        ).save()
                    else:
                        del jsonData["requestId"]
                        request.detail = data_save
                        request.save()
                        # Update the approval in YearbookApproval collection
                        approval_record = YearbookApproval.objects(pecaId=pecaId, approval__id=str(request.id)).first()
                        if approval_record:
                            approval_record.approval.detail = jsonData
                            approval_record.save()
                            
                    peca.save()
                    data = schema.dump(yearbook)
                    data = pecaService.getYearbookData(peca, school, sponsor, coordinator, data)
                    data["requestId"] = str(request.id)
                    data["msgs"] = img_msg
                    return data, 200
                except Exception as e:
                    return {'status': 0, 'message': str(e)}, 400

            except ValidationError as err:
                return err.normalized_messages(), 400

    def get_section_grouping(self, pecaId):
        peca = PecaProject.objects(
            isDeleted=False,
            id=pecaId,
        ).first()

        if peca:
            groups = PecaYearbookGroupedSection.objects(pecaId=peca.id)
            result = []
            for group in groups:
                 result.append({"sectionId": group.sectionId, "groupedWith": group.groupedWith})
            return {"status": "1", "data": result}, 200
        else:
            raise RegisterNotFound(message="Record not found",
                                   status_code=404,
                                   payload={"pecaId": pecaId})

    def save_section_grouping(self, pecaId, jsonData):
        peca = PecaProject.objects(
            isDeleted=False,
            id=pecaId,
        ).first()

        if peca:
            try:
                if "sections" in jsonData:
                    for section in jsonData['sections']:
                        existingGroup = PecaYearbookGroupedSection.objects(pecaId=peca.id, sectionId=section['id']).first()
                        if 'groupedWith' in section and section['groupedWith'] is not None:
                            if existingGroup:
                                existingGroup.groupedWith = section['groupedWith']
                                existingGroup.save()
                            else:
                                newGroup = PecaYearbookGroupedSection(pecaId=peca.id, sectionId=section['id'], groupedWith=section['groupedWith'])
                                newGroup.save()
                        else:
                            if existingGroup:
                                existingGroup.delete()
                
                return {"status": "1", "msg": "Record saved"}, 200
            except Exception as e:
                return {'status': 0, 'message': str(e)}, 400
        else:
            raise RegisterNotFound(message="Record not found",
                                   status_code=404,
                                   payload={"pecaId": pecaId})
