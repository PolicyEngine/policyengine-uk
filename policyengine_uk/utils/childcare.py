"""Internal term budgets for England's funded childcare entitlements.

The existing annual model gives equal weight to terms beginning in April,
September and January. DfE guidance effective 1 April 2026, A1.2/A1.7 and
SI 2014/2147 reg 3 start the base entitlements after the relevant birthday;
A1.4 keeps targeted provision until the universal term begins. A1.11 counts
the first base hours within working-parent provision in those same terms.

The national-average age-group funding table remains an annual valuation
proxy, sampled once for the model year, not a provider fee or term calendar.
The qualifying age band is shared by all hours funded in a term. The
working-parent hours and minimum age are read once for each term, since the
law has changed them on 1 September (2017, 2024 and 2025). Family
eligibility/take-up stay annual.

Existing explicitly supplied annual shares or amounts have no term identity.
Their complete original calculation remains authoritative; these helpers do
not infer timing for them or introduce a consumer-facing term input schema.

https://www.gov.uk/government/publications/early-education-and-childcare--2/early-education-and-childcare-valid-from-1-april-2026
https://www.legislation.gov.uk/uksi/2014/2147/regulation/3
"""

import numpy as np
from policyengine_core.model_api import MONTHS_IN_YEAR

from policyengine_uk.utils.dates import add_months_to_yyyymmdd, birth_day, term_starts
from policyengine_uk.utils.single_precision import (
    lower_bound,
    upper_bound,
    whole_pence,
)
from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_input


def _stored_pence(value):
    """Use the higher penny if two whole pennies have the same float32."""
    nearest = whole_pence(value)
    high = np.floor(upper_bound(value) * 100)
    return np.where((high / 100).astype(np.float32) == value, high, nearest)


def _lowest_stored_pence(value):
    """The lowest whole penny with the same float32 as the one counted above."""
    low = np.ceil(lower_bound(value) * 100)
    low += (low / 100).astype(np.float32) != value
    return np.minimum(low, _stored_pence(value))


# Reuse the tax model's arithmetic for these subtotals. Stop at individual
# payments (including statutory pay received), expenses and reliefs.
_INCOME_TOTALS = {
    "adjusted_net_income",
    "net_income",
    "net_income_before_trade_loss_relief",
    "trade_loss_relief_against_general_income",
    "taxable_employment_income",
    "employment_income",
    "employment_benefits",
    "benefits_in_kind",
    "employment_deductions",
    "taxable_pension_income",
    "taxable_social_security_income",
    "social_security_income",
    "state_pension",
    "taxable_self_employment_income",
    "taxable_property_income",
    "taxable_rent_a_room_income",
    "taxable_savings_interest_income",
    "taxable_dividend_income",
    "taxable_miscellaneous_income",
    "pension_contributions_relief",
    "pension_contributions",
    "employee_pension_contributions",
    "gift_aid_grossed_up",
}


# Parents expect their pay before this projected cut. An entered total never
# had it, so it is left out where pay is added up, not taken off the total.
_PROJECTED_EMPLOYER_COST = "salary_sacrifice_broad_base_haircut"


class _FosterIncome:
    """Read the monetary parts of ITA 2007 ss.23 and 58 in whole pence.

    Use the ordinary person for all other calculations. The selected tax
    formulas expect pounds, so give them float64 pounds from whole pennies
    and round each result before it enters another sum. ``open_pennies`` names
    the amounts that stand for several pennies, and ``lowest`` the one of them
    to read at its lowest penny.
    """

    def __init__(self, person, parameters, lowest=None):
        self.person = person
        self.entity = person.entity
        self.simulation = person.simulation
        self.parameters = parameters
        self.lowest = lowest
        self.open_pennies = set()

    def __call__(self, name, period, options=None):
        return self.pence(name, period) / 100

    def stored(self, name, value):
        highest, lowest = _stored_pence(value), _lowest_stored_pence(value)
        if np.any(lowest < highest):
            self.open_pennies.add(name)
        return lowest if name == self.lowest else highest

    def pence(self, name, period):
        value = self.person(name, period)
        variable = self.simulation.tax_benefit_system.get_variable(name)
        if (
            name not in _INCOME_TOTALS
            or variable.baseline_variable is not None
            or variable.is_neutralized
            or is_supplied_input(self.person, name, period, value)
        ):
            return self.stored(name, value)
        if name == "net_income":
            # Ignore the reverse calculation from a different family's
            # supplied ANI when reconstructing default zero rows (#3350).
            return np.maximum(
                0,
                self.pence("net_income_before_trade_loss_relief", period)
                - self.pence("trade_loss_relief_against_general_income", period),
            )
        if variable.adds is not None:
            names = variable.adds
            if name == "pension_contributions":
                names = self.parameters(period).gov.hmrc.pensions.pensions_programs
            return sum(
                self.pence(part, period)
                for part in names
                if part != _PROJECTED_EMPLOYER_COST
            )
        formula = variable.get_formula(period)
        if formula is None:
            return self.stored(name, value)
        return whole_pence(formula(self, period, self.parameters))


