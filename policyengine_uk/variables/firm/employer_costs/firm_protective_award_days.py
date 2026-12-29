from policyengine_uk.model_api import *


class firm_protective_award_days(Variable):
    value_type = float
    entity = Firm
    label = "Protected period days in protective awards against the firm"
    documentation = (
        "The protected period the tribunal finds just and equitable, in "
        "days, before the statutory maximum (TULRCA 1992 s.189(3) and (4)). "
        "firm_protective_award_cost caps it at the maximum. One period for "
        "all of the firm's covered employees. Not modelled: days in the "
        "protected period on which an employee was still employed by the "
        "firm and would not have been due pay under their contract or "
        "statutory notice (s.190(4)); an employee's death in the period "
        "(s.190(6)); and loss of the award after a fair dismissal for "
        "another reason, an unreasonable resignation or an unreasonable "
        "refusal of a suitable offer (s.191). The cost is therefore a "
        "maximum for the period found. Supply firm_protective_award_cost "
        "where the amount paid is known. Defaults to 0."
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
