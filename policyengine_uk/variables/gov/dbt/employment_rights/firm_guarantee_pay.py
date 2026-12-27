from policyengine_uk.model_api import *


class firm_guarantee_pay(Variable):
    value_type = float
    entity = Firm
    label = "Firm guarantee pay"
    documentation = (
        "Guarantee payments the firm owes for workless days, when it cannot "
        "provide work (ERA 1996 ss.28 to 32; Employment Rights (Northern "
        "Ireland) Order 1996 Art. 63): days times the payment for a day "
        "capped at the daily limit. The limit is gov.economy_ni."
        "employment_rights.guarantee_pay.daily_limit where firm_region is "
        "Northern Ireland, and gov.dbt.employment_rights.guarantee_pay."
        "daily_limit elsewhere, including an unknown region. The cap of each "
        "employee's normal working days per week, at most 5, in any 3 months "
        "(s.31(2) to (4)) is the user's to apply in firm_guarantee_pay_days. "
        "Guarantee pay is wages, inside firm_paybill, but the law fixes it for "
        "days the firm gets no work, so it is a statutory cost; do not add it "
        "to the paybill. Not modelled: the one-month service condition, and "
        "the exclusions for industrial action, refusing suitable alternative "
        "work and exemption orders (ss.29 and 35). Limits are confirmed from "
        "6 April 2022, so years before then give 0. Negative inputs count as "
        "0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/28",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/30",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/31",
        "https://www.legislation.gov.uk/nisi/1996/1919/article/63",
    )

    def formula(firm, period, parameters):
        gov = parameters(period).gov
        gb = gov.dbt.employment_rights.guarantee_pay
        ni = gov.economy_ni.employment_rights.guarantee_pay
        region = firm("firm_region", period)
        in_ni = region == region.possible_values.NORTHERN_IRELAND
        limit = where(in_ni, ni.daily_limit, gb.daily_limit)
        in_effect = where(in_ni, ni.in_effect, gb.in_effect)
        days = max_(firm("firm_guarantee_pay_days", period), 0)
        daily_pay = max_(firm("firm_guarantee_pay_daily_pay", period), 0)
        return in_effect * days * min_(daily_pay, limit)
