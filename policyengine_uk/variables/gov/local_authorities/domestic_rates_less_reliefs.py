from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import _supplied_value, is_supplied_input
from policyengine_uk.variables.gov.local_authorities.housing_benefit_rate_rebate import (
    reported_rate_rebate,
)
from policyengine_uk.variables.gov.local_authorities.universal_credit_rate_relief_above_report import (
    reported_rates_support,
)


class domestic_rates_less_reliefs(Variable):
    value_type = float
    entity = Household
    label = "Domestic rates after reliefs"
    documentation = (
        "A Northern Ireland household's domestic rates bill (domestic_rates) "
        "after Disabled Person's Allowance, Rate Relief for people on "
        "Universal Credit and Lone Pensioner Allowance, and never below zero. "
        "Council Tax Reduction that a Northern Ireland household reports may "
        "be this same Rate Relief (policyengine-uk#2681), and "
        "household_benefits already counts it, so only the part of the relief "
        "above each family's own report comes off "
        "(universal_credit_rate_relief_above_report). Explicit Housing Benefit "
        "rate rebates reduce the bill only to the extent not already paid "
        "as supplied Housing Benefit. Unreported rebates and the older "
        "low-income rate relief are not calculated (SR 2007/203 and "
        "2007/204). The cap on a home's capital value (£400,000 from 1 April "
        "2009, SR 2009/77) isn't applied either: the model holds the bill, "
        "not the capital value, so a supplied bill should already reflect "
        "the cap."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/nisi/1977/2157/article/30A",
        "https://www.legislation.gov.uk/nisi/1977/2157/article/31A",
        "https://www.legislation.gov.uk/nisr/2007/184",
    )

    def formula(household, period, parameters):
        gross = household("domestic_rates", period)
        if period.start.year < 2007:
            return gross
        # A presumed adult child can instead be an earning partner. Keep
        # the original charge until the family roles are known.
        person = household.members
        roles = person("is_claimant_or_partner", period)
        adult = person("is_hbai_adult", period)
        if period.start.year >= 2017:
            # Rate Relief starts in 2017. The role of a qualifying young
            # person, such as somebody of 18 still at school, is clear:
            # Universal Credit pays their parent for them.
            adult = adult & ~person(
                "is_child_or_qualifying_young_person_for_universal_credit", period
            )
        if is_supplied_input(person, "is_claimant_or_partner", period, roles):
            ambiguous = household.any(adult & ~person.benunit.any(roles))
        else:
            ambiguous = household.any(adult & ~roles)
        bill = max_(gross, 0)
        rate_relief = add(
            household, period, ["universal_credit_rate_relief_above_report"]
        )
        reliefs = (
            household("domestic_rates_disabled_persons_allowance", period)
            + rate_relief
            + household("housing_benefit_rate_rebate", period)
            + household("lone_pensioner_allowance", period)
        )
        # Reliefs and reported support together never exceed the bill.
        # Keep the pre-abolition bill available under the switch.
        reported = reported_rates_support(household, period) + add(
            household, period, ["domestic_rates_support_removed"]
        )
        unsupported = max_(bill - reported, 0)
        # The full rebate reduces the base for Lone Pensioner Allowance.
        # Credit only the part not already paid in this family's income.
        benunit = household.simulation.populations["benunit"]
        rebate = reported_rate_rebate(benunit, period)
        benefit = _supplied_value(benunit, "housing_benefit", period)
        if benefit is not None:
            paid = min_(max_(benefit, 0), rebate)
            once = (benunit.members_position == 0) * benunit.project(paid)
            credited = household.sum(once)
            reliefs = max_(0, reliefs - credited)
            unsupported = max_(0, unsupported - credited)
        country = household("country", period)
        return where(
            country == country.possible_values.NORTHERN_IRELAND,
            where(
                ambiguous & (rate_relief > 0), gross, bill - min_(reliefs, unsupported)
            ),
            gross,
        )
