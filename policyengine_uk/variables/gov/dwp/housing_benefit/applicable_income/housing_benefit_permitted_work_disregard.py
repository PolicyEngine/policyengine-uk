from policyengine_uk.model_api import *


class housing_benefit_permitted_work_disregard(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    default_value = 0
    label = "Pre-assessed Housing Benefit permitted-work earnings disregard"
    documentation = (
        "Annual amount legally disregarded under the permitted-work provision, "
        "before any lone-parent precedence and separate additional or "
        "accommodation disregard. The external assessor must establish "
        "qualifying benefit/credit status, exempt work, its statutory specified "
        "amount, and the earnings available for this deduction, including the "
        "partner allocation and limit. This is not gross permitted-work income "
        "or an unrestricted exemption of all earnings. A positive amount "
        "takes precedence, capped at net earnings. At zero the working-age "
        "GB calculation tests exempt work under ESA regulation 45(2) and, "
        "from April 2017, (4). Supply the assessment for supervised work, "
        "earlier specified periods, separate jobs or irregular weekly pay "
        "that annual earnings and average hours cannot identify."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/10A",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/5A",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/10A",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/5A",
    )
