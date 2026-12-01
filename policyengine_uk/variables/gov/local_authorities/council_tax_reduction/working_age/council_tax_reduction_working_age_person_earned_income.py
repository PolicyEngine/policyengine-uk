from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_applicant_or_partner,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._earnings import (
    working_age_earnings,
)


class council_tax_reduction_working_age_person_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Working-age Council Tax Reduction net earned income (person)"
    documentation = (
        "An applicant's or partner's annual net earnings for a working-age "
        "Council Tax Reduction claim in Scotland or Wales, before earnings "
        "disregards. With Universal Credit, the model uses the award's earned "
        "income in Wales, including any minimum income floor. For Scotland "
        "it starts from earnings before the floor and removes net taxable "
        "miscellaneous income. Without Universal Credit, the model deducts "
        "employment tax and primary Class 1 contributions from pay. It "
        "deducts notional basic-rate tax and Class 4 contributions from "
        "trading profits, together with payable Class 2 contributions "
        "through 2023–24. Notional tax uses the applicant's tapered "
        "Personal Allowance, including the Marriage Allowance donor's "
        "reduction in Wales. From April 2017 the Welsh calculation also uses "
        "the Blind Person's Allowance, the statutory Marriage Allowance tax "
        "reduction and any supplied Married Couple's Allowance reduction. "
        "The model deducts half the qualifying pension contributions and "
        "counts only the applicant's or partner's earnings."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/49",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/50",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/51",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/37",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/38",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/9",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/15",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/24",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/25",
        "https://www.legislation.gov.uk/wsi/2017/46/regulation/1/made",
        "https://www.legislation.gov.uk/wsi/2017/46/regulation/5/made",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/35",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/38",
        "https://www.legislation.gov.uk/ukpga/2007/3/part/3/chapter/3",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/55B",
    )

    def formula(person, period, parameters):
        net, _ = working_age_earnings(person, period, parameters)
        return working_age_applicant_or_partner(person, period) * net
