from policyengine_uk.model_api import *


class firm_protective_award_days(Variable):
    value_type = float
    entity = Firm
    label = "Protected period days in protective awards against the firm"
    documentation = (
        "Length in days of the protected period the employment tribunal "
        "specifies in the protective award: the period it finds just and "
        "equitable (TULRCA 1992 s.189(3) and (4)). firm_protective_award_cost "
        "caps it at the statutory maximum. One period for all of the firm's "
        "covered employees. Not modelled: the days within the period for "
        "which an employee was still employed and not entitled to be paid "
        "under the contract or the notice rules (s.190(4)); the end of the "
        "period on an employee's death (s.190(6)); and loss of entitlement "
        "(s.191). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "day"
    reference = [
        dict(
            title="Trade Union and Labour Relations (Consolidation) Act 1992 s.189(3) and (4)",
            href="https://www.legislation.gov.uk/ukpga/1992/52/section/189",
        ),
        dict(
            title="Trade Union and Labour Relations (Consolidation) Act 1992 s.190",
            href="https://www.legislation.gov.uk/ukpga/1992/52/section/190",
        ),
        dict(
            title="Trade Union and Labour Relations (Consolidation) Act 1992 s.191",
            href="https://www.legislation.gov.uk/ukpga/1992/52/section/191",
        ),
    ]
