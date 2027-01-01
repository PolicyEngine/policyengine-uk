from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._net_earnings import (
    person_net_earnings,
    without_excluded_basic_income,
)


def qualifies_for_permitted_work(person, period):
    """Claimants and partners with a benefit or credits in Sch 4 para 10A(5)."""
    return person("is_claimant_or_partner", period) & (
        person("receives_limited_capability_for_work_credits", period)
        | (person("esa_contrib", period) > 0)
        | (person("incapacity_benefit", period) > 0)
        | (person("sda", period) > 0)
    )


def exempt_work(person, period, parameters):
    """Whose work is exempt, and whose by the higher limit (ESA reg 45(2), (4)
    and (9A)). As in the ESA work test, remove float32 noise without losing a
    penny of annual earnings."""
    work = parameters(period).gov.dwp.ESA.exempt_work
    earnings = np.round(person("esa_exempt_work_earnings", period).astype(float), 4)
    hours = person("esa_income_remunerative_work_hours", period)
    # Before April 2017 the higher route also needed a specified period
    # of work or LCWRA. Leave that assessment to the supplied amount.
    within_higher = (
        (period.start.year >= 2017)
        & (hours > 0)
        & (hours < work.hours_limit)
        & (earnings <= person("esa_exempt_work_higher_earnings_limit", period))
    )
    exempt = (earnings > 0) & ((earnings <= work.lower_earnings_limit) | within_higher)
    return exempt, within_higher


def has_work_not_found_exempt(benunit, period, parameters):
    """A claimant or partner with such a benefit or credits has pay that the
    calculation doesn't find exempt, such as supervised work."""
    person = benunit.members
    exempt, _ = exempt_work(person, period, parameters)
    return benunit.any(
        qualifies_for_permitted_work(person, period)
        & (person("esa_exempt_work_earnings", period) > 0)
        & ~exempt
    )


@without_excluded_basic_income()
def permitted_work_amount(benunit, period, parameters):
    """Working-age GB Sch 4 para 10A, before the net earnings cap."""
    person = benunit.members
    adult = person("is_claimant_or_partner", period)
    qualifying = qualifies_for_permitted_work(person, period)
    if not qualifying.any():
        return 0

    country = benunit.household("country", period)
    applies = (
        (country != country.possible_values.NORTHERN_IRELAND)
        & ~benunit("housing_benefit_pension_age_regulations_apply", period)
        & ~benunit("housing_benefit_on_passporting_benefit", period)
    )
    p = parameters(period)
    higher = person("esa_exempt_work_higher_earnings_limit", period)
    lower = p.gov.dwp.ESA.exempt_work.lower_earnings_limit
    exempt, within_higher = exempt_work(person, period, parameters)
    worker = qualifying & exempt
    if not worker.any():
        return 0

    # Para 10A(4), (7): one ceiling for the couple. Only £20/week
    # of the other member's earnings can fill it unless also exempt.
    ceiling = benunit.max(where(worker, where(within_higher, higher, lower), 0))
    means_test = p.gov.dwp.housing_benefit.means_test
    net = person_net_earnings(
        person,
        period,
        means_test.pension_contribution_deduction_rate,
        include_taxable_basic_income=p.gov.contrib.ubi_center.basic_income.interactions.include_in_taxable_income,
        use_reported_employment_tax=True,
        parameters=parameters,
    )
    available = benunit.sum(
        adult * where(exempt, net, min_(net, lower * WEEKS_IN_YEAR))
    )
    return where(applies, min_(available, ceiling * WEEKS_IN_YEAR), 0)


class housing_benefit_applied_standard_earnings_disregard(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit applied standard earnings disregard"
    documentation = (
        "Standard earnings disregard after any permitted-work replacement, "
        "before the separate additional and accommodation amounts. A positive "
        "pre-assessed permitted-work amount replaces the selected standard, "
        "except that a lone parent keeps a higher selected amount. Otherwise "
        "working-age GB claims keep the larger of the standard and the "
        "permitted-work amount calculated from the worker's own regulation "
        "8B credits, contributory ESA, Incapacity Benefit or Severe Disablement "
        "Allowance. The calculation uses average weekly earnings and requires "
        "positive hours for the higher limit from April 2017. The result "
        "is capped at net earnings. Both the general and savings-credit-only "
        "income calculations use this amount so that the additional disregard "
        "excludes every part of the applied standard."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/10A",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/45",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/5A",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/10A",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/5A",
    )

    def formula(benunit, period, parameters):
        net_earnings = max_(benunit("housing_benefit_net_earnings", period), 0)
        # Working age Sch 4 paras 3, 4, 7 and 10; pension age Sch 4 paras 2,
        # 4, 5 and 7. Other full-amount £20 routes are pre-assessed
        # (housing_benefit_special_earnings_disregard_eligible).
        standard = benunit("housing_benefit_special_earnings_disregard", period)
        # Working-age para 10A(2) / pension-age para 5A(2): replace the
        # ordinary amount, except for a higher lone-parent amount. The input
        # already applies the statutory work and partner-allocation limits.
        permitted = max_(benunit("housing_benefit_permitted_work_disregard", period), 0)
        assess = (permitted == 0) & (net_earnings > standard)
        if period.start.year >= 2015 and assess.any():
            calculated = permitted_work_amount(benunit, period, parameters)
            standard = where(
                assess,
                max_(standard, min_(net_earnings, calculated)),
                standard,
            )
        standard = where(
            permitted > 0,
            min_(
                net_earnings,
                max_(
                    permitted,
                    benunit("is_housing_benefit_lone_parent", period) * standard,
                ),
            ),
            standard,
        )
        return standard
