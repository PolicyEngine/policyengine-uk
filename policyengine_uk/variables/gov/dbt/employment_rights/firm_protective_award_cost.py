from policyengine_uk.model_api import *
from policyengine_uk.utils.employment_rights import DAYS_IN_WEEK


class firm_protective_award_cost(Variable):
    value_type = float
    entity = Firm
    label = "Firm protective award cost"
    documentation = (
        "Protective awards the firm pays for failing to consult on "
        "collective redundancies: a week's pay for each week of the "
        "protected period, pro rata for part weeks (TULRCA 1992 s.190(2)), "
        "for each covered employee. The protected period is "
        "firm_protective_award_days, the period the tribunal specifies, "
        "capped at gov.dbt.employment_rights.collective_redundancy."
        "protective_award_maximum_days: 90 days, or 180 days for dismissals "
        "taking effect from 6 April 2026 (Employment Rights Act 2025 s.30, "
        "SI 2026/323 reg 3(1) and (6), reg 5). It is a breach award, not a "
        "cost of complying, and not a tax. It is 0 unless all three inputs "
        "(employees, days and weekly pay) are supplied. The model takes one "
        "protected period and one average week's pay for the whole firm. The "
        "tribunal sets the period; the model only applies the maximum. Not "
        "modelled: days in the protected period on which an employee was "
        "still employed by the firm and would not have been due pay under "
        "their contract or statutory notice (s.190(4)); an employee's death "
        "in the period (s.190(6)); loss of the award after a fair dismissal "
        "for another reason, an unreasonable resignation or an unreasonable "
        "refusal of a suitable offer (s.191); and the uplift of up to 25% "
        "under TULRCA s.207A (not a change made by the 2025 Act). The cost "
        "is therefore a maximum for the period found. Supply "
        "firm_protective_award_cost where the amount paid is known. "
        "Negative inputs count as 0. A firm whose firm_region is Northern "
        "Ireland takes Northern Ireland's maximum, 90 days in every year "
        "(Employment Rights (Northern Ireland) Order 1996 art. 217(4)); the "
        "2025 Act's change does not extend there. The rest of the rule is "
        "Great Britain's; Northern Ireland's other protective award "
        "provisions were not checked."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Trade Union and Labour Relations (Consolidation) Act 1992 s.189",
            href="https://www.legislation.gov.uk/ukpga/1992/52/section/189",
        ),
        dict(
            title="Trade Union and Labour Relations (Consolidation) Act 1992 s.190",
            href="https://www.legislation.gov.uk/ukpga/1992/52/section/190",
        ),
        dict(
            title="Employment Rights Act 2025 s.30",
            href="https://www.legislation.gov.uk/ukpga/2025/36/section/30",
        ),
        dict(
            title="The Employment Rights (Northern Ireland) Order 1996 art. 217",
            href="https://www.legislation.gov.uk/nisi/1996/1919/article/217",
        ),
        dict(
            title="Trade Union and Labour Relations (Consolidation) Act 1992 s.191",
            href="https://www.legislation.gov.uk/ukpga/1992/52/section/191",
        ),
        dict(
            title=(
                "The Employment Rights Act 2025 (Commencement No. 2 and "
                "Transitional and Saving Provisions) (Amendment) Regulations "
                "2026 (SI 2026/323), reg 3(1) and (6), reg 5"
            ),
            href="https://www.legislation.gov.uk/uksi/2026/323/made",
        ),
    ]

    def formula(firm, period, parameters):
        p = parameters(period).gov.dbt.employment_rights.collective_redundancy
        employees = max_(firm("firm_protective_award_employees", period), 0)
        weekly_pay = max_(firm("firm_protective_award_weekly_pay", period), 0)
        region = firm("firm_region", period)
        maximum = where(
            region == region.possible_values.NORTHERN_IRELAND,
            p.protective_award_maximum_days_northern_ireland,
            p.protective_award_maximum_days,
        )
        days = min_(max_(firm("firm_protective_award_days", period), 0), maximum)
        return employees * days / DAYS_IN_WEEK * weekly_pay
