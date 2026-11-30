from policyengine_uk.model_api import *


class cost_of_living_support_payment(Variable):
    label = "Cost-of-living support payment"
    documentation = (
        "The household's Cost of Living Payments in the year: the "
        "means-tested payment to each of its qualifying benefit units, the "
        "disability payment to each of its qualifying members, and the "
        "pensioner increase to each Winter Fuel Payment. The increase follows "
        "the full or shared rate for each recipient. A supplied household "
        "award without person-level payments counts as one full-rate award."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ukpga/2022/38/section/1",
        "https://www.legislation.gov.uk/ukpga/2022/38/section/5",
        "https://www.legislation.gov.uk/ukpga/2023/7/section/1",
        "https://www.legislation.gov.uk/ukpga/2023/7/section/5",
        "https://www.legislation.gov.uk/uksi/2022/813/regulation/2/2022-09-19",
        "https://www.legislation.gov.uk/uksi/2023/549/regulation/2/2023-09-18",
    ]

    def formula(household, period, parameters):
        pensioners = parameters(period).gov.treasury.cost_of_living_support.pensioners
        unit_and_person_payments = add(
            household,
            period,
            [
                "cost_of_living_means_tested_payment",
                "cost_of_living_disability_payment",
            ],
        )
        if pensioners.amount == 0:
            return unit_and_person_payments
        on_pensioner_benefit = (
            add(household, period, pensioners.qualifying_benefits) > 0
        )
        paid = household.members("winter_fuel_payment", period) > 0
        recipients = household.sum(paid)
        on_relevant_benefit = household.members(
            "is_on_winter_fuel_payment_relevant_benefit", period
        )
        shared = household.project(recipients > 1) & ~on_relevant_benefit
        weighted_recipients = household.sum(
            paid * where(shared, pensioners.shared_rate, 1)
        )
        pensioner_payment = (
            on_pensioner_benefit
            * where(recipients > 0, weighted_recipients, 1)
            * pensioners.amount
        )
        return unit_and_person_payments + pensioner_payment
