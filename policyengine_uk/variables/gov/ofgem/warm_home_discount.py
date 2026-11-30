from policyengine_uk.model_api import *


class warm_home_discount(Variable):
    value_type = float
    entity = Household
    label = "Warm Home Discount"
    documentation = (
        "Rebate an electricity supplier gives the household under the Warm "
        "Home Discount scheme in England and Wales, in the year containing "
        "the winter it is paid for. A household qualifies if any member "
        "receives a qualifying means-tested benefit. For winters 2022 to "
        "2023 through 2024 to 2025, Core Group 2 also requires the supplied "
        "high-energy-cost test to be met. Its tax credit route requires the "
        "supplied income test to be met too. The rebate is usually automatic, "
        "and the model uses would_receive_warm_home_discount to estimate "
        "receipt. Suppliers fund the rebate from their customers' "
        "bills, so it is not government spending, and it is not included in "
        "household_benefits or household_net_income. HBAI counts it as "
        "miscellaneous income, so it is included in "
        "hbai_household_net_income; miscellaneous_income excludes it. The model doesn't check "
        "the supplier or account-holder conditions. Scotland runs a "
        "separate scheme."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2026/389/contents/made",
        "https://www.gov.uk/the-warm-home-discount-scheme",
    )

    def formula(household, period, parameters):
        # September falls within each scheme year, including the years that
        # started after April.
        scheme_date = f"{period.start.year}-09-01"
        p = parameters(scheme_date).gov.ofgem.warm_home_discount
        country = household("country", period)
        countries = country.possible_values
        in_scheme_area = (country == countries.ENGLAND) | (country == countries.WALES)
        historical = p.historical_core_group_2
        if not (
            p.qualifying_benefits
            or historical.qualifying_benefits
            or historical.qualifying_tax_credits
        ):
            return household.empty_array()
        qualifies = False
        if p.qualifying_benefits:
            qualifies = add(household, period, p.qualifying_benefits) > 0
        if historical.qualifying_benefits or historical.qualifying_tax_credits:
            qualifies_for_core_group_2 = False
            if historical.qualifying_benefits:
                qualifies_for_core_group_2 = (
                    add(household, period, historical.qualifying_benefits) > 0
                )
            if historical.qualifying_tax_credits:
                benunit = household.simulation.populations["benunit"]
                receives_tax_credits = (
                    add(benunit, period, historical.qualifying_tax_credits) > 0
                )
                passes_income_test = benunit(
                    "meets_warm_home_discount_tax_credit_income_test", period
                )
                qualifies_for_core_group_2 = qualifies_for_core_group_2 | household.any(
                    benunit.project(receives_tax_credits & passes_income_test)
                )
            high_energy_costs = household(
                "meets_warm_home_discount_high_energy_cost_test", period
            )
            qualifies = qualifies | (qualifies_for_core_group_2 & high_energy_costs)
        receives_rebate = household("would_receive_warm_home_discount", period)
        return in_scheme_area * qualifies * receives_rebate * p.amount
