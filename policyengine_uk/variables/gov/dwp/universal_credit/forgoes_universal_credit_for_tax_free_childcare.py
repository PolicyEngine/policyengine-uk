from policyengine_uk.model_api import *
from policyengine_uk.programs import budget_programs, budget_variables_in_effect
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.scottish_child_payment import annual_scottish_child_payment
from policyengine_uk.variables.gov.hmrc.tax_free_childcare._top_up import (
    UNIVERSAL_CREDIT_AWARDS,
    declares_for_part_of_year,
    is_entered_as_disabled,
)
from policyengine_uk.variables.gov.hmrc.tax_free_childcare.conditions.tax_free_childcare_child_share_of_year import (
    share_of_year_scheme_is_open,
)

# Legacy awards a Universal Credit claim ends (SI 2014/1230 regs 8 and 46).
# A family receiving one, until DWP closes it, keeps today's claim: not
# claiming would keep that award as well as Tax-Free Childcare, which this
# comparison does not weigh. Income-related ESA counts only while some of
# the year is payable (esa_income_payable_share): its abolition ends the
# award whether or not the family claims (SI 2025/1148 art. 3A).
LEGACY_AWARDS = (
    "child_tax_credit_reported",
    "working_tax_credit_reported",
    "housing_benefit_reported",
    "income_support_reported",
    "jsa_income_reported",
)
# Benefits that household_benefits counts but the comparison leaves out: the
# top-up, which is added for the family that is deciding, and public services,
# which no claim changes and which are shared out over the whole population.
NOT_COMPARED = {"tax_free_childcare"} | {
    term.variable for term in budget_programs() if term.kind == "public_service"
}


def benefits_less_income_tax(homes, name, period, parameters, forgoes):
    """Each home's benefits other than Tax-Free Childcare, less its income tax
    (for the winter fuel payment charge), when the families where ``forgoes``
    is true take no Universal Credit and the others claim it. Then its Warm
    Home Discount on the same choice, which is outside household net income.

    It is worked out in a branch of ``homes`` (utils.household_subset) with
    that choice as its input, so nothing in it waits on the choice being made.
    Debts are owed on either choice, so no deductions come out of the award.
    """
    simulation = homes.simulation
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name)
    try:
        benunit = branch.populations["benunit"]
        choice = benunit.any(homes.take(forgoes))
        branch.set_input(
            "forgoes_universal_credit_for_tax_free_childcare", period, choice
        )
        branch.set_input(
            "uc_award_carries_deductions", period, np.zeros(benunit.count, dtype=bool)
        )
        household = branch.populations["household"]
        benefits = [
            benefit
            for benefit in budget_variables_in_effect("benefit", parameters(period))
            if benefit not in NOT_COMPARED
        ]
        # In double precision, so that a sum of many amounts keeps its pennies.
        total = -np.asarray(add(household, period, ["income_tax"]), dtype=np.float64)
        for benefit in benefits:
            total = total + add(household, period, [benefit])
        discount = household("warm_home_discount", period)
        return [homes.expand(household.project(x)) for x in (total, discount)]
    finally:
        del simulation.branches[name]


def scottish_child_payment_from_claim(benunit, period, parameters):
    """The Scottish Child Payment that a Universal Credit award qualifies the
    family's children for. It is built from the payment's own conditions,
    since scottish_child_payment reads universal_credit."""
    p = parameters(period).gov.social_security_scotland.scottish_child_payment
    person = benunit.members
    in_scotland = person.household("country", period).decode_to_str() == "SCOTLAND"
    payment = (
        annual_scottish_child_payment(p, person("age", period))
        * in_scotland
        * person("is_scp_eligible_child", period)
        * person("would_claim_scp", period)
    )
    return benunit.sum(payment) * p.qualifying_benefits.universal_credit


def top_up_without_disability_benefits(person, period, parameters):
    """The top-up on a whole year of declarations if no disability benefit made
    a child disabled: tax_free_childcare_without_universal_credit with the
    ordinary limit and the ordinary share of the year."""
    limit = parameters(period).gov.hmrc.tax_free_childcare.contribution
    entered = is_entered_as_disabled(person, period)
    top_up = person("tax_free_childcare_without_universal_credit", period)
    share = person("tax_free_childcare_child_share_of_year", period)
    ordinary_share = share_of_year_scheme_is_open(person, period, parameters, entered)
    # A child with no open day has the whole year if a caller says it qualifies.
    ordinary_share = where(share > 0, ordinary_share, 1)
    whole_year = top_up / where(share > 0, share, 1)
    ordinary_limit = where(entered, limit.disabled_child, limit.standard_child)
    return min_(whole_year, ordinary_limit) * ordinary_share


def award_lost_to_national_insurance_cuts(benunit, period, parameters):
    """How much less Universal Credit the family has by law than the model works
    out, because National Insurance was cut during 2022-23 and 2023-24 and the
    model charges April's rates for the whole year. The award falls by the
    taper on what each claimant's earnings gain."""
    gov = parameters(period).gov
    means_test = gov.dwp.universal_credit.means_test
    cut = means_test.national_insurance_cut_in_year
    person = benunit.members
    earnings = max_(person("employment_income", period), 0) + max_(
        person("self_employment_income", period), 0
    )
    schedule = gov.hmrc.national_insurance.class_1.employee_scale
    above = earnings - schedule.thresholds[1] * WEEKS_IN_YEAR
    gained = where(above > 0, cut.amount + cut.rate * above, 0)
    claimants = person("is_uc_claimant", period)
    return benunit.sum(gained * claimants) * means_test.reduction_rate


