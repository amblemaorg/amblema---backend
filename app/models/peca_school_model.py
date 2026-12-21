# app/models/peca_school_model.py

from datetime import datetime

from mongoengine import EmbeddedDocument, fields

from app.models.peca_section_model import Section
from app.models.shared_embedded_documents import Approval, ImageStatus, Diagnostics
from app.models.peca_activities_slider_model import ActivitiesSlider


class School(EmbeddedDocument):
    name = fields.StringField()
    code = fields.StringField()
    phone = fields.StringField()
    addressState = fields.ReferenceField('State')
    addressMunicipality = fields.ReferenceField('Municipality')
    address = fields.StringField()
    addressCity = fields.StringField()
    principalFirstName = fields.StringField()
    principalLastName = fields.StringField()
    principalEmail = fields.EmailField()
    principalPhone = fields.StringField()
    subPrincipalFirstName = fields.StringField(null=True)
    subPrincipalLastName = fields.StringField(null=True)
    subPrincipalEmail = fields.EmailField(null=True)
    subPrincipalPhone = fields.StringField(null=True)
    nTeachers = fields.IntField(default=0)
    nSections = fields.IntField(default=0)
    nGrades = fields.IntField(default=0)
    nStudents = fields.IntField(default=0)
    nAdministrativeStaff = fields.IntField(default=0)
    nLaborStaff = fields.IntField(default=0)
    facebook = fields.StringField(null=True)
    instagram = fields.StringField(null=True)
    twitter = fields.StringField(null=True)
    sections = fields.EmbeddedDocumentListField(Section)
    slider = fields.EmbeddedDocumentListField(ImageStatus)
    activitiesSlider = fields.EmbeddedDocumentField(
        ActivitiesSlider, default=ActivitiesSlider)
    diagnostics = fields.EmbeddedDocumentField(
        Diagnostics, default=Diagnostics)
    isInApproval = fields.BooleanField(default=False)
    approvalHistory = fields.EmbeddedDocumentListField(Approval)

    def refreshDiagnosticsSummary(self):

        summary = {}
        diagnosticsList = ['wordsPerMin',
                           'multiplicationsPerMin',
                           'operationsPerMin']
        for lapse in range(1, 4):
            summary[f'lapse{lapse}'] = {
                "wordsPerMinCount": 0,
                "wordsPerMinSum": 0,
                "wordsPerMinIndexSum": 0,
                "multiplicationsPerMinCount": 0,
                "multiplicationsPerMinSum": 0,
                "multiplicationsPerMinIndexSum": 0,
                "operationsPerMinCount": 0,
                "operationsPerMinSum": 0,
                "operationsPerMinIndexSum": 0
            }

        for section in self.sections:
            for lapse in range(1, 4):
                for diag in diagnosticsList:
                    if section.diagnostics[f'lapse{lapse}'][diag] is not None:
                        count = section.diagnostics[f'lapse{lapse}'][f'{diag}Count']
                        if count > 0:
                            summary[f'lapse{lapse}'][f'{diag}Count'] += count
                            summary[f'lapse{lapse}'][f'{diag}Sum'] += section.diagnostics[f'lapse{lapse}'][diag] * count
                            summary[f'lapse{lapse}'][f'{diag}IndexSum'] += section.diagnostics[f'lapse{lapse}'][f'{diag}Index'] * count

        for i in range(1, 4):
            lapseSummary = summary[f'lapse{i}']
            lapse = self.diagnostics[f'lapse{i}']
            for diag in diagnosticsList:
                if lapseSummary[f'{diag}Count']:
                    avg = round(lapseSummary[f'{diag}Sum'] /
                                lapseSummary[f'{diag}Count'], 2)
                    avgIndex = round(lapseSummary[f'{diag}IndexSum'] /
                                     lapseSummary[f'{diag}Count'], 2)
                    lapse[diag] = avg
                    lapse[f'{diag}Index'] = avgIndex
                    lapse[f'{diag}Count'] = lapseSummary[f'{diag}Count']
                else:
                    lapse[diag] = None
                    lapse[f'{diag}Index'] = None
                    lapse[f'{diag}Count'] = 0

        for diag in diagnosticsList:
            if self.diagnostics.lapse1[diag] is not None and self.diagnostics.lapse2[diag] is not None and self.diagnostics.lapse3[diag] is not None:
                self.diagnostics.summary[diag] = round(
                    (
                        self.diagnostics.lapse1[diag]
                        + self.diagnostics.lapse2[diag]
                        + self.diagnostics.lapse3[diag]
                    ) / 3,
                    2)
                self.diagnostics.summary[f'{diag}Index'] = round(
                    (
                        self.diagnostics.lapse1[f'{diag}Index']
                        + self.diagnostics.lapse2[f'{diag}Index']
                        + self.diagnostics.lapse3[f'{diag}Index']
                    ) / 3,
                    2)
            else:
                self.diagnostics.summary[diag] = None
                self.diagnostics.summary[f'{diag}Index'] = None
