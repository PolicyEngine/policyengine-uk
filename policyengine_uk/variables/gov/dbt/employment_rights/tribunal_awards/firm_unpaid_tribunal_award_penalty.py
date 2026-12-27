from policyengine_uk.model_api import *


class firm_unpaid_tribunal_award_penalty(Variable):
    value_type = float
    entity = Firm
    label = "Penalties the firm paid for not paying tribunal awards"
    documentation = (
        "Penalties the firm paid in the year for not paying sums awarded by "
        "employment tribunals in Great Britain (Employment Tribunals Act "
        "1996 s.37F): 50% of the unpaid sum, at least £100 and at most "
        "£5,000, halved if paid within 14 days. Formula: for each payment "
        "stage, sums under £200 times £100, plus 50% of sums from £200 to "
        "£10,000, plus sums over £10,000 times £5,000; the stage paid "
        "within 14 days is halved. Interest on the award "
        "(firm_tribunal_award_interest) is separate. Paid to the Secretary "
        "of State, a term of firm_penalties_and_awards."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1996/17/section/37F"

    def formula(firm, period, parameters):
        p = parameters(period).gov.dbt.employment_rights.unpaid_award_penalty

        def stage(timing):
            small = max_(
                firm(f"firm_unpaid_award_sums_under_200_penalised_{timing}", period), 0
            )
            middle = max_(
                firm(f"firm_unpaid_award_sums_200_to_10000_penalised_{timing}", period),
                0,
            )
            large = max_(
                firm(f"firm_unpaid_award_sums_over_10000_penalised_{timing}", period), 0
            )
            return small * p.minimum + middle * p.rate + large * p.maximum

        return stage("later") + (1 - p.prompt_payment_reduction) * stage("promptly")