def _expected_income_pence(amounts, period, supplied):
    """Adjusted net income, worked out from its parts beside an entered one."""
    if not supplied:
        return amounts.pence("adjusted_net_income", period)
    return (
        amounts.pence("net_income", period)
        - amounts.pence("gift_aid_grossed_up", period)
        - amounts.pence("pension_contributions_relief", period)
    )


def foster_income_pence(person, period, parameters):
    """The lowest and the highest expected adjusted net income, in pence, that
    the stored amounts allow. They differ only where an amount above £131,072
    stands for several pennies. A supplied non-zero total is used as it is.
    """
    supplied = supplied_input(person, "adjusted_net_income", period)
    ani = person.simulation.tax_benefit_system.get_variable("adjusted_net_income")
    if ani.baseline_variable is not None or ani.is_neutralized:
        income = _stored_pence(person("adjusted_net_income", period))
        return income, income
    has_supplied = supplied is not None
    amounts = _FosterIncome(person, parameters)
    counted = _expected_income_pence(amounts, period, has_supplied)
    lowest, highest = counted, counted
    for name in sorted(amounts.open_pennies):
        # A lower penny of pay lowers the income, and one of a relief raises it.
        lower = _FosterIncome(person, parameters, lowest=name)
        change = _expected_income_pence(lower, period, has_supplied) - counted
        lowest = lowest + np.minimum(0, change)
        highest = highest + np.maximum(0, change)
    if has_supplied:
        given = _stored_pence(supplied)
        lowest = np.where(supplied != 0, given, lowest)
        highest = np.where(supplied != 0, given, highest)
    return lowest, highest


LEGACY_CHILDCARE_INPUTS = (
    "early_years_term_share_before_school",
    "extended_childcare_entitlement_term_share",
    "universal_childcare_entitlement",
    "targeted_childcare_entitlement",
    "extended_childcare_entitlement_total_per_child",
)


def critical_worker_income(person, period, parameters):
    """Adjusted net income and the part earned through extra work, in pence."""

    def pence(name):
        held = person(name, period)
        amount = whole_pence(held)
        pennies = getattr(person.simulation, "_childcare_pennies", {})
        entries = pennies.get((name, period))
        # Simulation moves pay entered in a situation to the pre-response
        # input. Recover its pennies only while the computed pay still agrees.
        source = name
        if (
            pennies
            and name == "employment_income"
            and not is_supplied_input(person, name, period, held)
        ):
            source = "employment_income_before_lsr"
            entries = entries or pennies.get((source, period))
        if entries and is_supplied_input(
            person, source, period, person(source, period)
        ):
            for row, value in entries.items():
                if held[row] == np.float32(value):
                    amount[row] = round(value * 100)
        return amount

    extra = pence("coronavirus_critical_worker_extra_income")
    if period.start.year != 2020 or not (extra > 0).any():
        return np.zeros_like(extra), np.zeros_like(extra)

    pay = pence("employment_income")
    earnings = np.maximum(pay, 0) + np.maximum(pence("self_employment_income"), 0)
    extra = np.where((extra > 0) & (earnings >= extra), extra, 0)

    def supplied(name):
        return is_supplied_input(person, name, period, person(name, period))

    # Follow ITA 2007 ss 23 and 58, respecting supplied intermediate totals.
    if supplied("adjusted_net_income"):
        return pence("adjusted_net_income"), extra
    if supplied("net_income"):
        net = pence("net_income")
    else:
        before_loss = "net_income_before_trade_loss_relief"
        if supplied(before_loss):
            gross = pence(before_loss)
        else:
            components = parameters(
                period
            ).gov.hmrc.income_tax.adjusted_net_income_components
            gross = sum(pence(name) for name in components)
            if "taxable_pension_income" in components and not supplied(
                "taxable_pension_income"
            ):
                gross += pence("private_pension_income") - pence(
                    "taxable_pension_income"
                )
            # Preserve pennies from pay before taxable earnings are stored.
            if "taxable_employment_income" in components and not supplied(
                "taxable_employment_income"
            ):
                taxable = np.maximum(
                    0,
                    pay
                    + pence("employment_benefits")
                    + pence("benefits_in_kind")
                    - pence("employment_deductions"),
                )
                gross += taxable - pence("taxable_employment_income")
        net = np.maximum(0, gross - pence("trade_loss_relief_against_general_income"))
    return net - pence("gift_aid_grossed_up") - pence(
        "pension_contributions_relief"
    ), extra


