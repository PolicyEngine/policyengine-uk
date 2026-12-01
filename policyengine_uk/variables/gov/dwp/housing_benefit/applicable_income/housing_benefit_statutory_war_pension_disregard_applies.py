from policyengine_uk.model_api import *


class housing_benefit_statutory_war_pension_disregard_applies(Variable):
    value_type = bool
    entity = BenUnit
    label = "Use the statutory working-age Housing Benefit war pension disregard"
    definition_period = YEAR
    documentation = "Supply true for a Great Britain claim where the authority applies only the statutory disregard to the qualifying payments represented by afcs and war_widows_pension. The default represents full local disregard. Northern Ireland fully disregards those pensions under its own schedule."
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/2021-04-30",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/6/2021-04-30",
    )
