from policyengine_uk.model_api import *
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.utils.stated_heads import stated_heads
from policyengine_uk.utils.supplied_inputs import supplied_input
from policyengine_uk.utils.uc_work_related_requirements import (
    claimants,
    may_be_carer_after_pregnancy,
    latest_year_true,
)

# Regs. 85, 86 and 89 identify a responsible or intended carer.
# Reg. 91(2)(c) and (d) also cover foster parents without a nomination.
NOMINATED = [
    "uc_is_adopter_in_first_year",
    "uc_is_responsible_foster_parent_of_child_under_one",
]

NO_FLOOR = [
    "uc_is_in_startup_period",
    "uc_limited_capability_for_WRA",
    "uc_limited_capability_for_work",
    "is_carer_for_benefits",
    "has_attained_state_pension_credit_qualifying_age",
    "uc_is_in_pregnancy_or_post_confinement_period",
    "uc_is_student_with_no_work_related_requirements",
    "uc_is_foster_parent_or_new_friend_or_family_carer",
]


class uc_is_responsible_carer(Variable):
    value_type = bool
    entity = Person
    label = "Responsible carer for a child, for Universal Credit"
    documentation = (
        "Whether the person is the responsible carer for the children in "
        "their benefit unit: a single claimant who is responsible for a "
        "child, or the member of a couple whom the couple have jointly "
        "nominated. Only one joint claimant can be nominated, and the "
        "nomination covers all their children. The nomination is the "
        "couple's choice: datasets and households should supply it where "
        "they know it. Without one, the model takes the claimant entered as "
        "a first-year adopter or responsible foster parent of a child under "
        "one, this year or else in the latest earlier year. An entry of this "
        "input counts for its own year only, so enter a nominee of your own "
        "for each year. The combined foster or kinship care input alone leaves "
        "the choice open. For a new friend or family carer, enter "
        "uc_is_responsible_carer for both partners. Otherwise the default "
        "among equally ranked claimants is the one who works "
        "fewer hours as the main carer, and the elder where their hours are "
        "the same. Where their ages are the same too, it takes the one who is "
        "not in gainful self-employment, then the one with the smaller profit "
        "or loss from self-employment. Between two with equal profits, it "
        "takes the one the minimum income floor could apply to, then the one "
        "with more expected hours where `uc_expected_hours` is entered, then "
        "the one with lower employment earnings, then the head of the family. "
        "`hours_worked` is an input that defaults to 0, so for a "
        "couple entered without hours the default falls to the elder: "
        "calculator and API users should set `uc_is_responsible_carer` (or "
        "each member's hours) for a couple with a child."
    )
    reference = [
        dict(
            title="Welfare Reform Act 2012 s. 19(6)",
            href="https://www.legislation.gov.uk/ukpga/2012/5/section/19",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 86",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/86",
        ),
    ]
    definition_period = YEAR

    def formula(person, period, parameters):
        claimant = claimants(person, period)
        # s. 19(6): a single person who is responsible for the child, or the
        # nominated member of a couple either of whom is responsible for it.
        has_child = person.benunit("uc_youngest_child_age", period) < np.inf
        # Reg. 86(2): "Only one of joint claimants may be nominated as a
        # responsible carer or a responsible foster parent", for all the
        # children (reg. 86(3)), so an adopter's partner, for example, cannot
        # be nominated too. Where no such fact names the nominee, the
        # default nomination is the claimant with fewer hours of paid work,
        # then the elder. A single claimant is the only candidate. For two of
        # the same age, self-employment comes next because the nomination
        # sets the minimum income floor (reg. 62). No floor applies anyway to
        # someone in a start-up period, or outside the all requirements group
        # whoever is nominated (uc_work_related_group_apart_from_earnings).
        # Earnings are those before any behavioural response or
        # marginal rise in pay, neither of which may move the nomination.
        # Fewer expected hours can be entered for someone (reg. 88). Between two
        # with a floor, the nomination does more for the one with more of them.
        # The formula for them reads this nomination, so only an entry counts.
        expected_hours = supplied_input(person, "uc_expected_hours", period)
        if expected_hours is None:
            expected_hours = np.zeros(person.count)
        nominated = np.any([person(name, period) for name in NOMINATED], axis=0)
        # The nomination outlasts the fact: it stands until the couple change it
        # (reg. 86(4)).
        nominated_in = np.max(
            [latest_year_true(person, name, period) for name in NOMINATED], axis=0
        )
        no_floor = np.any(
            [person(name, period) for name in NO_FLOOR]
            + [may_be_carer_after_pregnancy(person, period, parameters)],
            axis=0,
        )
        rank = rank_members(
            person,
            period,
            claimant,
            ~nominated,
            -nominated_in,
            person("hours_worked", period),
            -person("age", period),
            person("uc_is_in_gainful_self_employment", period),
            np.abs(person("self_employment_income", period)),
            no_floor,
            -expected_hours,
            person("employment_income_before_lsr", period),
            *stated_heads(person, period),
        )
        return has_child & (rank == 0)
