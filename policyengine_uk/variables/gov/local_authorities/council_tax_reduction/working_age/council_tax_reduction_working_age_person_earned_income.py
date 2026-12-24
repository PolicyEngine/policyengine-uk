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
    label = "Working-age council tax reduction net earned income (person)"
    documentation = (
        "An applicant's or partner's annual net earnings for a working-age "
        "council tax reduction claim in Scotland or Wales and for the "
        "Schedule 7 disregard in Merton, Newham and Kingston upon Thames. "
        "Only income tax and National Insurance on the employment or trade "
        "come off earnings. For paragraph 52(3) in the three London schemes "
        "the model estimates tax on pay as the extra income tax the pay "
        "causes, as in the income assessment. "
        "With Universal Credit, Wales uses the Universal "
        "Credit earned income the award is based on, after the minimum income "
        "floor, as Scotland did before April 2022. Since then Scotland has "
        "used the Universal Credit measure without the floor. "
        "Without Universal Credit, self-employed profit is reduced by the "
        "schemes' notional basic-rate tax and Class 4 (and, before April "
        "2024, Class 2) contributions. The London schemes apply personal "
        "reliefs to the trade's own profits. The schemes deduct half of "
        "pension contributions. Children's and other members' "
        "earnings do not count."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/26/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/49",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/50",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/9",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/15",
        "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
        "https://www.kingston.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%202026%20-%202027.pdf",
    )

    def formula(person, period, parameters):
        net, _ = working_age_earnings(person, period, parameters)
        return working_age_applicant_or_partner(person, period) * net
