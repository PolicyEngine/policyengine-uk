from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input


class cost_of_living_support_payment(Variable):
    label = "Cost-of-living support payment"
    documentation = (
        "The household's Cost of Living Payments in the year: the "
        "means-tested payment to each of its qualifying benefit units, the "
        "disability payment to each of its qualifying members, and the "
        "pensioner payment to each member with a Winter Fuel Payment. Where "
        "the household's Winter Fuel Payment is entered without saying which "
        "member gets it, the household gets one full pensioner payment."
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
        "https://www.legislation.gov.uk/uksi/2022/813/regulation/2/made",
        "https://www.legislation.gov.uk/uksi/2023/549/regulation/2/made",
        "https://www.gov.uk/guidance/cost-of-living-payment#pensioner-cost-of-living-payment",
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
        if (
            supplied_input(household, "winter_fuel_allowance", period) is not None
            and supplied_input(household.members, "winter_fuel_payment", period) is None
        ):
            return unit_and_person_payments + pensioners.amount * on_pensioner_benefit
        members_payments = add(household, period, ["cost_of_living_pensioner_payment"])
        recipient_known = add(household, period, ["winter_fuel_payment"]) > 0
        pensioner_payments = where(recipient_known, members_payments, pensioners.amount)
        return unit_and_person_payments + pensioner_payments * on_pensioner_benefit
