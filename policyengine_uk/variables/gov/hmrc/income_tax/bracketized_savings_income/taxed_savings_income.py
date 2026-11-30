from policyengine_uk.model_api import *


class taxed_savings_income(Variable):
    value_type = float
    entity = Person
    label = "Savings income charged at the basic, higher or additional rate"
    documentation = (
        "Adds the savings amounts in the basic, higher and additional rate bands "
        "after removing the starting-rate and savings nil-rate amounts. The amounts "
        "charged at zero still occupy their place in the bands."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax Act 2007 s. 11D",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/11D",
        ),
        dict(
            title="Income Tax Act 2007 s. 12",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/12",
        ),
        dict(
            title="Income Tax Act 2007 s. 12A",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/12A",
        ),
        dict(
            title="Income Tax Act 2007 s. 16",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/16",
        ),
    ]
    unit = GBP

    adds = [
        "basic_rate_savings_income",
        "higher_rate_savings_income",
        "add_rate_savings_income",
    ]
