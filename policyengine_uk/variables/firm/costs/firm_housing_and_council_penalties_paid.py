from policyengine_uk.model_api import *


class firm_housing_and_council_penalties_paid(Variable):
    value_type = float
    entity = Firm
    label = "Housing and council penalties, and sums owed to tenants the firm paid"
    documentation = (
        "An amount supplied by the firm, not a computed rule: civil penalties "
        "a council set up to a ceiling (housing offences, energy efficiency "
        "of let property, fly-tipping, waste receptacles) and sums a court or "
        "tribunal ordered the firm to pay as landlord (a deposit not "
        "protected in England and Wales, rent repayment orders). The law sets "
        "the sum case by case or only caps it, so no rate is applied and a "
        "maximum is not used. Leave out fixed penalties with their own rows, "
        "such as the Northern Ireland deposit penalty. A term of "
        "firm_penalties_and_awards through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/2004/34/section/249A",
        "https://www.legislation.gov.uk/ukpga/2004/34/section/214",
        "https://www.legislation.gov.uk/ukpga/2016/22/section/40",
    )
