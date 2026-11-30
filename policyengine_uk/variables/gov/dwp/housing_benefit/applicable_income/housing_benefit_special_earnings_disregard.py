from policyengine_uk.model_api import *


class housing_benefit_special_earnings_disregard(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Housing Benefit selected standard earnings disregard"
    documentation = (
        "Annual standard earnings disregard before permitted work, the "
        "additional disregard and accommodation. Apply the lone-parent "
        "amount, the applicable full disability amount, the carer or "
        "specified occupation rules, or the ordinary couple or single "
        "amount. Each amount is limited to net earnings."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5",
        "https://assets.publishing.service.gov.uk/media/5a7c431bed915d7d70d1dab0/hbgm-bp2-assessment-of-income.pdf",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.means_test.income_disregard
        person = benunit.members
        member = person("is_claimant_or_partner", period)
        couple = benunit("is_couple", period)
        pension_age = benunit("housing_benefit_pension_age_regulations_apply", period)
        net = max_(benunit("housing_benefit_net_earnings", period), 0)
        special = p.special * WEEKS_IN_YEAR
        ordinary = where(couple, p.couple, p.single) * WEEKS_IN_YEAR
        full = benunit("housing_benefit_special_earnings_disregard_eligible", period)

        continuation = person("housing_benefit_carer_disregard_continues", period)
        carers = member & (
            person("is_entitled_to_carer_benefit", period) | continuation
        )
        has_carer = benunit.any(carers) & (
            (benunit("carer_premium", period) > 0) | benunit.any(member & continuation)
        )
        occupation = max_(
            person("housing_benefit_special_occupation_earnings", period), 0
        )
        if not (has_carer.any() or occupation.any()):
            return min_(
                net,
                select(
                    [benunit("is_lone_parent", period), full],
                    [p.lone_parent * WEEKS_IN_YEAR, special],
                    default=ordinary,
                ),
            )

        individual = person("housing_benefit_person_net_earnings", period) * member
        occupation = min_(individual, occupation)
        qualifying_occupation = benunit.sum(occupation)
        # Working-age paragraphs 8 and 9 limit ordinary earnings separately.
        top_up = benunit.sum(min_(individual - occupation, benunit.project(ordinary)))
        occupation_amount = where(pension_age, net, qualifying_occupation + top_up)
        # Working-age paragraphs 5 and 6 restrict the other member's slice.
        # Pension-age paragraph 4 allows the couple's earnings (DWP P2.159).
        carer_earnings = where(couple, benunit.sum(individual * carers), net)
        non_carer_cap = where(
            benunit.any((occupation > 0) & ~carers),
            special,
            p.couple * WEEKS_IN_YEAR,
        )
        partner_earnings = min_(max_(0, net - carer_earnings), non_carer_cap)
        carer_amount = where(pension_age, special, carer_earnings + partner_earnings)

        return min_(
            net,
            select(
                [
                    benunit("is_lone_parent", period),
                    full,
                    has_carer,
                    qualifying_occupation > 0,
                ],
                [
                    p.lone_parent * WEEKS_IN_YEAR,
                    special,
                    min_(special, carer_amount),
                    min_(special, occupation_amount),
                ],
                default=ordinary,
            ),
        )
