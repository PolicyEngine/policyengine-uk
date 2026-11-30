from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_applicant_or_partner,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._earnings import (
    working_age_unearned_income_tax,
)


class council_tax_reduction_working_age_unearned_income_tax(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age Council Tax Reduction tax on counted unearned income"
    documentation = (
        "Income tax of the applicant and partner on the taxable unearned "
        "income the model counts. It allocates the tax on pensions and "
        "taxable benefits after tax reductions and the tax on earnings, "
        "leaves out the share on the Scottish Carer Supplement, and adds "
        "the tax on taxable miscellaneous income. Welsh working-age claims "
        "without Universal Credit deduct this amount from unearned income "
        "(WSI 2013/3029 Sch 9 para 4)."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/4"

    def formula(benunit, period, parameters):
        person = benunit.members
        tax = working_age_unearned_income_tax(person, period, parameters)
        return benunit.sum(working_age_applicant_or_partner(person, period) * tax)
