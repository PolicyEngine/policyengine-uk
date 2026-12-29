from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import HALF_PENNY
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    awards_by_period,
)
from policyengine_uk.utils.supplied_inputs import supplied_input
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    ctr_applicant_is_uc_claimant,
)


class council_tax_reduction_uc_award_only_in_suspended_months(Variable):
    value_type = bool
    entity = BenUnit
    label = "Council Tax Reduction applicant has Universal Credit only while the income floor is suspended"
    documentation = (
        "Whether the Council Tax Reduction applicant or partner has an award "
        "of Universal Credit only because the minimum income floor is "
        "suspended for part of the year, as it was from April to July 2021. "
        "With the floor all year the family's income would use up the award. "
        "Such a family has no award once the floor applies again. A payment "
        "entered for the year doesn't depend on the floor, so it counts as an "
        "award for the whole year."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2021/807/regulation/2",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/62",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/9",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.means_test
        if not 0 < p.minimum_income_floor.suspended_months < MONTHS_IN_YEAR:
            return benunit.empty_array()
        claimants = benunit.members("is_uc_assessed_claimant", period)
        actual = add_for_members(
            benunit, period, ["uc_individual_earned_income_before_mif"], claimants
        )
        with_floor = add_for_members(
            benunit, period, ["uc_individual_earned_income"], claimants
        )
        reduction_with_floor = p.reduction_rate * max_(
            0, with_floor - benunit("uc_work_allowance", period)
        ) + benunit("uc_unearned_income", period)
        exhausted = reduction_with_floor >= benunit("uc_maximum_amount", period)
        # A course can end before the year does. Annual student income
        # cannot tell us whether an award survives once the floor returns.
        monthly = awards_by_period(benunit, period, parameters)
        if monthly is not None:
            known, awards = monthly
            active = awards[int(p.minimum_income_floor.suspended_months) :]
            exhausted = where(known, ~(active > HALF_PENNY).any(axis=0), exhausted)
        entered = supplied_input(benunit, "universal_credit", period)
        payment_entered = False if entered is None else entered > 0
        return (
            benunit("is_uc_entitled", period)
            & ctr_applicant_is_uc_claimant(benunit, period)
            & (with_floor > actual)
            & exhausted
            & np.logical_not(payment_entered)
        )
