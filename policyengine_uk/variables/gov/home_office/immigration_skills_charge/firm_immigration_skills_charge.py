from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments


class firm_immigration_skills_charge(Variable):
    value_type = float
    entity = Firm
    label = "Immigration skills charge on the firm"
    documentation = (
        "Immigration skills charge, which a sponsor pays each time it "
        "assigns a certificate of sponsorship to a skilled worker "
        "(Immigration Skills Charge Regulations 2017 reg. 3): "
        "firm_skills_charge_certificates times the amount for the first 12 "
        "months, plus firm_skills_charge_further_six_month_periods times the "
        "amount for each further 6 months or part, at the amounts for a small "
        "or charitable sponsor where firm_is_small_or_charitable_sponsor and "
        "otherwise at the amounts for other sponsors. These two amounts "
        "rebuild every row of the Schedule. The charge is due at the date of "
        "assignment, so the amounts are day-weighted over the year from 6 "
        "April to 5 April, assuming certificates are assigned evenly: in "
        "2025-26, 254 days at the amounts from 6 April 2017 and 111 at those "
        "from 16 December 2025. Negative inputs count as 0. A firm that "
        "supplies no firm_employees is charged the small sponsor amounts, so "
        "a sponsoring firm must supply its headcount. Years before 2017-18 "
        "give 0. Not modelled: refunds (reg. 6), when the size test is "
        "applied, and a balance sheet test for the small companies regime."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2014/22/section/70A",
        "https://www.legislation.gov.uk/uksi/2017/499/regulation/3",
        "https://www.legislation.gov.uk/uksi/2017/499/schedule",
        "https://www.legislation.gov.uk/uksi/2025/1324/made",
    )

    def formula_2017(firm, period, parameters):
        certificates = max_(firm("firm_skills_charge_certificates", period), 0)
        further_periods = max_(
            firm("firm_skills_charge_further_six_month_periods", period), 0
        )
        small = firm("firm_is_small_or_charitable_sponsor", period)
        total = 0
        for rates, share in fiscal_year_segments(
            parameters.gov.home_office.immigration_skills_charge.rate,
            period.start.year,
        ):
            small_charge = (
                certificates * rates.small_or_charitable_first_twelve_months
                + further_periods * rates.small_or_charitable_each_further_six_months
            )
            other_charge = (
                certificates * rates.other_first_twelve_months
                + further_periods * rates.other_each_further_six_months
            )
            total += where(small, small_charge, other_charge) * share
        return total
