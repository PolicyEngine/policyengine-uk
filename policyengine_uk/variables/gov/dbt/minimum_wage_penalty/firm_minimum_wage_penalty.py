from policyengine_uk.model_api import *


class firm_minimum_wage_penalty(Variable):
    value_type = float
    entity = Firm
    label = "Minimum wage underpayment penalties the firm paid"
    documentation = (
        "Penalties the firm paid in the year in notices of underpayment of "
        "the national minimum wage: 200% of the arrears, at least £100 a "
        "notice, at most £20,000 a worker, halved if paid within 14 days. "
        "Formula: rate times arrears paid later plus the minimum times "
        "notices at the minimum paid later, plus (1 minus the reduction) "
        "times the same for penalties paid within 14 days. The minimum and "
        "the cap are applied through the inputs, which split at them. Paid "
        "to the Secretary of State, a term of firm_penalties_and_awards."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1998/39/section/19A/2026-04-06",
        "https://www.legislation.gov.uk/ukpga/2025/36/section/107",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.dbt.minimum_wage_penalty

        def stage(timing):
            arrears = max_(
                firm(f"firm_minimum_wage_penalty_arrears_paid_{timing}", period), 0
            )
            notices = max_(
                firm(
                    f"firm_minimum_wage_penalty_minimum_notices_paid_{timing}", period
                ),
                0,
            )
            return p.rate * arrears + p.minimum * notices * (p.rate > 0)

        return stage("later") + (1 - p.prompt_payment_reduction) * stage("promptly")
