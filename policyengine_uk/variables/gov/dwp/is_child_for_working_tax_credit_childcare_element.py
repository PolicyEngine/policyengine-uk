from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp._tax_credit_periods import childcare_end_year


class is_child_for_working_tax_credit_childcare_element(Variable):
    """Child whose childcare charges count for the WTC childcare element.

    Relevant childcare charges are for a child the claimant is responsible for
    (reg 14(1)). A person is a child until the last day of the week containing
    the 1 September after their 15th birthday, or 16th if disabled: with a
    disability living allowance or another listed benefit, or certified blind
    (reg 14(3)-(4)). The generic disability flag stands in only without
    a disability payment or scores for both PIP components, or where a hospital
    stay stopped PIP or DLA.
    Eligibility for any part of the tax year counts here. Looked-after children are
    not a claimant's responsibility (Child Tax Credit Regulations 2002 reg 3).
    """

    value_type = bool
    entity = Person
    label = "Child for the Working Tax Credit childcare element"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/2005/regulation/14",
        "https://www.legislation.gov.uk/uksi/2002/2007/regulation/3",
    )

    def formula(person, period, parameters):
        year = childcare_end_year(person, period, parameters)
        return (
            ~person("is_claimant_or_partner", period)
            & ~person("is_looked_after_by_local_authority", period)
            & (year >= period.start.year)
        )
