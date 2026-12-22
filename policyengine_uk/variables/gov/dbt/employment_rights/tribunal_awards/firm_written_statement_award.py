from policyengine_uk.model_api import *


class firm_written_statement_award(Variable):
    value_type = float
    entity = Firm
    label = "Tribunal awards for not giving a written statement"
    documentation = (
        "Awards the firm paid in the year where a tribunal found it had not "
        "given a written statement of employment particulars (Employment Act "
        "2002 s.38; Northern Ireland Employment (NI) Order 2003 art 27). "
        "Formula: (2 times firm_written_statement_awards_minimum plus 4 times "
        "firm_written_statement_awards_higher) times "
        "firm_written_statement_award_weekly_pay capped at the week's pay "
        "limit for the firm's region. Paid to the employee, a term of "
        "firm_penalties_and_awards. The week's pay limit is coded from 2022-23, "
        "so earlier years give 0 (not modelled)."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2002/22/section/38"

    def formula(firm, period, parameters):
        gov = parameters(period).gov
        p = gov.dbt.employment_rights.written_statement
        region = firm("firm_region", period)
        in_ni = region == region.possible_values.NORTHERN_IRELAND
        limit = where(
            in_ni,
            gov.economy_ni.employment_rights.redundancy.week_pay_limit,
            gov.dbt.employment_rights.redundancy.week_pay_limit,
        )
        limit = limit * where(
            in_ni,
            gov.economy_ni.employment_rights.redundancy.in_effect,
            gov.dbt.employment_rights.redundancy.in_effect,
        )
        weekly_pay = min_(
            max_(firm("firm_written_statement_award_weekly_pay", period), 0), limit
        )
        weeks = (
            max_(firm("firm_written_statement_awards_minimum", period), 0)
            * p.minimum_weeks
            + max_(firm("firm_written_statement_awards_higher", period), 0)
            * p.higher_weeks
        )
        return weeks * weekly_pay
