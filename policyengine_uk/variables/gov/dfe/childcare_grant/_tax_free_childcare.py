from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.hmrc.tax_free_childcare._top_up import (
    is_entered_as_disabled,
    is_paid_disability_benefit_all_year,
)

# How long the last entitlement period is taken to run on after the scheme
# closes to the child. It lasts three months, HMRC may add up to two, and it can
# start on any day until the scheme closes, so it runs on for nought to five
# months. The model does not hold the day. With four months the grant is nearer
# to the law than none or a whole year's, whichever day it is.
# https://www.legislation.gov.uk/ukpga/2014/28/section/5
# https://www.legislation.gov.uk/uksi/2015/522/regulation/5 paragraph (1A)
LAST_PERIOD_RUNS_ON = 4 / MONTHS_IN_YEAR


def share_of_year_under_tax_free_childcare(benunit, period, parameters):
    """The share of the year in which the family can have a Tax-Free Childcare
    declaration "in relation to any child", during which a student gets no
    Childcare Grant for any of their children. Given ``person.benunit``, it is
    the share for each person's family.

    https://www.legislation.gov.uk/uksi/2011/1986/regulation/45 paragraph (3B)
    """
    person = benunit.members
    has_top_up = person("tax_free_childcare", period) > 0
    # The model does not hold which children the family declares for, and it can
    # hold an account for one with no spending. A family with a top-up is taken
    # to declare for as long as the scheme is open to any of its children. If
    # every top-up rests on a disability benefit, only those children count: the
    # family may have declared for nobody else.
    rests_on_benefit = is_paid_disability_benefit_all_year(
        person, period, parameters
    ) & ~is_entered_as_disabled(person, period)
    declares_for_all = person.benunit.any(has_top_up & ~rests_on_benefit)
    can_declare_for = has_top_up | (
        person("tax_free_childcare_qualifying_child", period)
        & person.benunit.project(declares_for_all)
    )
    share = person("tax_free_childcare_child_share_of_year", period)
    # A number of declaration periods below a whole year's has no dates, and
    # neither has a top-up entered for a child with no open days: they end the
    # grant for the whole year.
    whole_year = (
        person.benunit("tax_free_childcare_eligible_declaration_periods", period)
        >= parameters(period).gov.hmrc.tax_free_childcare.declaration_periods_per_year
    )
    share = where(whole_year & (share > 0), share, 1)
    share = share + where(share < 1, LAST_PERIOD_RUNS_ON, 0)
    longest = benunit.max(where(can_declare_for, min_(share, 1), 0))
    return where(benunit.any(has_top_up), max_(longest, 0), 0)
