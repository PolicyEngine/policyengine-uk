from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_input
from policyengine_uk.utils.winter_heating import attains_after_qualifying_week


class cost_of_living_pensioner_payment(Variable):
    label = "Pensioner cost-of-living payment"
    documentation = (
        "The Pensioner Cost of Living Payment to the person in the year. The "
        "regulations add it to each person's Winter Fuel Payment: £300 to a "
        "full payment and £150 to a shared one. Entered awards take "
        "precedence over the annual proxy for qualifying-week benefit receipt. "
        "A single positive entry gives a full increase. "
        "The model doesn't cover care homes, "
        "whose residents had the smaller amounts even without another recipient."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2022/813/regulation/2/made",
        "https://www.legislation.gov.uk/uksi/2023/549/regulation/2/made",
        "https://www.legislation.gov.uk/nisr/2022/215/regulation/2/made",
        "https://www.legislation.gov.uk/nisr/2023/85/regulation/2/made",
        "https://www.legislation.gov.uk/uksi/2000/729/regulation/2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.treasury.cost_of_living_support.pensioners
        if p.amount == 0:
            return person.empty_array()
        household = person.simulation.get_population("households")
        allowance = supplied_input(household, "winter_fuel_allowance", period)
        if allowance is not None:
            if supplied_input(person, "winter_fuel_payment", period) is None:
                # No recipient identified. The household counts the award once.
                return person.empty_array()
        award = person("winter_fuel_payment", period)
        paid = award > 0
        if allowance is not None:
            paid &= person.household("winter_fuel_allowance", period) > 0
        lives_with_another = person.household.sum(paid) > 1
        shares = lives_with_another & ~person(
            "is_on_winter_fuel_payment_relevant_benefit", period
        )
        if is_supplied_input(person, "winter_fuel_payment", period, award):
            # Annual benefit receipt can predate the qualifying week. £200
            # is full below 80 but shared at 80 with a younger recipient.
            fuel = parameters(period).gov.dwp.winter_fuel_payment
            age = fuel.eligibility.higher_age_requirement
            older = (person("age", period) >= age) & ~attains_after_qualifying_week(
                person, period, age
            )
            amount = fuel.amount
            shared_award = (award == amount.lower_shared) | (
                award == amount.higher_shared_with_80_or_over
            )
            mixed_age = older & person.household.any(paid & ~older)
            shares = select(
                [shared_award, award == amount.higher, award == amount.lower],
                # A lone entry may omit the other half of a shared award.
                [lives_with_another, False, mixed_age],
                default=shares,
            )
        return paid * p.amount * where(shares, p.shared_fraction, 1)
