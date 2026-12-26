from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.hmrc.tax_free_childcare._top_up import (
    tax_free_childcare_share_of_year_held,
)


def share_of_year_under_tax_free_childcare(benunit, period, parameters):
    """The share of the year in which the family has a Tax-Free Childcare
    declaration "in relation to any child", during which a student gets no
    Childcare Grant for any of their children. Given ``person.benunit``, it is
    the share for each person's family.

    https://www.legislation.gov.uk/uksi/2011/1986/regulation/45 paragraph (3B)
    """
    person = benunit.members
    # A family is taken to declare for the children who get a top-up.
    declared_for = person("tax_free_childcare", period) > 0
    periods = person.benunit("tax_free_childcare_eligible_declaration_periods", period)
    share = tax_free_childcare_share_of_year_held(person, period, parameters, periods)
    # A top-up entered for a child with no declaration periods says nothing
    # about dates, so it covers the year.
    share = where(share > 0, share, 1)
    return max_(benunit.max(where(declared_for, share, 0)), 0)
