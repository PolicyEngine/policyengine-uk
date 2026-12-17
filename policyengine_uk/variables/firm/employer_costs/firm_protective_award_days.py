from policyengine_uk.model_api import *


class firm_protective_award_days(Variable):
    value_type = float
    entity = Firm
    label = "Protected period days in protective awards against the firm"
    documentation = (
        "Length in days of the protected period the employment tribunal "
        "finds just and equitable, before the statutory maximum that "
        "firm_protective_award_cost applies (TULRCA 1992 s.189(4)). Leave "
        "out any part of the period for which the employee was still "
        "employed and not otherwise due pay (s.190(4)). One period for all "
        "of the firm's covered employees. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "day"
    reference = [
        dict(
            title="Trade Union and Labour Relations (Consolidation) Act 1992 s.189(4)",
            href="https://www.legislation.gov.uk/ukpga/1992/52/section/189",
        ),
        dict(
            title="Trade Union and Labour Relations (Consolidation) Act 1992 s.190(4)",
            href="https://www.legislation.gov.uk/ukpga/1992/52/section/190",
        ),
    ]
