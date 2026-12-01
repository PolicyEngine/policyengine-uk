from policyengine_uk.model_api import *


class LHA_cap(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit rent after the LHA or board-and-attendance adjustment"
    documentation = (
        "The lower of the annual Housing Benefit Local Housing Allowance "
        "rate and the benefit unit's annual rent, which the model uses as "
        "cap rent. If housing_benefit_board_and_attendance_determination "
        "marks a substantial board and attendance determination, the model "
        "uses the applicable claim-related or local reference rent when "
        "supplied. It deducts the Schedule 1 meals amount if that rent "
        "includes an ineligible meals charge. Without a notified rent, the "
        "model uses the benefit unit's annual rent less the meals deduction. "
        "Both calculations have a minimum of zero on this route."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13C",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/14",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/14D",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/14",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/14D",
    )

    def formula(benunit, period, parameters):
        rent = benunit("benunit_rent", period)
        # Regulation 13D(5) and (12) limits the LHA to cap rent. The model
        # uses the benefit unit's rent as cap rent.
        lha_route = min_(rent, benunit("housing_benefit_LHA_rate", period))
        # The applicable determination drives the meals deduction under
        # GB regulation 13(7) for working age and 13(5) for pension age,
        # and NI regulation 14(7) and 14(5), respectively.
        notified_rent = benunit("housing_benefit_notified_rent", period)
        has_notified_rent = notified_rent >= 0
        board_rent = where(has_notified_rent, notified_rent, rent)
        deduct_meals = ~has_notified_rent | benunit(
            "housing_benefit_notified_rent_includes_meals", period
        )
        meals = where(
            deduct_meals, benunit("housing_benefit_meals_deduction", period), 0
        )
        return where(
            benunit("housing_benefit_board_and_attendance_determination", period),
            max_(0, board_rent - meals),
            lha_route,
        )
