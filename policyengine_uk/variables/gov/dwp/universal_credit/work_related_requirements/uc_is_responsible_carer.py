from policyengine_uk.model_api import *
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.utils.uc_work_related_requirements import claimants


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
        "they know it. Without one, the model takes the claimant who works "
        "fewer hours as the main carer, and the elder where their hours are "
        "the same. Where their ages are the same too, it takes the one who is "
        "not in gainful self-employment, then the one with the smaller profit "
        "or loss from self-employment. Between two with equal profits, it "
        "takes the one the minimum income floor could apply to, then the one "
        "with lower employment earnings, then the head of the family. "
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
        # Reg. 86(2): "Only one of joint claimants may be nominated". The
        # default nomination is the claimant with fewer hours of paid work,
        # then the elder. A single claimant is the only candidate. For two of
        # the same age, self-employment comes next because the nomination
        # sets the minimum income floor (reg. 62). No floor applies anyway to
        # someone in a start-up period, or whose health or caring limits their
        # requirements. Earnings are those before any behavioural response or
        # marginal rise in pay, neither of which may move the nomination.
        no_floor = (
            person("uc_is_in_startup_period", period)
            | person("uc_limited_capability_for_work", period)
            | person("uc_limited_capability_for_WRA", period)
            | person("is_carer_for_benefits", period)
        )
        rank = rank_members(
            person,
            period,
            claimant,
            person("hours_worked", period),
            -person("age", period),
            person("uc_is_in_gainful_self_employment", period),
            np.abs(person("self_employment_income", period)),
            no_floor,
            person("employment_income_before_lsr", period),
        )
        return has_child & (rank == 0)
