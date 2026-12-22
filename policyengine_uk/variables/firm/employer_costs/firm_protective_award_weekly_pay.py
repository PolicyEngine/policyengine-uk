from policyengine_uk.model_api import *


class firm_protective_award_weekly_pay(Variable):
    value_type = float
    entity = Firm
    label = "Average week's pay of employees covered by protective awards"
    documentation = (
        "Average gross week's pay (before tax and National Insurance) of the "
        "employees in firm_protective_award_employees, worked out under the "
        "Employment Rights Act 1996 Part 14 Chapter 2 (ss.221 to 229; TULRCA "
        "1992 s.190(5)). The calculation date is the date of the award or, "
        "for an employee dismissed before it, the calculation date for a "
        "redundancy payment under ERA 1996 s.226(5). The limit on a week's "
        "pay in ERA 1996 s.227 does not apply to protective awards, so "
        "supply the uncapped amount. Defaults to 0."
    )
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.obr.average_earnings"
    hidden_input = True
    unit = GBP
    reference = [
        dict(
            title="Trade Union and Labour Relations (Consolidation) Act 1992 s.190(5)",
            href="https://www.legislation.gov.uk/ukpga/1992/52/section/190",
        ),
        dict(
            title="Employment Rights Act 1996 s.221",
            href="https://www.legislation.gov.uk/ukpga/1996/18/section/221",
        ),
        dict(
            title="Employment Rights Act 1996 s.226",
            href="https://www.legislation.gov.uk/ukpga/1996/18/section/226",
        ),
        dict(
            title="Employment Rights Act 1996 s.227",
            href="https://www.legislation.gov.uk/ukpga/1996/18/section/227",
        ),
    ]
