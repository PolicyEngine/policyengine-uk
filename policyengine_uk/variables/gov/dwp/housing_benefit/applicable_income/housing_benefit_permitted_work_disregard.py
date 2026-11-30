from policyengine_uk.model_api import *


class housing_benefit_permitted_work_disregard(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    default_value = 0
    label = "Pre-assessed Housing Benefit permitted-work earnings disregard"
    documentation = (
        "Annual permitted-work earnings disregard supplied by an assessor. "
        "The assessor establishes the qualifying benefit or credits, exempt "
        "work, statutory amount, earnings available and any partner "
        "allocation and limit. Supply zero when the provision does not apply. "
        "The model defaults to zero and caps the supplied amount at net "
        "earnings when it applies the standard disregard. A lone parent keeps "
        "a higher ordinary standard disregard."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/10A",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/5A",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/10A",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/5A",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/45",
        "https://www.legislation.gov.uk/uksi/2013/379/regulation/39",
        "https://www.legislation.gov.uk/nisr/2008/280/regulation/45",
        "https://www.legislation.gov.uk/nisr/2016/219/regulation/39",
    )
