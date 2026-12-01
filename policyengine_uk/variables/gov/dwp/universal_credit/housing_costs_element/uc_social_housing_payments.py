from policyengine_uk.model_api import *
from policyengine_uk.utils.lha import round_half_up


class uc_social_housing_payments(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit social housing payments before contributions"
    documentation = (
        "Annualised eligible rent and service charges on the social rented "
        "route, after any applicable under-occupation deduction. For statutory "
        "default joint liability in Northern Ireland, the rent allocation "
        "counts all listed people in the claim. An explicitly supplied rent "
        "amount or share takes precedence."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/34",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/35",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/36",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/2",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/33",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/34",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/35",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        liable = person("is_liable_for_household_rent", period)
        listed = person("is_claimant_or_partner", period) | person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        )
        listed_liable = benunit.sum(listed & liable)
        total_liable = benunit.value_from_first_person(person.household.sum(liable))
        joint_with_outsiders = (listed_liable > 0) & (total_liable > listed_liable)
        region = benunit.value_from_first_person(person.household("region", period))
        northern_ireland = region == region.possible_values.NORTHERN_IRELAND

        payments = benunit("uc_renter_relevant_payments", period)
        rent = benunit("benunit_rent", period)
        # A supplied claim amount or share can reflect an assessed allocation.
        simulation = benunit.simulation
        use_default_share = not any(
            period
            in simulation.get_holder(name).get_input_periods(simulation.branch_name)
            for name in (
                "share_of_household_rent",
                "personal_rent",
                "benunit_rent",
                "uc_renter_relevant_payments",
            )
        )
        # NI Schedule 4 paragraph 34(4) counts listed persons even if they
        # are not liable. The supplied charges already reflect this allocation.
        household_rent = benunit.value_from_first_person(
            person.household("rent", period)
        )
        ni_allocated_rent = household_rent * benunit.sum(listed) / max_(total_liable, 1)
        payments = where(
            northern_ireland & joint_with_outsiders & use_default_share,
            ni_allocated_rent + (payments - rent),
            payments,
        )

        actual = benunit.value_from_first_person(
            person.household("num_bedrooms", period)
        )
        excess = actual - benunit("LHA_allowed_bedrooms", period)
        rates = parameters(
            period
        ).gov.dwp.universal_credit.elements.housing.under_occupation
        rate = select(
            [excess == 1, excess >= 2], [rates.one_bedroom, rates.two_or_more_bedrooms]
        )
        exempt = benunit("uc_social_under_occupation_exempt", period)
        # GB paragraph 36(2) and NI paragraph 35(2) apply the deduction only
        # when every payer is listed. Round the monthly deduction to a penny.
        monthly_payments = round_half_up(payments.astype(np.float64) / MONTHS_IN_YEAR)
        deduction = round_half_up(monthly_payments * rate) * MONTHS_IN_YEAR
        return payments - where(joint_with_outsiders | exempt, 0, deduction)