def childcare_parents(person, period, scheme):
    """Only for a critical worker claim, count adults with omitted roles.

    An input array normally specifies every role. A situation may supply
    only some rows, e.g. False for an adult son or daughter.
    """
    name = "is_claimant_or_partner"
    usual = person(name, period)
    exception = person(f"{scheme}_critical_worker_income_exception", period)
    if not exception.any():
        return usual
    adults = person("is_hbai_adult", period)
    if is_supplied_input(person, name, period, usual):
        entered = getattr(person.simulation, "_entered_childcare_roles", {}).get(period)
        if entered is None:
            return usual
        adults = np.where(entered, usual, adults)
    return np.where(person.benunit.any(adults & exception), adults, usual)


def uses_legacy_childcare_inputs(person, period) -> bool:
    """Recognise genuine stored inputs, including zero, never calculated caches."""
    return any(
        supplied_input(person, name, period) is not None
        for name in LEGACY_CHILDCARE_INPUTS
    )


def _school_terms(person, period, starts):
    # Only the native calculated route calls this: its before-school share is
    # a count of whole terms, with float32 rounding. Opaque inputs use legacy.
    count = np.rint(
        person("early_years_term_share_before_school", period) * len(starts)
    )
    return tuple(index < count for index in range(len(starts)))


def _scale_in_term(scale, born, start, below=np.inf):
    """Apply an existing age scale from the term after each threshold birthday.

    Thresholds at or above ``below`` are left out."""
    result = np.zeros(born.shape, dtype=np.asarray(scale.amounts).dtype)
    for threshold, amount in zip(scale.thresholds, scale.amounts):
        if np.isneginf(threshold):
            result = np.full(born.shape, amount)
        elif threshold < below and not np.isposinf(threshold):
            reaches = add_months_to_yyyymmdd(born, MONTHS_IN_YEAR * threshold)
            result = np.where(reaches < start, amount, result)
    return result


def term_parameter_instants(year: int) -> tuple:
    """The days on which each of term_starts(year)'s terms reads a dated
    parameter. The summer term reads 30 April, the day the model takes annual
    values, so a reform for the fiscal year from 6 April covers it."""
    return (f"{year}-04-30", f"{year}-09-01", f"{year + 1}-01-01")


def working_parent_term_hours(person, period, parameters) -> tuple:
    """Weekly working-parent hours a child is old enough for, term by term.

    Zero before the child reaches the minimum age in force for the term, or
    where the law gives no hours at its age. A family that needs the critical
    worker income limit has no hours in a term that began before that limit
    did (SI 2020/712 reg 1). School, compulsory school age, nation and other
    family conditions are applied elsewhere.
    """
    born = birth_day(person, period)
    school_ages = parameters(period).gov.dfe.compulsory_school_age
    school_age = min(
        threshold
        for threshold, compulsory in zip(school_ages.thresholds, school_ages.amounts)
        if compulsory
    )
    needs_critical_worker_limit = person.benunit.any(
        childcare_parents(person, period, "extended_childcare_entitlement")
        & person(
            "extended_childcare_entitlement_critical_worker_income_exception", period
        )
    )
    hours = []
    for start, instant in zip(
        term_starts(period.start.year), term_parameter_instants(period.start.year)
    ):
        p = parameters(instant).gov.dfe.extended_childcare_entitlement
        attains_minimum_age = add_months_to_yyyymmdd(
            born, MONTHS_IN_YEAR * p.young_child_minimum_age
        )
        hours.append(
            _scale_in_term(p.hours, born, start, below=school_age)
            * (attains_minimum_age < start)
            * (~needs_critical_worker_limit | (p.income.critical_worker_limit > 0))
        )
    return tuple(hours)


def foster_working_terms(person, period, parameters):
    """Restrict working hours before allocating either base entitlement."""
    foster = person("is_looked_after_child", period)
    terms = []
    for instant in term_parameter_instants(period.start.year):
        p = parameters(instant).gov.dfe.extended_childcare_entitlement
        if not p.foster_children_eligible:
            terms.append(~foster)
        elif not p.foster_minimum_income_waived or not p.exemption.partner_eligible:
            # January 2023: ordinary work, leave and start-up routes remain.
            adult = person("is_claimant_or_partner", period)
            fails = np.zeros_like(adult)
            if not p.foster_minimum_income_waived:
                fails = adult & ~person(
                    "extended_childcare_entitlement_work_condition", period
                )
            if not p.exemption.partner_eligible:
                # Reg 14(4) still covered the foster parent. A partner
                # who is not a foster parent had to qualify independently.
                partner = adult & ~person("is_foster_parent", period)
                paid_work = (
                    person("in_work", period)
                    | person(
                        "extended_childcare_entitlement_on_specified_leave", period
                    )
                    | person(
                        "tax_free_childcare_self_employment_start_up_period", period
                    )
                ) & person(
                    "extended_childcare_entitlement_meets_income_requirements", period
                )
                fails |= partner & ~paid_work
            terms.append(~foster | ~person.benunit.any(fails))
        else:
            terms.append(True)
    return terms


