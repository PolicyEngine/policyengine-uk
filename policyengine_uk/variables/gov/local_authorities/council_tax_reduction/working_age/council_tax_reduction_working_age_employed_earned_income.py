from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_applicant_or_partner,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._earnings import (
    working_age_earnings,
)


class council_tax_reduction_working_age_employed_earned_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age Council Tax Reduction net employed earnings"
    documentation = (
        "Annual employment income and statutory sick, maternity and "
        "paternity pay of the applicant and partner without Universal "
        "Credit, after tax on employment and primary Class 1 contributions. "
        "The model deducts half the occupational and qualifying periodic "
        "personal pension contributions from pay. In Scotland this component sets "
        "the earnings threshold for the additional disregard from April "
        "2022. The component is zero on "
        "the Universal Credit route."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/50",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/35/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/3/paragraph/15",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/14",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/15",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/8/paragraph/18",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        _, employed = working_age_earnings(person, period, parameters)
        return benunit.sum(working_age_applicant_or_partner(person, period) * employed)
