from policyengine_uk.model_api import *


class category_d_state_pension_assessed_conditions_met(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Assessed Category D State Pension non-financial conditions met"
    default_value = False
    documentation = (
        "An external assessment confirms prescribed residence, satisfaction "
        "or waiver of the claim requirement, legally effective payment "
        "commencement, survival and stable facts for all 52 modelled weeks. "
        "The residence test is at least 10 years within the prescribed 20-year "
        "window and ordinary residence at 80 or the qualifying later date. "
        "Residence is in Great Britain for a claim there. For a claim in Northern "
        "Ireland, nidirect gives the test as residence in the UK. "
        "The claim waiver requires ordinary residence in the place of claim on the 80th birthday "
        "and current receipt of another retirement pension; receipt need not "
        "have begun on that birthday. This is not an intention to claim or a "
        "calculated residence test. Full-year assessment requires attaining "
        "80 before the first payable week, in addition to the model's annual "
        "age guard. Selecting the mode also affirms its stated scope exclusions."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/1979/642/regulation/10",
        "https://www.legislation.gov.uk/nisr/1979/243/contents/made",
        "https://www.legislation.gov.uk/uksi/1987/1968/regulation/3",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/78",
    )
