from contextlib import contextmanager

from policyengine_uk.model_api import *
from policyengine_uk.utils.household_subset import (
    WHOLE_POPULATION,
    household_subset,
)
from policyengine_uk.utils.supplied_inputs import (
    _is_model_value,
    stored_supplied_value,
)
from policyengine_uk.utils.uc_award_periods import averaged_over_the_year
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_supported_scheme,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_joint_liability_share import (
    is_full_time_ctr_student,
    is_student_excluded_from_council_tax_reduction,
)


def _select_council_tax_benefit(
    claimant, supported, simulated, reported_claim, not_claiming
):
    """Select the same final branch for awards and source diagnostics."""
    return where(claimant, where(supported, simulated, reported_claim), not_claiming)


def _inputs_changed_since_built(simulation, baseline, period):
    """The inputs ``simulation`` reads that its current-law copy was not given,
    such as the pay a marginal rate or a gain to work is measured at. Values
    the model stored itself (``set_model_value``) are the reform's, not inputs."""
    changed = {}
    # The nearest branch comes first, and its input is the one read.
    for branch in simulation._get_visible_branch_names():
        for name, stored_on, when in tuple(simulation._user_input_keys):
            if (
                stored_on != branch
                or (name, when) in changed
                or when.start.year > period.start.year
                or name not in baseline.tax_benefit_system.variables
            ):
                continue
            values = stored_supplied_value(simulation.get_holder(name), when, branch)
            if values is not None and not _is_model_value(
                simulation, (name, branch, when), values
            ):
                changed[name, when] = values

    def given_to_current_law(name, when, values):
        # A value it only calculated can change with the other inputs.
        held = stored_supplied_value(
            baseline.get_holder(name), when, baseline.branch_name
        )
        return held is not None and np.array_equal(held, values)

    changed = {
        (name, when): values
        for (name, when), values in changed.items()
        if not given_to_current_law(name, when, values)
    }
    # Pay after any labour supply response, which marginal rates enter as pay.
    pay = simulation.calculate("employment_income", period)
    if not np.array_equal(pay, baseline.calculate("employment_income", period)):
        changed["employment_income", period] = np.asarray(pay)
    return changed


@contextmanager
def _current_law_on_the_same_inputs(simulation, period, people):
    """Current law for the households of ``people``, on the inputs
    ``simulation`` has now. A difference between the two is then an effect of
    the reform's rules, not of pay that was changed to measure something."""
    baseline = simulation.current_law_simulation()
    changed = _inputs_changed_since_built(simulation, baseline, period)
    with household_subset(
        baseline, "council_tax_benefit_in_baseline", people
    ) as households:
        whole = households.simulation
        if not changed:
            yield households, whole
            return
        name = "council_tax_benefit_same_inputs"
        while name in whole.branches or name == whole.branch_name:
            name += "_"
        branch = whole.get_branch(name)
        positions = None
        if households.person is not None:
            _, positions = getattr(whole, WHOLE_POPULATION)
        try:
            for (variable, when), values in changed.items():
                entity = branch.tax_benefit_system.variables[variable].entity.key
                if positions is not None:
                    values = values[positions[entity]]
                branch.set_input(variable, when, values)
            yield households, branch
        finally:
            whole.branches.pop(name, None)


def _hold_at_current_law(benunit, period, claimant, supported, award):
    """``award``, with the current-law reduction for whoever a reform moves
    between a scheme the model simulates and one it does not.

    The simulated and the reported reduction are two measurements. Where a
    reform moves a claim from one to the other, their difference is not its
    effect, and the model cannot work out what the other scheme would pay.
    The households that could move are the only ones current law is worked
    out for, in a branch holding only them.
    """
    simulation = benunit.simulation
    if (
        not getattr(simulation, "changed_from_baseline", False)
        or not simulation.compares_with_current_law
    ):
        return award
    baseline = simulation.current_law_simulation()
    if baseline.populations["person"].count != benunit.members.count:
        return award
    country = benunit.household("country", period)
    local_authority = benunit.household("local_authority", period)
    pensioners, others = (
        is_supported_scheme(country, np.full(benunit.count, pensioner), local_authority)
        for pensioner in (True, False)
    )
    # A family with nobody old enough is never in the pension-age scheme.
    name = "has_attained_state_pension_credit_qualifying_age"
    old_enough = benunit.members(name, period) | np.asarray(
        baseline.populations["person"](name, period)
    )
    may_move = claimant & (pensioners != others) & benunit.any(old_enough)
    if not may_move.any():
        return award
    with _current_law_on_the_same_inputs(
        simulation, period, benunit.project(may_move)
    ) as (households, current_law):
        family = current_law.populations["person"].benunit

        def in_baseline(values):
            return benunit.max(households.expand(values))

        claimed = in_baseline(family("council_tax_reduction_claimant_benunit", period))
        simulated = in_baseline(
            family("council_tax_reduction_scheme_supported", period)
        )
        amount = in_baseline(family("council_tax_benefit", period))
        old_bill = in_baseline(
            family.household("council_tax_reduction_maximum_eligible_liability", period)
        )
    claimed, simulated = claimed > 0, simulated > 0
    moved = may_move & claimed & (simulated != supported)
    if not moved.any():
        return award
    # What another family in the household keeps of its report depends on
    # whether a claim beside it is simulated, so it stays as it was too. An
    # award simulated on both sides follows the reform.
    person = benunit.members
    beside = benunit.any(person.household.any(benunit.project(moved)))
    held = moved | (beside & (claimant == claimed) & ~(claimant & supported))

    # The awards held give way where the household's would otherwise pass the
    # bill, or pass what it already had where reports took it over the bill.
    family_head = person("is_benunit_head", period)

    def household_total(values):
        return benunit.max(person.household.sum(family_head * benunit.project(values)))

    bill = benunit.household("council_tax_reduction_maximum_eligible_liability", period)
    limit = where(bill < old_bill, bill, max_(bill, household_total(amount)))
    held_total = household_total(held * amount)
    room = max_(0, limit - household_total(where(held, 0, award)))
    share = np.ones(benunit.count)
    over = held & (held_total > room)
    share[over] = room[over] / held_total[over]
    return where(held, amount * share, award)


