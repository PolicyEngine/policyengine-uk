from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import characteristics


class firm_ev_charging_point_rates_relief(Variable):
    value_type = float
    entity = Firm
    label = "Electric vehicle charging point rates relief of the firm"
    documentation = (
        "Electric vehicle charging point relief: 100% of the chargeable "
        "amount for a separately rated charging point or EV-only forecourt "
        "(firm_is_ev_charging_point). England: discretionary relief under "
        "LGFA 1988 s.47, refunded by section 31 grant, for 2026-27 to "
        "2035-36, for occupied property (MHCLG guidance para 12). Councils may backdate it to 1 April "
        "2023; the backdated years are not modelled. Scotland: 2026-27 to "
        "2035-36 (SSI 2026/68 reg 8(1)), with no occupation condition. The MHCLG guidance orders reliefs as improvement relief, "
        "transitional relief, other mandatory reliefs, then section 47 "
        "reliefs: Supporting Small Business, charitable top-ups, other "
        "centrally funded reliefs including freeports, then this relief. So "
        "it comes last here, after freeport and investment zone relief and "
        "film studios relief, and takes all that is left of the bill."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.uk/government/publications/business-rates-electric-vehicle-charging-points-relief-local-authority-guidance/business-rates-electric-vehicle-charging-points-relief-local-authority-guidance",
        "https://www.legislation.gov.uk/ssi/2026/68/made",
        "https://www.gov.scot/publications/local-government-finance-circular-7-2026-non-domestic-rates-relief-guidance/pages/non-domestic-rates-relief-information-for-scottish-local-authorities/",
    )

    def formula(firm, period, parameters):
        rates = parameters(period).gov.hmrc.business_rates
        facts = characteristics(firm, period)
        england = (
            facts.england & rates.reliefs.ev_charging_point.in_effect & facts.occupied
        )
        scotland = facts.scotland & rates.scotland.ev_charging_point.in_effect
        eligible = (england | scotland) & firm("firm_is_ev_charging_point", period)
        bill = max_(
            firm("firm_gross_business_rates", period)
            + firm("firm_transitional_relief_supplement", period)
            - firm("firm_business_rates_reliefs_before_special_tax_site", period)
            - firm("firm_special_tax_site_rates_relief", period)
            - firm("firm_film_studio_rates_relief", period),
            0,
        )
        return where(eligible, bill, 0)
