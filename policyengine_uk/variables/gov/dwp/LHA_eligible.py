from policyengine_uk.model_api import *


class LHA_eligible(Variable):
    value_type = bool
    entity = BenUnit
    label = "Housing Benefit selects the LHA rent calculation"
    documentation = (
        "The flag holds where the benefit unit rents, no member lives in "
        "social housing, the household reports no houseboat, caravan or "
        "mobile home, and there is no substantial board and attendance "
        "determination. The model sets the accommodation check to pass "
        "when the type is unknown. LHA_cap provides the eligible rent on "
        "the LHA and board and attendance routes. The model omits other "
        "statutory exclusions, including hostels and certain tenancies. "
        "A supplied value is independent of housing_benefit_eligible."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13C",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13C",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/14C",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/14C",
    )

    def formula(benunit, period, parameters):
        renting = benunit("benunit_is_renting", period)
        anyone_in_social_housing = benunit.any(
            benunit.members("in_social_housing", period)
        )
        # A local authority determines no maximum rent (LHA) where the claim
        # relates to rent for "a houseboat, caravan or mobile home which he
        # occupies as his home" (SI 2006/213 and SI 2006/214 reg 13C(5)(d)(i);
        # Northern Ireland: SR 2006/405 and SR 2006/406 reg 14C(5)(d)(i)). For
        # a rent allowance outside the LHA, a council in Great Britain
        # normally uses a rent officer's determination (regs 14 and 13), and
        # in Northern Ireland the Housing Executive decides (NI regs 15 and
        # 14). The eligible rent starts from the resulting maximum rent,
        # subject to adjustments (reg 12C; NI reg 13B). LHA_cap handles
        # board and attendance. For the accommodation check, use the
        # household's recorded type for each of its benefit units.
        accommodation = benunit.value_from_first_person(
            benunit.members.household("accommodation_type", period)
        )
        mobile_home = accommodation == accommodation.possible_values.MOBILE
        board_and_attendance = benunit(
            "housing_benefit_board_and_attendance_determination", period
        )
        return (
            renting & ~anyone_in_social_housing & ~mobile_home & ~board_and_attendance
        )
