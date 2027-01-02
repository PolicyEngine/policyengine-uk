from policyengine_uk.model_api import *


class limited_capability_for_work_for_196_days(Variable):
    value_type = bool
    entity = Person
    label = "has had limited capability for work for at least 196 days"
    documentation = (
        "Whether this person has limited capability for work, or is treated "
        "as having it, under the Employment and Support Allowance Regulations "
        "2008 or 2013, and has had it for at least 196 days without a break. "
        "Periods up to 84 days apart count as one. It does not matter whether "
        "the person is paid Employment and Support Allowance, gets only "
        "National Insurance credits, or gets neither. Set it too for someone "
        "who has been incapable of work for 196 days under the older rules in "
        "Part 12A of the Social Security Contributions and Benefits Act 1992, "
        "where periods up to 56 days apart count as one. "
        "It makes a partner who is not working count as incapacitated when "
        "Merton (paragraph 58(10)(f) and (g)), Newham (58B(11)(f) and (g)) "
        "and Kingston upon Thames (58(11)(f) and (g)) decide whether a "
        "couple's childcare charges come off its income for working-age "
        "Council Tax Reduction. The charges then also count in the test for "
        "the extra £17.10 earnings disregard, so on low earnings setting it "
        "can lower the reduction. In Scotland the 196-day condition also "
        "qualifies a full-time student for an exception to the working-age "
        "Council Tax Reduction student exclusion. Housing Benefit uses it "
        "for the childcare work condition under regulation 28(11)(c) and "
        "(ca) of the Housing Benefit Regulations 2006. For limited "
        "capability for work Kingston's paragraph names the 2008 Regulations "
        "only, so there set it only for a decision under those. "
        "The model applies it to the whole year. If the 196 days end during "
        "the year, the reduction also counts the charges for earlier care, "
        "unless council_tax_reduction_eligible_childcare_expenses leaves them "
        "out. "
        "An input, false unless supplied: the model has no dates, and neither "
        "uc_limited_capability_for_work nor "
        "receives_limited_capability_for_work_credits says how long the "
        "person has had limited capability for work."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
        "https://www.kingston.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%202026%20-%202027.pdf",
    )
