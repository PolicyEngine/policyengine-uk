from policyengine_uk.model_api import *
from policyengine_uk.utils.entries_for_one_year import entered_for


class blind_persons_allowance_from_claim(Variable):
    value_type = float
    entity = Person
    label = "Blind Person's Allowance worked out from a claim"
    documentation = (
        "The year's allowance for a person who is blind (is_blind) and claims "
        "it (claims_blind_persons_allowance), deducted from their income "
        "before Income Tax. It is nil for a person with an amount other than "
        "nil entered in blind_persons_allowance, which is used instead."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2007/3/section/38"
    unit = GBP

    def formula(person, period, parameters):
        claims = (
            entered_for(person, "claims_blind_persons_allowance", period)
            & person("is_blind", period)
            & (person("blind_persons_allowance", period) == 0)
        )
        allowances = parameters(period).gov.hmrc.income_tax.allowances
        return claims * allowances.blind_persons_allowance.amount