class council_tax_benefit(Variable):
    value_type = float
    entity = BenUnit
    label = "Council Tax Benefit"
    documentation = (
        "A family that claims gets the simulated reduction where the model "
        "simulates its own scheme, and its reported reduction otherwise. "
        "Beside a paying simulated claim, a jointly liable family's report "
        "is capped at its share of the bill. If the share may count a "
        "student who should be excluded, the report stands only if the "
        "combined awards fit within the bill. A family that cannot claim "
        "keeps a reported reduction only where no claim in its household "
        "is simulated. Where a reform moves a claim between a scheme the "
        "model simulates and one it does not, the family keeps its "
        "current-law reduction, within the bill: the gap between a simulated "
        "and a reported amount is not an effect of the reform, and the model "
        "cannot work out what the other scheme would pay. Where a family's "
        "Universal Credit covers only some months of 2021-22, the reduction is "
        "worked out with the award for those months and without it for the "
        "others, and each counts for its share of the year. A couple that the "
        "award would take out of the pension-age scheme, into one that is neither "
        "simulated nor reported, keeps one result for the year, and so does a home "
        "with a working-age claim in Oxford, whose bands of that year the model "
        "doesn't have (uc_counts_the_whole_year)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/4",
    )

    def formula(benunit, period, parameters):
        supported = benunit("council_tax_reduction_scheme_supported", period)
        simulated = benunit("simulated_council_tax_reduction_benunit", period)
        reported = benunit("council_tax_benefit_reported", period)
        claimant = benunit("council_tax_reduction_claimant_benunit", period)
        share = benunit("council_tax_reduction_joint_liability_share", period)
        household_simulates = benunit.household(
            "council_tax_reduction_household_has_simulated_claim", period
        )
        person = benunit.members
        family_head = person("is_benunit_head", period)

        def household_total(amount):
            return benunit.max(
                person.household.sum(family_head * benunit.project(amount))
            )

        liability = benunit.household(
            "council_tax_reduction_maximum_eligible_liability", period
        )
        paid_in_household = household_total((supported & claimant) * simulated)
        reports = household_total((~supported & claimant) * reported)
        # SI 2012/2885 Sch 1 para 7(3)-(5). Enrolment alone does not show
        # whether a course is full time. Keep a report above an uncertain
        # share only when all the awards together fit within the bill.
        counted_may_be_student = (
            person("council_tax_reduction_liable_person", period)
            & ~is_student_excluded_from_council_tax_reduction(person, period)
            & (is_full_time_ctr_student(person, period) | person("in_FE", period))
        )
        share_may_count_student = (
            benunit.max(person.household.sum(counted_may_be_student)) > 0
        )
        reported_claim = where(
            (paid_in_household > 0)
            & (share < 1)
            & (~share_may_count_student | (paid_in_household + reports > liability)),
            min_(reported, liability * share),
            reported,
        )
        not_claiming = where(household_simulates, 0, reported)
        award = _select_council_tax_benefit(
            claimant, supported, simulated, reported_claim, not_claiming
        )
        award = _hold_at_current_law(benunit, period, claimant, supported, award)

        def simulated_in_some_month():
            # An award can take a couple out of the pension-age scheme, so the
            # year's schemes don't show it.
            old = person("has_attained_state_pension_credit_qualifying_age", period)
            return household_simulates | benunit.any(old)

        return averaged_over_the_year(
            benunit,
            period,
            parameters,
            "council_tax_benefit",
            award,
            concerns=simulated_in_some_month,
        )
