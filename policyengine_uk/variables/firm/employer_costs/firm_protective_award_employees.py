from policyengine_uk.model_api import *


class firm_protective_award_employees(Variable):
    value_type = float
    entity = Firm
    label = "Employees covered by protective awards against the firm"
    documentation = (
        "Number of employees covered by protective awards made against the "
        "firm for redundancy dismissals taking effect in the year, where it "
        "failed to consult (TULRCA 1992 s.189). Used by "
        "firm_protective_award_cost. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "person"
    reference = [
        dict(
            title="Trade Union and Labour Relations (Consolidation) Act 1992 s.189",
            href="https://www.legislation.gov.uk/ukpga/1992/52/section/189",
        ),
    ]
