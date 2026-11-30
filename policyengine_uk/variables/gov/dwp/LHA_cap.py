from policyengine_uk.model_api import *


class LHA_cap(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit rent from the LHA calculation"
    documentation = (
        "The lower of the annual Housing Benefit Local Housing Allowance "
        "rate and the benefit unit's annual rent, which the model uses as "
        "cap rent. If housing_benefit_board_and_attendance_determination "
        "marks a substantial board and attendance determination, the model "
        "uses annual rent less the meals deduction, with a minimum of zero. "
        "This approximates the maximum rent outside the LHA rules."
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
        # Regulation 13C(5)(e) excludes substantial board and attendance
        # from LHA. Regulation 13(7) deducts the Schedule 1 amount when
        # the rent officer reports an ineligible charge for meals. The
        # model deducts meals from the benefit unit's rent.
        rent_officer_route = max_(
            0, rent - benunit("housing_benefit_meals_deduction", period)
        )
        return where(
            benunit("housing_benefit_board_and_attendance_determination", period),
            rent_officer_route,
            lha_route,
        )
