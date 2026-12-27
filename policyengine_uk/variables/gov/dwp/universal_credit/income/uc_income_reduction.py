from policyengine_uk.model_api import *


class uc_income_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "reduction from income for Universal Credit"
    definition_period = YEAR
    unit = GBP
    defined_for = "is_uc_eligible"

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.means_test
        earned_income = benunit("uc_earned_income", period)
        earned_income_reduction = p.reduction_rate * earned_income
        unearned_income_reduction = benunit("uc_unearned_income", period)
        maximum_credit = benunit("uc_maximum_amount", period)
        total_reduction = earned_income_reduction + unearned_income_reduction
        annual = min_(maximum_credit, total_reduction)
        suspended = p.minimum_income_floor.suspended_months
        # Only a partial suspension needs two earnings calculations.
        if not 0 < suspended < MONTHS_IN_YEAR:
            return annual

        claimants = benunit.members("is_uc_assessed_claimant", period)
        actual = add_for_members(
            benunit, period, ["uc_individual_earned_income_before_mif"], claimants
        )
        with_floor = add_for_members(
            benunit, period, ["uc_individual_earned_income"], claimants
        )
        active = MONTHS_IN_YEAR - suspended
        allowance = benunit("uc_work_allowance", period)
        uplift = parameters(
            period
        ).gov.dwp.universal_credit.standard_allowance.temporary_increase
        base = (maximum_credit - uplift.amount * uplift.months) / MONTHS_IN_YEAR

        def award(earnings, months, uplift_months):
            tapered = p.reduction_rate * max_(0, earnings - allowance)
            monthly = (tapered + unearned_income_reduction) / MONTHS_IN_YEAR
            return uplift_months * max_(0, base + uplift.amount - monthly) + (
                months - uplift_months
            ) * max_(0, base - monthly)

        # Both the suspension and the temporary increase start the tax
        # year in force. In 2021-22 they overlap for April through July.
        overlap = min_(suspended, uplift.months)
        split = award(actual, suspended, overlap) + award(
            with_floor, active, uplift.months - overlap
        )
        # Subtracting the award leaves exactly nil when no month has one.
        # Adding up the monthly reductions could leave a fraction of a penny.
        return where(with_floor > actual, maximum_credit - split, annual)
