from policyengine_uk.model_api import *

REFERENCES = [
    dict(
        title="The Industrial Training Levy (Construction Industry Training Board) Order 2022 (SI 2022/492), arts 7 to 9",
        href="https://www.legislation.gov.uk/uksi/2022/492/made",
    ),
    dict(
        title="The Industrial Training Levy (Construction Industry Training Board) Order 2025 (SI 2025/525), arts 7 to 9",
        href="https://www.legislation.gov.uk/uksi/2025/525/made",
    ),
    dict(
        title="The Industrial Training Levy (Construction Industry Training Board) Order 2026 (SI 2026/349), arts 7 to 9",
        href="https://www.legislation.gov.uk/uksi/2026/349/made",
    ),
]


class firm_citb_levy(Variable):
    value_type = float
    entity = Firm
    label = "Firm CITB levy"
    documentation = (
        "The Construction Industry Training Board levy for the levy year that "
        "begins in the model year: a rate on PAYE pay "
        "(firm_citb_paye_payroll) plus a higher rate on net CIS payments to "
        "sub-contractors (firm_citb_cis_net_payments). Nothing is due where "
        "the two together are under the exemption threshold, and the levy is "
        "halved where they are under the reduction threshold. Only for a "
        "firm in scope (firm_citb_in_scope) and in Great Britain; a firm "
        "whose region is UNKNOWN is treated as in Great Britain. In a model "
        "year no Order covers yet, the last Order's rates and thresholds are "
        "carried forward, not a forecast. In firm_statutory_levies through the fee "
        "table row gov.fees.citb.levy."
    )
    definition_period = YEAR
    unit = GBP
    reference = REFERENCES

    def formula(firm, period, parameters):
        p = parameters(period).gov.fees.citb.levy
        payroll = max_(firm("firm_citb_paye_payroll", period), 0)
        cis = max_(firm("firm_citb_cis_net_payments", period), 0)
        wage_bill = payroll + cis
        levy = p.rate.paye * payroll + p.rate.cis * cis
        reduced = wage_bill < p.reduction.threshold
        levy = where(reduced, levy * (1 - p.reduction.rate), levy)
        region = firm("firm_region", period)
        in_gb = region != region.possible_values.NORTHERN_IRELAND
        due = (
            p.in_force
            & firm("firm_citb_in_scope", period)
            & in_gb
            & (wage_bill >= p.exemption_threshold)
        )
        return where(due, levy, 0)
