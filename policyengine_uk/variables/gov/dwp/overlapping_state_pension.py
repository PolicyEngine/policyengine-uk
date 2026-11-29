from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import state_pension_cap_split
from policyengine_uk.variables.gov.dwp.state_pension_age_addition import (
    state_pension_data_year,
)


def state_pension_overlapping_part(person, period, age_addition_overlaps: bool):
    """The State Pension that overlaps with a carer benefit.

    A new State Pension overlaps in full, including any protected payment
    above the full rate. An old State Pension overlaps without its additional
    pension, and with or without its age addition as the carer benefit's own
    rules say. state_pension can scale its components (a contributed reform
    does), so the parts that do not overlap are taken as a share of them.
    """
    state_pension = person("state_pension", period)
    additional = person("additional_state_pension", period)
    age_addition = person("state_pension_age_addition", period)
    components = add(
        person,
        period,
        [
            "basic_state_pension",
            "new_state_pension",
            "additional_state_pension",
            "state_pension_age_addition",
        ],
    )
    pension_type = person("state_pension_type", period)
    old_system = pension_type == pension_type.possible_values.BASIC
    data_year = state_pension_data_year(person, period)
    has_report = person("state_pension_reported_excluding_age_addition", data_year) > 0
    if has_report.any():
        parameters = person.simulation.tax_benefit_system.parameters
        cap_split = state_pension_cap_split(person, period, parameters)
        rates = parameters.gov.dwp.state_pension
        cap_basic = cap_split.flat_amount(
            rates.basic_state_pension.amount(period), pension_type.possible_values.BASIC
        ).astype(np.float32)
        cap_new = cap_split.flat_amount(
            rates.new_state_pension.amount(period), pension_type.possible_values.NEW
        ).astype(np.float32)
        cap_additional = cap_split.additional_amount(person, period, parameters).astype(
            np.float32
        )
        additional = where(has_report, cap_additional, additional)
        components = where(
            has_report, cap_basic + cap_new + cap_additional + age_addition, components
        )
    not_overlapping = old_system * additional
    if not age_addition_overlaps:
        not_overlapping = not_overlapping + age_addition
    not_overlapping_share = np.divide(
        not_overlapping,
        components,
        out=np.zeros_like(components, dtype=float),
        where=components > 0,
    )
    return state_pension * (1 - not_overlapping_share)


class overlapping_state_pension(Variable):
    value_type = float
    entity = Person
    label = "State Pension that overlaps with Carer's Allowance"
    documentation = (
        "The State Pension by which Carer's Allowance is reduced. A new State "
        "Pension under Part 1 of the Pensions Act 2014 overlaps in full, "
        "including any protected payment above the full rate. An old State "
        "Pension overlaps without its additional pension or its age addition. "
        "For a reported pension, the model calculates the overlap share "
        "using the part up to the full rate and the excess above it, even "
        "when Microcosm supplies a split for uprating. A State Pension "
        "supplied directly, with no components, overlaps in full as an "
        "input convention."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/4",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/12",
        "https://www.legislation.gov.uk/uksi/1979/597/schedule/1",
    )

    def formula(person, period, parameters):
        # An age addition is adjusted only by reference to another age
        # addition (SI 1979/597 reg 4(3); Sch 1 row 4, "except any age
        # addition"), so it never reduces Carer's Allowance.
        return state_pension_overlapping_part(
            person, period, age_addition_overlaps=False
        )
