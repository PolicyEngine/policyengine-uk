from policyengine_uk.model_api import *


class UCTransitionalAwardStatus(Enum):
    IN_PAYMENT = "Award in payment"
    NO_AWARD_BECAUSE_OF_EARNINGS = "No award, because earned income is too high"
    ENDED = "Award ended for another reason"


class uc_transitional_award_status(Variable):
    value_type = Enum
    possible_values = UCTransitionalAwardStatus
    default_value = UCTransitionalAwardStatus.IN_PAYMENT
    entity = BenUnit
    definition_period = MONTH
    label = "Status of a Universal Credit award with transitional protection"
    documentation = (
        "Whether there is an award for the assessment period that starts in "
        "this month. Use NO_AWARD_BECAUSE_OF_EARNINGS for each monthly period "
        "in which earned income leaves less than a penny to pay. A new award "
        "keeps its protection after up to three such periods, counting the "
        "one in which the old award would have paid nothing. The model "
        "assumes that the new award keeps the old monthly dates. ENDED "
        "covers any other reason, and ends protection for good."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/57",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/58",
    )

    def formula(benunit, period, parameters):
        # Suppress automatic carry-over of a different period's fact.
        return benunit.filled_array(UCTransitionalAwardStatus.IN_PAYMENT)
