from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import characteristics


class firm_local_discretionary_rates_relief(Variable):
    value_type = float
    entity = Firm
    label = "Local discretionary business rates relief of the firm"
    documentation = (
        "Relief a council in England, Wales or Scotland gives at its "
        "discretion: in England and Wales hardship relief (LGFA 1988 s.49), "
        "local discretionary relief (s.47) and enterprise zone relief; in "
        "Scotland hardship relief (Local Government (Scotland) Act 1966 "
        "s.25A), relief for charities and other non-profit bodies (Local "
        "Government (Financial Provisions etc.) (Scotland) Act 1962 s.4(5)) "
        "and council schemes (s.3A), with empty property relief, which has "
        "not been confirmed as a council scheme. The firm supplies the share "
        "granted (firm_local_discretionary_rates_relief_share); the model "
        "applies it to the bill left after every other relief, as s.49(3) "
        "does for hardship, so the reliefs never exceed the bill. It is an "
        "amount supplied, not a computed rule. The film studios ceiling is "
        "worked out before it. Northern Ireland has its own hardship relief "
        "(firm_ni_hardship_rates_relief)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1988/41/section/47",
        "https://www.legislation.gov.uk/ukpga/1988/41/section/49",
        "https://www.legislation.gov.uk/ukpga/1962/9/section/3A",
        "https://www.legislation.gov.uk/ukpga/1962/9/section/4",
        "https://www.legislation.gov.uk/ukpga/1966/51/section/25A",
    )

    def formula(firm, period, parameters):
        facts = characteristics(firm, period)
        share = np.clip(
            firm("firm_local_discretionary_rates_relief_share", period), 0, 1
        )
        bill = max_(
            firm("firm_gross_business_rates", period)
            + firm("firm_transitional_relief_supplement", period)
            - firm("firm_business_rates_reliefs_before_special_tax_site", period)
            - firm("firm_special_tax_site_rates_relief", period)
            - firm("firm_film_studio_rates_relief", period)
            - firm("firm_ev_charging_point_rates_relief", period),
            0,
        )
        in_scope = facts.england | facts.wales | facts.scotland
        return where(in_scope, bill * share, 0)
