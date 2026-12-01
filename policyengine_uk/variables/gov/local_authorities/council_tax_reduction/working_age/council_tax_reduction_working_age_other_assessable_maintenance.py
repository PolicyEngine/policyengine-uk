from policyengine_uk.model_api import *


class council_tax_reduction_working_age_other_assessable_maintenance(Variable):
    value_type = float
    entity = Person
    label = "Other assessable maintenance for working-age Council Tax Reduction"
    documentation = (
        "Annual maintenance income counted under the Welsh or pre-April 2022 Scottish gross "
        "income rules that does not qualify for the family maintenance disregard. Include "
        "here only amounts outside the former partner maintenance input."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/17",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/19",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/39/2022-03-31",
    )
