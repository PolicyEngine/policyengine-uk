from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.firm_business_rates import (
    bills_before_other_reliefs,
    characteristics,
    property_values,
    total_over_properties,
    wales_small_business_share,
)


class firm_business_rates_main_reliefs(Variable):
    value_type = float
    entity = Firm
    label = "Business rates reliefs of the firm before the reliefs on what is left of the bill"
    documentation = (
        "Business rates reliefs and exemptions of the firm that come before "
        "the reliefs worked out on what is left of the bill (the list "
        "RESIDUAL_RELIEFS in policyengine_uk/utils/firm_business_rates.py, "
        "added in firm_business_rates_reliefs_before_special_tax_site), "
        "with "
        "transitional relief (firm_transitional_relief) and the small "
        "business schemes that go with it "
        "(firm_supporting_small_business_relief) where an earlier rateable "
        "value is given. "
        "England: empty property, charitable, small business, retail "
        "hospitality and leisure, and pubs and live music venues reliefs; "
        "improvement, partly occupied, heat network, public lavatories and "
        "rural relief and the small business rate relief grace period come "
        "after these, on what is left of the bill; local discretionary "
        "reliefs are not modelled. "
        "Wales: mandatory charitable relief (80%) and small business rates "
        "relief, 100% at or below £6,000 tapering to 0% at £12,000 (the bill "
        "divided by E, 6,000 over the rateable value less £6,000, to three "
        "decimal places, WSI 2017/1229 art 11(3)), for an "
        "occupied property. The law relieves at most two of the ratepayer's "
        "properties in each local authority, each at its own rateable value, "
        "those with the highest notional value (WSI 2017/1229 arts 11 and "
        "12). This needs firm_largest_property_rateable_value and "
        "firm_n_local_authorities. Without them the firm's total is treated "
        "as one property, so relief can be understated for a firm with two "
        "properties, and one with three or more gets none. Where both apply "
        "the charity calculation is used (LGFA 1988 Schedule 4ZA para 9; "
        "s.43(8B) before April 2024), so a charity gets 80% even where SBRR "
        "would give more. The child care and post office conditions (WSI "
        "2017/1229 arts 8, 9 and 11) give 100% to registered child care "
        "property up to £100,000 (firm_is_wales_childcare_property) and to "
        "a post office up to £9,000, and 50% to a post office from £9,001 "
        "to £12,000 (firm_is_wales_post_office), post office from 1 April 2018 and child care from 1 April 2019; such "
        "property is outside the two-property limit, and gets the larger "
        "relief where it also meets the rateable value conditions. Not "
        "modelled in Wales: the properties barred from SBRR by art 2 (advertising, "
        "parking, sewage works, electronic communications apparatus, cash "
        "machines, beach huts, council, police or Crown property and that "
        "of not-for-profit bodies and clubs), which get relief here, the independent school exclusion from charitable "
        "relief, and discretionary top-ups. Empty property relief "
        "(firm_empty_property_rates_exemption) follows WSI 2008/2499: 3 "
        "months, 6 for qualifying industrial property, and the whole year "
        "below £2,600. Retail, "
        "leisure and hospitality relief (2025-26 and 2026-27) is "
        "firm_wales_rhl_rates_relief, on the bill left after the other "
        "reliefs. "
        "Scotland: mandatory charitable relief (80%) and Small Business Bonus "
        "Scheme relief. For a firm with one property, 100% at or below £12,000, tapering to "
        "25% at £15,000 and to 0% at £20,000, for an occupied property. For "
        "several properties, 100% if they total £12,000 or less, and up to a "
        "total of £35,000, 25% on each property up to £15,000, tapering to "
        "0% at £20,000; this needs firm_largest_property_rateable_value, and "
        "without it there is none. In 2022-23 there was no taper: 100% up "
        "to a cumulative £15,000, and 25% on each property up to £18,000 up "
        "to a cumulative £35,000 (SSI 2022/48 reg 3). From 2027-28 "
        "(Scottish Budget 2027-28, announced, not yet law), property in a "
        "retail, hospitality or leisure class (firm_rates_relief_property_class) "
        "gets 100% at or below £18,000, or a cumulative £18,000, then 25% "
        "tapering to 0% at £21,000. The taper shape and the several-property "
        "rule (25% on each property of £18,000 or less up to a total of "
        "£35,000) are model assumptions; the Budget text gives 25% only for "
        "a cumulative £18,000 to £21,000. From 2027-28 (announced, not yet "
        "law) a tobacco or vape shop (firm_is_tobacco_or_vape_shop) gets no "
        "SBBS or retail, hospitality and leisure relief. SBBS is reduced by "
        "any charitable relief, "
        "but not below nil (levying regulations, regulation 3(4)), so a "
        "charity gets the larger of the two. Not modelled in Scotland: the "
        "excluded uses of SBBS (advertising, betting, parking, payday lending "
        "and, from 2026-27, unlicensed short-term lets and most deer forests "
        "and shootings), the independent school exclusion from "
        "charitable relief, discretionary top-ups and empty property relief "
        "(devolved to councils from 1 April 2023). Fresh Start, Business "
        "Growth Accelerator, day nursery, rural and district heating relief "
        "come after these, on what is left of the bill. "
        "Hospitality and retail, hospitality and leisure relief, including "
        "the islands relief, is firm_scotland_hospitality_rates_relief, on "
        "what is left of each property's bill after the Bonus Scheme or "
        "charitable relief. "
        "Northern Ireland, from 2023-24: a charity's occupied property is "
        "exempt (Rates (NI) Order 1977 Art 41); small business rate relief "
        "is 50% at a net annual value up to £2,000, 25% up to £5,000 and "
        "20% up to £15,000, for a wholly occupied, non-industrial property "
        "of a firm with at most three properties, to 31 March 2027 (SR "
        "2010/4 reg 3; SR 2026/45); and unoccupied property is charged half "
        "the bill after its first three months empty, and nothing below "
        "£2,000 or for industrial property (Sch 8A; SR 2011/36). An "
        "occupied property derated as industrial "
        "(firm_northern_ireland_industrial_derating) is rated on 30% of its "
        "net annual value from 2011-12 (Sch 7 para 4(2); SR 2011/73), so 70% "
        "of the bill is relieved, and gets no small business rate relief "
        "(SR 2010/4 Sch para 9). The bands "
        "are applied to each property where "
        "firm_largest_property_rateable_value is given, and to the firm's "
        "total otherwise. Not modelled in "
        "Northern Ireland: freight derating, sport and "
        "recreation relief, the post office bands and other exclusions "
        "from small business relief (Back in Business and hardship relief "
        "come after these, on what is left of the bill), "
        "part-exempt apportionment, the contiguous-hereditaments rule, the "
        "other unoccupied-property exclusions (such as listed buildings and "
        "insolvency) and any exemption of unoccupied charity property, "
        "which is charged like other unoccupied property here."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ukpga/1988/41/schedule/4ZA",
        "https://www.legislation.gov.uk/ukpga/1988/41/section/43/2023-04-01",
        "https://www.legislation.gov.uk/ukpga/1962/9/section/4",
        "https://www.legislation.gov.uk/ssi/2026/68/regulation/3/made",
        "https://businesswales.gov.wales/non-domestic-rates-small-business-rates-relief",
        "https://www.gov.scot/publications/local-government-finance-circular-7-2026-non-domestic-rates-relief-guidance/pages/non-domestic-rates-relief-information-for-scottish-local-authorities/",
        "https://www.legislation.gov.uk/nisi/1977/2157/article/41",
        "https://www.legislation.gov.uk/nisr/2010/4",
        "https://www.legislation.gov.uk/nisi/1977/2157/schedule/8A",
        "https://www.legislation.gov.uk/nisr/2011/36",
        "https://www.legislation.gov.uk/nisi/1977/2157/schedule/7/part/4",
        "https://www.legislation.gov.uk/nisr/2011/73/made",
        "https://www.legislation.gov.uk/nisr/2010/4/schedule",
    ]

    def formula(firm, period, parameters):
        rates = parameters(period).gov.hmrc.business_rates
        facts = characteristics(firm, period)
        values = property_values(firm, period, facts)
        bills = bills_before_other_reliefs(firm, period, parameters)
        transitional = firm("firm_transitional_relief", period)
        supporting = firm("firm_supporting_small_business_relief", period)
        charitable = firm("firm_charitable_rate_relief", period)

        england = add(
            firm,
            period,
            [
                "firm_empty_property_rates_exemption",
                "firm_charitable_rate_relief",
                "firm_small_business_rate_relief",
                "firm_retail_hospitality_leisure_rate_relief",
                "firm_pubs_and_live_music_venues_rate_relief",
            ],
        )

        # Where charitable relief and SBRR both apply in Wales, the chargeable
        # amount follows the charity calculation (Sch 4ZA para 9; s.43(8B)).
        wales_sbrr = total_over_properties(
            facts, bills * wales_small_business_share(rates, facts, values)
        )
        wales = where(facts.charity, charitable, wales_sbrr) + add(
            firm,
            period,
            ["firm_wales_rhl_rates_relief", "firm_empty_property_rates_exemption"],
        )

        scotland = add(
            firm,
            period,
            [
                "firm_scotland_small_business_and_charitable_relief",
                "firm_scotland_hospitality_rates_relief",
            ],
        )

        # Northern Ireland
        ni = rates.northern_ireland
        if ni.modelled:
            sb = ni.small_business
            sbrr_rate = sb.relief_rate.calc(values.flatten(), right=True).reshape(
                values.shape
            )
            derated = facts.ni_industrial_derating
            sbrr_eligible = (
                sb.in_effect
                & facts.occupied
                & ~facts.industrial
                & ~derated
                & (facts.n_properties <= sb.max_properties)
            )
            sbrr = where(sbrr_eligible, bills * sbrr_rate, 0)
            derating = where(
                derated, bills * (1 - ni.industrial_derating.rateable_share), 0
            )
            occupied_relief = where(facts.charity, bills, sbrr + derating)
            u = ni.unoccupied
            free_months_this_year = clip(
                u.free_months - firm("firm_months_empty", period), 0, MONTHS_IN_YEAR
            )
            charged = (
                bills
                * u.rate
                * (MONTHS_IN_YEAR - free_months_this_year)
                / MONTHS_IN_YEAR
            )
            exempt = facts.industrial | (values < u.exempt_nav_threshold)
            unoccupied_relief = where(exempt, bills, bills - charged)
            northern_ireland = total_over_properties(
                facts, where(facts.occupied, occupied_relief, unoccupied_relief)
            )
        else:
            northern_ireland = 0
        other_reliefs = select(
            [facts.wales, facts.scotland, facts.northern_ireland],
            [wales, scotland, northern_ireland],
            default=england,
        )
        return other_reliefs + transitional + supporting