class forgoes_universal_credit_for_tax_free_childcare(Variable):
    value_type = bool
    entity = BenUnit
    label = "Forgoes Universal Credit for Tax-Free Childcare"
    documentation = (
        "Whether a family that would claim Universal Credit takes Tax-Free "
        "Childcare instead. It does if the top-up it would get "
        "(tax_free_childcare_without_universal_credit) is worth more than its "
        "award, and also leaves its household with more than the claim does "
        "once everything else that the choice changes in household net income "
        "is counted: the Scottish Child Payment, the means-tested Cost of "
        "Living Payments, Winter Heating Payment and other benefits that an "
        "award brings, and the Childcare Grant that a declaration for "
        "Tax-Free Childcare takes away. Universal Credit is paid only on a "
        "claim, and any award ends Tax-Free Childcare, so a family better "
        "off with the top-up does not claim. The award is taken before "
        "deductions, which repay debts the family owes either way. Two rules "
        "settle close calls. A family whose top-up beats its award and "
        "Scottish Child Payment even if no disability benefit makes a child "
        "disabled takes the top-up unless the claim leads by more than the "
        "model may overstate the award: National Insurance was cut during "
        "2022-23 and 2023-24, and the model charges April's rates all year. "
        "It also takes it if the award is so small that the cut may have ended "
        "it in some months, with the payments that hang on those months. "
        "Any other family keeps the claim if the Warm Home Discount it would "
        "lose, which is outside household net income, is worth at least what "
        "it would gain. "
        "Families of one household that have the choice make it one after "
        "another. A family that entered part of the year's declaration "
        "periods, which have no dates, compares a whole year's top-up with "
        "its award and Scottish Child Payment only. A family with a legacy award a "
        "claim would end keeps its claim. A family that forgoes the award "
        "gets none (universal_credit_pre_benefit_cap); "
        "claims_universal_credit, which other rules read, is unchanged."
    )
    definition_period = YEAR
    defined_for = "claims_universal_credit"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/5/section/1",
        "https://www.legislation.gov.uk/ukpga/2014/28/section/11",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.hmrc.tax_free_childcare
        forgoes = np.zeros(benunit.count, dtype=bool)
        if not any(
            program in UNIVERSAL_CREDIT_AWARDS for program in p.disqualifying_benefits
        ):
            # Universal Credit no longer ends Tax-Free Childcare.
            return forgoes
        award = benunit("uc_maximum_amount", period) - benunit(
            "uc_income_reduction", period
        )
        person = benunit.members
        top_up = add(benunit, period, ["tax_free_childcare_without_universal_credit"])
        esa_payable = person("esa_income_payable_share", period) > 0
        esa_award = benunit.sum(person("esa_income_reported", period) * esa_payable)
        legacy = (add(benunit, period, LEGACY_AWARDS) > 0) | (esa_award > 0)
        keeps_no_legacy_award = ~legacy | benunit("legacy_benefits_closed", period)
        has_choice = (
            benunit("claims_universal_credit", period)
            & keeps_no_legacy_award
            & (award > 0)
            & (top_up > award)
        )
        part_of_year = declares_for_part_of_year(benunit, period, parameters)
        scp = scottish_child_payment_from_claim(benunit, period, parameters)
        forgoes = has_choice & part_of_year & (top_up > award + scp)
        undecided = has_choice & ~part_of_year
        beats_award_without_benefits = (
            benunit.sum(top_up_without_disability_benefits(person, period, parameters))
            > award + scp
        )
        overstated = award_lost_to_national_insurance_cuts(benunit, period, parameters)
        # At most the whole of that falls in the months after the last cut. An
        # award whose share of those months is no larger may end in them.
        cut = parameters(
            period
        ).gov.dwp.universal_credit.means_test.national_insurance_cut_in_year
        may_end_in_the_year = award <= overstated * (
            MONTHS_IN_YEAR / cut.months_after_last_cut
        )
        home = benunit.value_from_first_person(person.household.members_entity_id)
        while undecided.any():
            # One family in each home decides at a time, with the others' choice
            # held: some payments are the home's, not a family's.
            waiting = np.flatnonzero(undecided)
            _, first = np.unique(home[waiting], return_index=True)
            deciding = np.zeros(benunit.count, dtype=bool)
            deciding[waiting[first]] = True
            with household_subset(
                benunit.simulation,
                "universal_credit_or_tax_free_childcare",
                benunit.project(deciding),
            ) as homes:
                (with_claim, discount), (without_claim, discount_left) = (
                    [
                        benunit.value_from_first_person(amount)
                        for amount in benefits_less_income_tax(
                            homes, name, period, parameters, benunit.project(choice)
                        )
                    ]
                    for name, choice in (
                        ("claims_universal_credit_award", forgoes),
                        ("takes_tax_free_childcare", forgoes | deciding),
                    )
                )
            gain = np.round(top_up + without_claim - with_claim, 2)
            takes_top_up = where(
                beats_award_without_benefits,
                (gain + overstated > 0) | may_end_in_the_year,
                gain > max_(discount - discount_left, 0),
            )
            forgoes = forgoes | (deciding & takes_top_up)
            undecided = undecided & ~deciding
        return forgoes
