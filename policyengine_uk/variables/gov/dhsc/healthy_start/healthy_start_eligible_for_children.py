from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dhsc.healthy_start._qualifying_benefits import (
    child_on_older_benefits,
    child_on_pension_credit,
    child_on_universal_credit,
)


class healthy_start_eligible_for_children(Variable):
    label = "Child whose family's benefits qualify for Healthy Start"
    documentation = (
        "Whether this person is a child or young person covered by a benefit "
        "that qualifies children under four for Healthy Start. "
        "healthy_start_vouchers applies the age limit. The benefits are "
        "Universal Credit with earned income within the monthly limit, "
        "Pension Credit with the amount for a child, Income Support, "
        "income-based Jobseeker's Allowance, or Child Tax Credit within the "
        "income limit. The last three need no Working Tax Credit award, apart "
        "from its four-week run-on. Each benefit's own test decides which "
        "children it covers, so a child looked after by a local authority is "
        "left out. Income-related Employment and Support Allowance qualifies a "
        "pregnancy but not a child. The Universal Credit test looks at the "
        "latest two assessment periods; the model takes the year's average "
        "month. The Child Tax Credit test looks at the income the award was "
        "based on; the model takes this year's income."
    )
    value_type = bool
    entity = Person
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3262/regulation/3",
        "https://www.legislation.gov.uk/nisr/2006/478/regulation/4",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dhsc.healthy_start
        if p.basic_rate == 0:
            return person.filled_array(False)
        return (
            child_on_universal_credit(person, period, p)
            | child_on_pension_credit(person, period)
            | child_on_older_benefits(person, period, p)
        )
