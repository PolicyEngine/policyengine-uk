from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import supplied_tax_input
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.variables.household.demographic.is_claimant_or_partner import (
    is_claimant_or_partner,
)
from policyengine_uk.utils.child_benefit import (
    child_benefit_charge_percentage,
    round_down_to_pounds,
)


class CB_HITC(Variable):
    value_type = float
    entity = Person
    label = "Child Benefit High-Income Tax Charge"
    documentation = (
        "The appropriate percentage of the Child Benefit received, charged on "
        "the partner with the higher adjusted net income. Section 681C(3) "
        "rounds down the Child Benefit total and the charge to whole pounds, "
        "and the percentage to a whole number."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 681C",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/681C",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 Part 10 Chapter 8",
            href="https://www.legislation.gov.uk/ukpga/2003/1/part/10/chapter/8",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 681B",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/681B",
        ),
    ]
    unit = GBP

    def formula(person, period, parameters):
        CB_received = round_down_to_pounds(person.benunit("child_benefit", period))
        hitc = parameters(period).gov.hmrc.income_tax.charges.CB_HITC
        income = person("adjusted_net_income", period)
        percentage = child_benefit_charge_percentage(
            income, hitc.phase_out_start, hitc.phase_out_end
        )
        liable = person("is_higher_earner", period)
        giving = person.benunit.any(person("relievable_investment_gifts", period) > 0)
        if (
            np.any(giving)
            and supplied_tax_input(person, "is_higher_earner", period) is None
        ):
            # s.681B compares partners only. Preserve the ordinary tie-breaks
            # and the existing assessment for every non-giving family.
            candidates = person("is_claimant_or_partner", period)
            supplied = supplied_tax_input(person, "is_claimant_or_partner", period)
            infer = np.ones(person.count, dtype=bool)
            if supplied is not None:
                # A role entered in another family leaves all roles here
                # false (#3350). Infer them only for the unmarked families.
                infer = ~person.benunit.any(candidates)
                if np.any(infer & giving):
                    candidates = where(
                        infer,
                        is_claimant_or_partner.formula(person, period, parameters),
                        candidates,
                    )
            if np.any(infer & giving):
                # Age alone can hide a partner. Without a couple flag, keep
                # the highest earner before investment relief (after Gift Aid).
                before = (
                    person("net_income", period)
                    - person("gift_aid_grossed_up", period)
                    - person("pension_contributions_relief", period)
                )
                top = (
                    rank_members(
                        person,
                        period,
                        np.ones(person.count, dtype=bool),
                        -np.rint(before.astype(np.float64) * 100),
                        person("child_benefit_reported", period) <= 0,
                        -person("age", period),
                    )
                    == 0
                )
                couple = person.benunit("is_married", period) | person.benunit(
                    "is_couple", period
                )
                candidates = candidates | (
                    infer
                    & (top | couple)
                    & person("is_hbai_adult", period)
                    & ~person("is_child_benefit_payable_for_person", period)
                )
            rank = rank_members(
                person,
                period,
                candidates,
                -np.rint(income.astype(np.float64) * 100),
                person("child_benefit_reported", period) <= 0,
                -person("age", period),
            )
            liable = where(giving, rank == 0, liable)
        return liable * round_down_to_pounds(percentage * CB_received)
