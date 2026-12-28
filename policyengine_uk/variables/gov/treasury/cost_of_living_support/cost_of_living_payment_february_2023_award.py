from policyengine_uk.model_api import *


class CostOfLivingPaymentFebruary2023Award(Enum):
    NOT_ENTERED = "Not entered"
    HAD_AWARD = "Had an award"
    HAD_NO_AWARD = "Had no award"


class cost_of_living_payment_february_2023_award(Variable):
    value_type = Enum
    possible_values = CostOfLivingPaymentFebruary2023Award
    default_value = CostOfLivingPaymentFebruary2023Award.NOT_ENTERED
    entity = BenUnit
    definition_period = YEAR
    label = "Award in the month to 25 February 2023 for the Cost of Living Payment"
    documentation = (
        "Whether the benefit unit had an award of Universal Credit, Pension "
        "Credit, income-based JSA, income-related ESA, Income Support, Child "
        "Tax Credit or Working Tax Credit in the month ending on 25 February "
        "2023, the qualifying period of the first 2023-24 means-tested Cost "
        "of Living Payment (£301). An award of £0 doesn't count: Universal "
        "Credit and the other benefits must come to at least a penny, and a "
        "tax credit must have been paid. For Universal Credit, the assessment "
        "period has to end in that month. Enter it for 2023: an entry for "
        "any other year changes nothing. HAD_AWARD pays the £301 whether or "
        "not the unit has an award in 2023-24. HAD_NO_AWARD leaves it out. "
        "NOT_ENTERED, the default, assumes that a unit with an award in "
        "2023-24 had one in February 2023 too, and that a unit without one "
        "did not. The other two payments (£300 and £299) follow the award "
        "for 2023-24 in every case."
    )
    reference = [
        "https://www.legislation.gov.uk/ukpga/2023/7/section/1",
        "https://www.legislation.gov.uk/ukpga/2023/7/section/2",
        "https://www.legislation.gov.uk/ukpga/2023/7/section/3",
        "https://www.legislation.gov.uk/uksi/2023/361/made",
    ]

    def formula(benunit, period, parameters):
        # An entry for another year must not carry over into this one.
        return benunit.filled_array(CostOfLivingPaymentFebruary2023Award.NOT_ENTERED)
