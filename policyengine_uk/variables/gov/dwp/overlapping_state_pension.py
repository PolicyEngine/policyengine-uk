from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import (
    state_pension_cap_components,
    state_pension_split_applies,
)


def state_pension_overlapping_part(person, period, age_addition_overlaps: bool):
    """The State Pension that overlaps with a carer benefit.

    A new State Pension overlaps in full, including any protected payment
    above the full rate. An old State Pension overlaps without its additional
    pension, and with or without its age addition as the carer benefit's own
    rules say. Those rules also differ on the deferral increase of an
    additional pension: Carer's Allowance leaves it out with that pension (SI
    1979/597 reg 2(2)), and Carer Support Payment counts it. state_pension can
    scale its components (a contributed reform does), so the parts that do not
    overlap are taken as a share of them.
    """
    state_pension = person("state_pension", period)
    increase = person("state_pension_deferral_increase", period)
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
            "category_d_state_pension",
            "state_pension_deferral_increase",
        ],
    )
    pension_type = person("state_pension_type", period)
    old_system = (pension_type == pension_type.possible_values.BASIC) | person(
        "state_pension_use_assessed_category_d", period
    )
    # A supplied split moves part of a report between the flat parts and the
    # add-on, so where it gives the components, the overlap uses the cap
    # split. Everywhere else it uses the components Core sums. A deferral
    # increase is worked out on the entered parts, so it goes with those.
    assessed = person("state_pension_use_assessed_category_d", period)
    uses_split = np.zeros_like(assessed)
    if not np.all(assessed):
        uses_split = state_pension_split_applies(
            person, period, applies=~assessed & (increase <= 0)
        )
    if uses_split.any():
        parameters = person.simulation.tax_benefit_system.parameters
        cap_basic, cap_new, cap_additional = state_pension_cap_components(
            person, period, parameters
        )
        additional = where(uses_split, cap_additional, additional)
        components = where(
            uses_split,
            cap_basic + cap_new + cap_additional + age_addition + increase,
            components,
        )
    not_overlapping = old_system * additional
    if not age_addition_overlaps:
        # The increase is a percentage of the pension without its age addition.
        put_off = components - increase - age_addition
        additional_share = np.divide(
            old_system * additional,
            put_off,
            out=np.zeros_like(put_off, dtype=float),
            where=put_off > 0,
        )
        not_overlapping = not_overlapping + age_addition + increase * additional_share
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
        "Pension overlaps without its additional pension, the deferral increase "
        "of that additional pension, or its age addition. "
        "For a reported pension, the overlap share uses the part up to the "
        "full rate and the excess above it, even where Microcosm supplies a "
        "split for uprating. With a deferral increase, and everywhere else, "
        "it uses the components the model sums. So enter basic_state_pension "
        "and additional_state_pension separately where you know them: a total "
        "within the full rate counts as basic. A State Pension "
        "supplied directly, with no components, overlaps in full as an "
        "input convention."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/2",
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
