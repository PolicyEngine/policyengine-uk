from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_childcare_charges import uc_childcare_charges


class uc_childcare_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit childcare element"
    documentation = (
        "The share of childcare charges that Universal Credit pays, up to a "
        "maximum. Only charges for a child the claimants are responsible for "
        "count, until the 1 September after the child's 16th birthday, and "
        "those entered for a claimant or partner. A foster child's don't."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/33",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/34",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/4",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/34",
    )
    defined_for = "uc_childcare_element_claimed"

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.elements.childcare
        covered_expenses = uc_childcare_charges(benunit, period) * p.coverage_rate
        max_childcare = benunit("uc_maximum_childcare_element_amount", period)
        return min_(max_childcare, covered_expenses)
