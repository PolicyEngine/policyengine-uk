from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_agricultural_flat_rate_scheme_member(Variable):
    label = "Member of the VAT agricultural flat rate scheme"
    documentation = (
        "Whether the firm is a flat-rate farmer for the year: it is "
        "certified (firm_agricultural_flat_rate_scheme_certified), is not "
        "registered for VAT voluntarily (an application to register cancels "
        "the certificate, reg 206(1)(h)), its supplies from designated "
        "activities (firm_agricultural_flat_rate_relevant_supplies) are not "
        "over £230,000 (from 1 January 2021, reg 206(1)(i)), and its other "
        "supplies do not make it liable to register (reg 206(1)(f)): its "
        "registration turnover less those supplies is not over the "
        "registration threshold, since s.54(2) disregards them. The tests "
        "are applied to the year's turnover; the test on any 30 days (reg "
        "206(1)(ia)) and the other grounds for cancellation are not "
        "modelled. A member is not registered (firm_vat_registered)."
    )
    entity = Firm
    definition_period = YEAR
    value_type = bool
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/54",
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/206",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.vat
        certified = firm("firm_agricultural_flat_rate_scheme_certified", period)
        voluntary = firm("firm_vat_voluntarily_registered", period)
        relevant = max_(
            firm("firm_agricultural_flat_rate_relevant_supplies", period), 0
        )
        turnover = firm("firm_vat_registration_turnover", period)
        within_limit = relevant <= p.agricultural_flat_rate.leave_threshold
        other_supplies = turnover - relevant
        not_liable = other_supplies <= p.registration.threshold
        return certified & ~voluntary & within_limit & not_liable