def universal_childcare_terms(person, period, parameters) -> tuple:
    """Native age/school term intersection; upper-age guards remain in eligibility."""
    starts = term_starts(period.start.year)
    born = birth_day(person, period)
    minimum = parameters(period).gov.dfe.universal_childcare_entitlement.age.min
    reaches = add_months_to_yyyymmdd(born, MONTHS_IN_YEAR * minimum)
    return tuple(
        (reaches < start) & school
        for start, school in zip(starts, _school_terms(person, period, starts))
    )


def targeted_childcare_terms(person, period, parameters) -> tuple:
    """Native targeted age-scale and before-school term intersection."""
    starts = term_starts(period.start.year)
    born = birth_day(person, period)
    scale = parameters(period).gov.dfe.targeted_childcare_entitlement.age_eligibility
    return tuple(
        _scale_in_term(scale, born, start).astype(bool) & school
        for start, school in zip(starts, _school_terms(person, period, starts))
    )


def childcare_term_value(person, period, parameters, component: str):
    """Compute one native component without adding unrelated award dependencies."""
    p = parameters(period).gov.dfe
    starts = term_starts(period.start.year)
    count = len(starts)
    born = birth_day(person, period)
    school = _school_terms(person, period, starts)
    participating = person.benunit("extended_childcare_entitlement_eligible", period)
    child_hours = person("max_free_entitlement_hours_used", period)
    used_annual = child_hours * p.weeks_per_year
    universal_hours = (
        np.minimum(used_annual, p.universal_childcare_entitlement.hours) / count
    )
    targeted_hours = (
        np.minimum(used_annual, p.targeted_childcare_entitlement.hours_entitlement)
        / count
    )
    working_hours = tuple(np.zeros(person.count) for _ in starts)
    # This is a scalar shortcut for a whole population, not an array branch.
    # As before, a non-participating family need not calculate child work rules.
    if np.any(participating):
        qualifying = person("extended_childcare_entitlement_qualifying_child", period)
        family_hours = person.benunit("maximum_extended_childcare_hours_usage", period)
        usage_cap = np.minimum(child_hours, family_hours)
        working_hours = tuple(
            np.minimum(weekly_hours, usage_cap)
            * (p.weeks_per_year / count)
            * (in_school_term & participating & qualifying & allowed)
            for weekly_hours, in_school_term, allowed in zip(
                working_parent_term_hours(person, period, parameters),
                school,
                foster_working_terms(person, period, parameters),
            )
        )

    universal_terms = tuple(np.zeros(person.count, dtype=bool) for _ in starts)
    targeted_terms = targeted_childcare_terms(person, period, parameters)
    universal_eligible = np.zeros(person.count, dtype=bool)
    targeted_eligible = np.zeros(person.count, dtype=bool)
    if component in ("universal", "extended"):
        universal_terms = universal_childcare_terms(person, period, parameters)
        universal_eligible = person("universal_childcare_entitlement_eligible", period)
    # A working-total calculation does not depend on either base programme.
    # A universal calculation needs targeted eligibility only if a hypothetical
    # reform makes their native terms overlap; baseline terms are disjoint.
    if component in ("targeted", "extended") or (
        component == "universal"
        and any(np.any(u & t) for u, t in zip(universal_terms, targeted_terms))
    ):
        targeted_eligible = person("targeted_childcare_eligible_child", period)
    claims_universal = (
        person.benunit("would_claim_universal_childcare", period)
        if component == "universal"
        else False
    )
    claims_targeted = (
        person.benunit("would_claim_targeted_childcare", period)
        if component == "targeted"
        else False
    )
    value = np.zeros(person.count, dtype=np.float64)
    for index, start in enumerate(starts):
        rate = _scale_in_term(p.childcare_funding_rate, born, start)
        target = targeted_terms[index] & targeted_eligible
        universal = universal_terms[index] & universal_eligible
        target_value = targeted_hours * target * rate
        universal_value = universal_hours * universal * rate
        working_value = working_hours[index] * rate
        if component == "working":
            value += working_value
        elif component == "targeted":
            value += np.where(
                claims_targeted, target_value, np.minimum(target_value, working_value)
            )
        elif component == "universal":
            # Targeted funding has priority if a reform overlaps the age bands.
            common = np.minimum(
                universal_value,
                np.maximum(working_value - np.minimum(target_value, working_value), 0),
            )
            value += np.where(claims_universal, universal_value, common)
        elif component == "extended":
            value += np.maximum(working_value - target_value - universal_value, 0)
    return np.round(value, 2) if component == "extended" else value
