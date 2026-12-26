from policyengine_uk.model_api import *


def share_of_year_under_tax_free_childcare(benunit, period, parameters):
    """The share of the year in which the family has a Tax-Free Childcare
    declaration "in relation to any child", during which a student gets no
    Childcare Grant for any of their children. Given ``person.benunit``, it is
    the share for each person's family.

    https://www.legislation.gov.uk/uksi/2011/1986/regulation/45 paragraph (3B)
    """
    person = benunit.members
    # A family is taken to declare for the children who get a top-up, for as
    # long as the scheme is open to them.
    declared_for = person("tax_free_childcare", period) > 0
    share = person("tax_free_childcare_child_share_of_year", period)
    # A number of declaration periods below a whole year's has no dates, and
    # neither has a top-up entered for a child with no open days: they end the
    # grant for the whole year.
    whole_year = (
        person.benunit("tax_free_childcare_eligible_declaration_periods", period)
        >= parameters(period).gov.hmrc.tax_free_childcare.declaration_periods_per_year
    )
    share = where(whole_year & (share > 0), min_(share, 1), 1)
    return max_(benunit.max(where(declared_for, share, 0)), 0)
