from policyengine_uk.model_api import *
from policyengine_uk.utils.carer_support_payment_award_weeks import dated_awards


class carer_support_payment(Variable):
    value_type = float
    entity = Person
    label = "Carer Support Payment"
    documentation = (
        "The Carer Support Payment component of Carer Support, which replaces "
        "Carer's Allowance for eligible carers living in Scotland, after the "
        "overlapping-benefit reduction: it is reduced by any overlapping "
        "benefit, such as State Pension, and is £0 where that benefit is at "
        "least as much. The Scottish Carer Supplement paid with it from 15 "
        "March 2026 is a separate component: see scottish_carer_supplement. "
        "Supply qualifying overlaps by award week to apply the weekly deduction "
        "and floor before adding the results. With annual inputs only, the "
        "formula compares annual totals and assumes constant payments."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.mygov.scot/carer-support-payment",
        "https://www.legislation.gov.uk/asp/2018/9/part/4",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/3",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
    )

    def formula(person, period, parameters):
        pre_overlap = person("carer_support_payment_pre_overlap", period)
        overlapping = person("carer_support_payment_overlapping_benefits", period)
        annual_payable = max_(pre_overlap - overlapping, 0)
        weekly = dated_awards(person, period, parameters, pre_overlap)
        if weekly is None:
            return annual_payable
        dated, paid_total, _ = weekly
        return where(dated, paid_total, annual_payable)
