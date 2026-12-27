from policyengine_uk.model_api import *


class firm_special_tax_site_employees(Variable):
    value_type = float
    entity = Firm
    label = "Firm employees eligible for special tax site National Insurance relief"
    documentation = (
        "Employees whose earnings can be relieved this year, each counted as "
        "the share of the year for which relief runs (an employee relieved "
        "for 6 months counts 0.5). Relief is under National Insurance "
        "Contributions Act 2022 s.1, for a new employment begun between "
        "6 April 2022 and the site's sunset date, within its first three "
        "years, in a qualifying period in which the employer expects 60% or "
        "more of the employee's time in one special tax site, and with no "
        "employment by the employer or a connected person in the previous two "
        "years (s.2). Leave out employees for whom the under-21, apprentice "
        "or veterans relief is used instead (s.1(1)(c))."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    reference = "https://www.legislation.gov.uk/ukpga/2022/9/section/2"
