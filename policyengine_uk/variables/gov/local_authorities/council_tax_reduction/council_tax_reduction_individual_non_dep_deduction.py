from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._national_non_dependants import (
    household_head_family_is_pensioner,
    individual_non_dep_deduction,
)


class council_tax_reduction_individual_non_dep_deduction(Variable):
    value_type = float
    entity = Person
    label = "Individual Council Tax Reduction non-dependant deduction"
    documentation = (
        "The annual deduction for one person, using the England pensioner, "
        "Scottish or Welsh weekly scale. For a non-dependant in remunerative "
        "work, the formula selects the band containing their normal gross "
        "weekly income. It uses the couple's joint income for a claimant or "
        "partner of the non-dependant's family and includes each band's lower "
        "edge. It uses the lowest rate outside remunerative work and returns "
        "zero for an exempt person. English working-age local schemes have "
        "their own variables. This person-level value follows the scheme of "
        "the household head's family. Each applicant's award follows their "
        "own scheme."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "council_tax_reduction_individual_non_dep_deduction_eligible"
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/10",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/3",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/5",
        "https://www.legislation.gov.uk/wsi/2013/3029/regulation/10",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/48",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/6",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/90",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/10",
    )

    def formula(person, period, parameters):
        return individual_non_dep_deduction(
            person,
            period,
            parameters,
            household_head_family_is_pensioner(person, period),
        )
