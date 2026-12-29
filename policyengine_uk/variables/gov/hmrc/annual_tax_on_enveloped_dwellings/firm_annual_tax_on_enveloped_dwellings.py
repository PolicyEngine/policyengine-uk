from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

BANDS = (
    "500k_to_1m",
    "1m_to_2m",
    "2m_to_5m",
    "5m_to_10m",
    "10m_to_20m",
    "over_20m",
)


class firm_annual_tax_on_enveloped_dwellings(Variable):
    value_type = float
    entity = Firm
    label = "Annual tax on enveloped dwellings paid by the firm"
    documentation = (
        "Annual tax on enveloped dwellings on the firm's single-dwelling "
        "interests worth more than £500,000: the sum over six value bands of "
        "the firm's chargeable dwelling-years in the band "
        "(firm_ated_dwelling_years_500k_to_1m to _over_20m) times the band's "
        "annual chargeable amount (Finance Act 2013 s.99(4)). Counting days "
        "within the charge and not relievable gives the relevant fraction for "
        "part of a period (s.99(3)) and the day-by-day reliefs (s.132). A "
        "company, a partnership with a company member or a collective "
        "investment scheme pays it (s.94); a sole trader pays 0, and a "
        "partnership of individuals supplies 0. The chargeable period runs "
        "from 1 April to 31 March, so the amounts in force on 30 April apply "
        "to the whole model year. The 2027-28 amounts are set by s.101 from "
        "September 2026 CPI; the order stating them is not yet made. Later "
        "amounts are indexed by September CPI, rounded down to £50, as s.101 "
        "requires. No household variable covers the tax. Modelled from "
        "2016-17, the first period with all six bands; earlier years give 0. "
        "Not modelled: valuation, including re-banding at the 1 April 2027 "
        "revaluation for 2028-29 onwards (the firm supplies the band), "
        "adjustments under s.106 other than through days, and interests held "
        "jointly by several owners. Dwellings a firm buys at the Stamp Duty "
        "Land Tax flat rate (firm_residential_flat_rate_consideration) should "
        "usually show here as dwelling-years from the year of purchase; no "
        "formula links the two."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2013/29/section/94",
        "https://www.legislation.gov.uk/ukpga/2013/29/section/99",
        "https://www.legislation.gov.uk/ukpga/2013/29/section/101",
        "https://www.legislation.gov.uk/ukpga/2013/29/section/132",
        "https://www.gov.uk/guidance/annual-tax-on-enveloped-dwellings-the-basics",
    )

    def formula_2016(firm, period, parameters):
        amounts = parameters(
            period
        ).gov.hmrc.annual_tax_on_enveloped_dwellings.annual_chargeable_amount
        tax = sum(
            max_(firm(f"firm_ated_dwelling_years_{band}", period), 0)
            * getattr(amounts, f"band_{band}")
            for band in BANDS
        )
        legal_form = firm("firm_legal_form", period)
        is_sole_trader = legal_form == legal_form.possible_values.SOLE_TRADER
        return where(is_sole_trader, 0, tax)
