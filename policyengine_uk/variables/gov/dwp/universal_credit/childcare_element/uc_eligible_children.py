from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_september import APRIL_TO_AUGUST, pre_september_periods


class uc_childcare_element_eligible_children(Variable):
    value_type = int
    entity = BenUnit
    label = "Universal Credit childcare element eligible children"
    documentation = (
        "Children receiving a child element, except in families crossing "
        "the September boundary. For those families count every child "
        "within regulation 33, including children outside the two-child limit."
    )
    definition_period = YEAR

    def formula(benunit, period, parameters):
        person = benunit.members
        eligible_child = person("uc_individual_child_element", period) > 0
        before = person("is_before_first_september_following_16th_birthday", period)
        months = person("uc_pre_september_periods", period)
        crossing = before & (pre_september_periods(person, period) == APRIL_TO_AUGUST)
        if not crossing.any():
            return benunit.sum(eligible_child)
        own = person("uc_child_index", period) != -1
        # Reg. 24A limits the child element only. Under regs. 33 and 36
        # younger siblings still count when a pupil's childcare ends.
        in_age = person("is_child_for_universal_credit", period) | (
            before & (months > 0)
        )
        return where(
            benunit.any(crossing & ~person("is_uc_claimant", period)),
            benunit.sum(own & in_age),
            benunit.sum(eligible_child),
        )
