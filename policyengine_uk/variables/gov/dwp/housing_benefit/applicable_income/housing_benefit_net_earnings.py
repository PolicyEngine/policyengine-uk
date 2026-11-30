from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._net_earnings import (
    person_net_earnings,
)


class housing_benefit_net_earnings(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit net earnings"
    documentation = (
        "Net earnings of the claimant and partner for Housing Benefit. The "
        "model adds non-negative employment income and self-employment profit "
        "and includes statutory sick, maternity and paternity pay. It deducts "
        "the earnings share of income tax before the Winter Fuel Payment "
        "charge, Class 1, 2 and 4 National Insurance and the allowed share of "
        "pension contributions (one half in law). It floors each person's "
        "result at zero. To allocate the annual tax liability, it divides "
        "earnings plus benefits "
        "in kind by the explicit raw income total, including benefits in "
        "kind, and caps the fraction at one. Benefits in kind enter the tax "
        "share only. The annual tax is a proxy for tax deducted from pay and "
        "the statutory notional tax on self-employed profits."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/35",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/36",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/38",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/39",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/35",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/36",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/39",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/40",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/32",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/33",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/35",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/36",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/33",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/34",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/37",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/38",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.means_test
        person = benunit.members
        net_earnings = person_net_earnings(
            person, period, p.pension_contribution_deduction_rate
        )
        # The claimant and partner: a child's or young person's earnings are
        # not the claimant's (reg 25(3); pension age reg 23(3)).
        claimant_or_partner = person("is_claimant_or_partner", period)
        return benunit.sum(net_earnings * claimant_or_partner)
