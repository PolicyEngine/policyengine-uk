from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import (
    bills_before_other_reliefs,
    characteristics,
    scotland_hospitality_reliefs,
    scotland_mandatory_reliefs,
    total_over_properties,
    transitional_bills,
)
from policyengine_uk.utils.special_tax_sites import rates_relief_open
from policyengine_uk.variables.firm.firm_special_tax_site import FirmSpecialTaxSite


class firm_special_tax_site_rates_relief(Variable):
    value_type = float
    entity = Firm
    label = "Freeport and investment zone business rates relief of the firm"
    documentation = (
        "Discretionary relief on property newly occupied, or new space, on a "
        "freeport or investment zone tax site, refunded to councils by "
        "government: England and Wales under LGFA 1988 s.47 with s.31 "
        "grants, Scotland under the Local Government (Financial Provisions "
        "etc.) (Scotland) Act 1962 s.3A. It applies to the bill after "
        "the reliefs before it, at the relief rate times "
        "firm_special_tax_site_rates_relief_share. Only where the site is in "
        "the nation the firm's bill is worked out for (firm_region), and in "
        "the years relief can run: from the first designation of that kind "
        "of site to 5 years after the last start date (30 September 2031 for "
        "English freeports, 31 March 2034 for Welsh freeports, 30 September "
        "2034 for the rest, and applications by a date in 2036, still to be "
        "confirmed, for Scottish investment zones). Only "
        "for occupied property: the relief is for property newly occupied. As "
        "for the other reliefs, firm_property_occupied covers all the firm's "
        "properties. An "
        "English investment zone site connected to a freeport is assumed to "
        "follow investment zone rates years; no guidance covers it. In "
        "Scotland, where charitable relief or the Small Business Bonus Scheme "
        "applies to a property, that relief is given there and the site "
        "relief is not (circular 4/2024 para 20, circular 9/2026); the "
        "circulars name charitable relief, and the Bonus Scheme is taken to "
        "be the same kind of relief. Site relief on the firm's other "
        "properties stays. The model does not know which property is on the "
        "site, so in Scotland the relief is at most the bill left on the "
        "properties with neither relief, and a firm treated as one property "
        "gets none where either relief applies. Enterprise "
        "zone relief, which a property gets instead, is supplied in "
        "firm_local_discretionary_rates_relief_share, so set only one. "
        "Scotland's Business Growth Accelerator, which the circulars apply "
        "first, is in firm_business_rates_reliefs_before_special_tax_site, "
        "so site relief applies to the bill after it."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.uk/government/publications/freeports-business-rates-relief-local-authority-guidance/freeports-business-rates-relief-local-authority-guidance",
        "https://www.gov.uk/government/publications/investment-zones-business-rates-relief-scheme-guidance-for-local-authorities/investment-zone-business-rates-relief-local-authority-guidance",
        "https://www.gov.scot/publications/local-government-finance-circular-4-2024/pages/non-domestic-rates-relief/",
        "https://www.gov.scot/publications/local-government-finance-circular-9-2026/pages/investment-zones-non-domestic-rates-relief/",
        "https://www.gov.wales/freeports-non-domestic-rates-relief-html",
        "https://www.gov.wales/investment-zones-non-domestic-rates-relief-guidance",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.hmrc.special_tax_sites.business_rates.rate
        site = firm("firm_special_tax_site", period)
        region = firm("firm_region", period)
        regions = region.possible_values
        in_england = firm("firm_rates_in_england", period)
        in_scotland = region == regions.SCOTLAND
        in_wales = region == regions.WALES
        site_in_england = (
            (site == FirmSpecialTaxSite.ENGLAND_FREEPORT)
            | (site == FirmSpecialTaxSite.ENGLAND_INVESTMENT_ZONE_IN_FREEPORT)
            | (site == FirmSpecialTaxSite.ENGLAND_INVESTMENT_ZONE)
        )
        site_in_scotland = (site == FirmSpecialTaxSite.SCOTLAND_GREEN_FREEPORT) | (
            site == FirmSpecialTaxSite.SCOTLAND_INVESTMENT_ZONE
        )
        site_in_wales = (site == FirmSpecialTaxSite.WALES_FREEPORT) | (
            site == FirmSpecialTaxSite.WALES_INVESTMENT_ZONE
        )
        same_nation = (
            (site_in_england & in_england)
            | (site_in_scotland & in_scotland)
            | (site_in_wales & in_wales)
        )
        bill = max_(
            firm("firm_gross_business_rates", period)
            + firm("firm_transitional_relief_supplement", period)
            - firm("firm_business_rates_reliefs_before_special_tax_site", period),
            0,
        )
        share = np.clip(firm("firm_special_tax_site_rates_relief_share", period), 0, 1)
        eligible = (
            same_nation
            & rates_relief_open(firm, period, parameters)
            & firm("firm_property_occupied", period)
        )
        # In Scotland, a mandatory relief with no time limit (charitable
        # relief or the Small Business Bonus Scheme) is given instead on the
        # property that has it, so only the bill on the other properties can
        # be relieved.
        facts = characteristics(firm, period)
        mandatory = scotland_mandatory_reliefs(firm, period, parameters)
        net_bills = max_(
            bills_before_other_reliefs(firm, period, parameters)
            - scotland_hospitality_reliefs(firm, period, parameters)
            - transitional_bills(firm, period, parameters).small_business_relief,
            0,
        )
        bill_without_mandatory_relief = where(
            facts.by_property,
            total_over_properties(facts, where(mandatory > 0, 0, net_bills)),
            where(mandatory[0] > 0, 0, bill),
        )
        relieved = where(
            site_in_scotland,
            min_(share * bill, bill_without_mandatory_relief),
            share * bill,
        )
        return where(eligible, rate * relieved, 0)
