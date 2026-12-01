from policyengine_uk.model_api import *


class warm_home_discount(Variable):
    value_type = float
    entity = Household
    label = "Warm Home Discount"
    documentation = (
        "Rebate an electricity supplier gives the household under the Warm "
        "Home Discount scheme in England and Wales, in the year containing "
        "the winter it is paid for. The model checks qualifying benefit receipt "
        "for a named electricity customer or their co-resident partner when "
        "account information is supplied. Otherwise it estimates receipt "
        "conditional on a benefit recipient meeting the customer requirements. "
        "The receipt draw estimates delivery. Suppliers fund the rebate from their customers' "
        "bills, so it is not government spending, and it is not included in "
        "household_benefits or household_net_income. HBAI counts it as "
        "miscellaneous income, so it is included in "
        "hbai_household_net_income, and miscellaneous_income excludes it. The "
        "estimate assumes a participating supplier and the required property and "
        "residence conditions. It covers the England and Wales scheme."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2022/772/regulation/8/2025-07-31",
        "https://www.legislation.gov.uk/uksi/2026/389/regulation/9/made",
        "https://www.gov.uk/the-warm-home-discount-scheme",
    )

    def formula(household, period, parameters):
        p = parameters(period).gov.ofgem.warm_home_discount
        country = household("country", period)
        countries = country.possible_values
        in_scheme_area = (country == countries.ENGLAND) | (country == countries.WALES)
        benefits = p.qualifying_benefits
        if len(benefits) == 0:
            return household.empty_array()
        person = household.members
        claimant_or_partner = person("is_claimant_or_partner", period)
        customer_or_partner = person("warm_home_discount_customer_or_partner", period)
        on_qualifying_benefit = person.empty_array().astype(bool)
        for benefit in benefits:
            variable = person.entity.get_variable(benefit)
            if variable.entity == BenUnit:
                on_qualifying_benefit |= claimant_or_partner & (
                    person.benunit(benefit, period) > 0
                )
            else:
                on_qualifying_benefit |= person(benefit, period) > 0
        receives_benefit = household.any(customer_or_partner & on_qualifying_benefit)
        receives_rebate = household("would_receive_warm_home_discount", period)
        return in_scheme_area * receives_benefit * receives_rebate * p.amount
