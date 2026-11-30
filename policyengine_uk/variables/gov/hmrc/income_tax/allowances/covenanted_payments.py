from policyengine_uk.model_api import *


class covenanted_payments(Variable):
    value_type = float
    entity = Person
    label = "Covenanted payments to charities"
    reference = dict(
        title="HMRC Gift Aid guidance, paragraph 3.4.7",
        href="https://www.gov.uk/government/publications/charities-detailed-guidance-notes/chapter-3-gift-aid",
    )
    documentation = (
        "The model includes this supplied amount among the deductions from income. "
        "Enter payments under a deed of covenant that qualify for Gift Aid in "
        "gift_aid."
    )
    definition_period = YEAR
    unit = GBP
