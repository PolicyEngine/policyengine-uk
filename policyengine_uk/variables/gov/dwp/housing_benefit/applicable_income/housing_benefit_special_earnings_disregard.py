from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._net_earnings import (
    person_net_earnings,
)


class housing_benefit_special_earnings_disregard(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Housing Benefit selected standard earnings disregard"
    documentation = (
        "Standard disregard selected before the additional/accommodation "
        "amounts: lone-parent precedence, otherwise the special amount for "
        "a qualifying family, otherwise the working-age carer allocation or "
        "the ordinary couple or single amount. The carer allocation uses the "
        "current recipient's earnings and up to the couple amount of an "
        "ordinary non-carer partner's earnings, within the special cap. "
        "It is a replacement, not £20 added to £5 or £10, and it is capped at "
        "the claimant's and partner's net earnings. This is the amount before "
        "permitted work: where housing_benefit_permitted_work_disregard is "
        "above zero, housing_benefit_applied_standard_earnings_disregard uses that "
        "amount in place of this one, keeping this amount only for a lone "
        "parent for whom it is higher (SI 2006/213 Sch 4 para 10A(2), SI "
        "2006/214 Sch 4 para 5A(2), SR 2006/405 Sch 5 para 10A(2) and SR "
        "2006/406 Sch 5 para 5A(2))."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.means_test.income_disregard
        return hb_standard_disregard(benunit, period, p, 0)

    def formula_2021(benunit, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.means_test
        person = benunit.members
        partners = person("is_claimant_or_partner", period)
        carers = partners & person("receives_carer_benefit", period)
        carer_route = (
            benunit.any(carers)
            & (benunit("carer_premium", period) > 0)
            & ~benunit("housing_benefit_pension_age_regulations_apply", period)
        )
        earnings = person_net_earnings(
            person, period, p.pension_contribution_deduction_rate
        )
        carer_earnings = benunit.sum(earnings * carers)
        other_earnings = benunit.sum(earnings * (partners & ~carers))
        special = p.income_disregard.special * WEEKS_IN_YEAR
        couple = p.income_disregard.couple * WEEKS_IN_YEAR
        carer_disregard = min_(special, carer_earnings + min_(other_earnings, couple))
        return hb_standard_disregard(
            benunit, period, p.income_disregard, carer_disregard * carer_route
        )


def hb_standard_disregard(benunit, period, p, carer_disregard):
    amount = select(
        [
            benunit("is_lone_parent", period),
            benunit("housing_benefit_special_earnings_disregard_eligible", period),
            carer_disregard > 0,
            benunit("is_couple", period),
        ],
        [
            p.lone_parent * WEEKS_IN_YEAR,
            p.special * WEEKS_IN_YEAR,
            carer_disregard,
            p.couple * WEEKS_IN_YEAR,
        ],
        default=p.single * WEEKS_IN_YEAR,
    )
    return min_(amount, benunit("housing_benefit_net_earnings", period))
