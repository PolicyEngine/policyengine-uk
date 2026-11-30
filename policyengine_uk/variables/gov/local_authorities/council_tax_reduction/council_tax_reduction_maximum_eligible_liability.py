from policyengine_uk.model_api import *


class council_tax_reduction_maximum_eligible_liability(Variable):
    value_type = float
    entity = Household
    label = "Household council tax liability before Council Tax Reduction"
    documentation = (
        "The household's annual council_tax amount after any discounts "
        "already reflected in that bill. The award calculation then applies "
        "the applicant's liability share, non-dependant deductions and "
        "the income test."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/79",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/47",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/4",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/2",
    )

    def formula(household, period, parameters):
        return household("council_tax", period)
