from policyengine_uk.model_api import *


class housing_benefit_widowed_parents_allowance_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Widowed Parent's Allowance counted for Housing Benefit"
    documentation = (
        "Annual Widowed Parent's Allowance counted in the general Housing "
        "Benefit income assessment. The model takes up to £15 a week off each "
        "award of the claimant or partner. The working-age regulations cap "
        "the combined disregard for specified widowhood payments, persecution "
        "pensions and student income at £20 a week. In Great Britain it also "
        "includes specified war pensions and armed forces compensation. The "
        "model applies the £15 amount separately. The Savings Credit-only calculation instead "
        "starts with the Pension Credit income assessment."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/16",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/5/paragraph/7",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/15",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/34",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/6/paragraph/17",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/6/paragraph/35",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/6/paragraph/8",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.means_test
        person = benunit.members
        counted = max_(
            person("widowed_parents_allowance", period)
            - p.widowed_parents_allowance_disregard * WEEKS_IN_YEAR,
            0,
        )
        return benunit.sum(counted * person("is_claimant_or_partner", period))
