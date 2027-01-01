from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import explicitly_false_rows
from policyengine_uk.utils.supplied_inputs import supplied_input, supplied_rows
from policyengine_uk.variables.gov.local_authorities.council_tax.council_tax_band_after_disabled_band_reduction import (
    band_after_reduction,
    band_for_rebates,
    exclude_nonliable_scottish_residents,
)
from policyengine_uk.variables.gov.local_authorities.council_tax.is_council_tax_exempt_dwelling import (
    only_exempt_occupants,
)


def qualified_last_year(household, period, parameters):
    """Homes whose entries for the year that holds 14 February 2022, the day
    that counts (Circular 2/2022 para 31), show the band award: somebody was
    liable (paras 6 and 12), also as a partner or a resident owner, they had a
    bill, they received Council Tax Reduction (para 10) or the home was exempt
    (para 16)."""
    last_year = period.last_year
    # These are Scottish homes, also where last year's region isn't entered.
    qualified = household(
        "is_council_tax_exempt_dwelling", last_year
    ) | only_exempt_occupants(household, last_year, parameters)
    # Calculated answers for that year would fill in what nobody entered.
    liable = supplied_input(
        household.members, "council_tax_reduction_liable_person", last_year
    )
    if liable is not None:
        qualified = qualified | household.any(liable)
    reported = supplied_rows(household, "council_tax_reduction", last_year)
    if reported.any():
        reduction = household("council_tax_reduction", last_year)
        qualified = qualified | (reported & (reduction > 0))
    # The same two facts, entered for a person or a family.
    person = household.members
    shown = person("council_tax_liable_only_as_spouse", last_year) | (
        person("council_tax_benefit_reported", last_year) > 0
    )
    family = person.benunit
    entered = supplied_rows(family, "council_tax_benefit", last_year)
    if entered.any():
        award = family("council_tax_benefit", last_year)
        shown = shown | (family.project(entered) & (award > 0))
    # A resident owner is liable before anybody else (LGFA 1992 s.75(2)(a)).
    tenure = household("tenure_type", last_year)
    kinds = tenure.possible_values
    owned = (tenure == kinds.OWNED_OUTRIGHT) | (tenure == kinds.OWNED_WITH_MORTGAGE)
    p = parameters(period).gov.treasury.energy_bills_rebate.council_tax_rebate
    in_band = supplied_rows(household, "council_tax_band", last_year) & np.isin(
        band_after_reduction(household, last_year).decode_to_str(), list(p.bands)
    )
    denied = explicitly_false_rows(
        person, "council_tax_reduction_liable_person", last_year
    )
    adult = person("age", last_year) >= 18
    owner = owned & in_band & household.any(adult & ~denied)
    # A bill after discounts is the residents' own.
    billed = household("council_tax", last_year) > 0
    return qualified | owner | billed | household.any(shown)


class ebr_council_tax_rebate(Variable):
    label = "Council Tax Rebate (EBR)"
    documentation = (
        "Council Tax discount under the Energy Bills Rebate. English billing "
        "authorities paid the £150 Council Tax Rebate to households in bands A "
        "to D (billing authority guidance, paragraphs 2 and 11). Scottish "
        "councils paid the Cost of Living Award and Welsh councils the Cost of "
        "Living Support Scheme, £150 each, to bands A to D and to Council Tax "
        "Reduction recipients in any band (Local Government Finance Circular "
        "2/2022, paragraphs 6, 10 and 12; Welsh guide, conditions A and B). "
        "Northern Ireland levies domestic rates, not council tax, and had no "
        "Council Tax Rebate; its households received the £600 Energy Bills "
        "Support Scheme payment. Scottish councils tested receipt on 14 "
        "February 2022 and Welsh councils on 15 February 2022. The model reads "
        "council_tax_reduction for the whole year. Councils in all three "
        "nations also paid band E homes they charged at band D under the "
        "disabled band reduction (England's paragraph 11(i), Scotland's "
        "paragraph 12, Wales's condition B). The model pays those homes when "
        "has_council_tax_disabled_band_reduction is supplied. In Scotland "
        "a non-exempt home loses the band award if every adult explicitly "
        "reports no liability, unless any family reports specified or "
        "temporary accommodation for 2022-23 or for 2021-22, the year that "
        "holds 14 February 2022, or the entries for 2021-22 show a liable "
        "resident, an owner in bands A to D, a council tax bill, Council Tax "
        "Reduction or an exempt home. This preserves the band award for refuges "
        "and temporary accommodation without modelling the full separate "
        "route in paragraph 18. The model leaves exempt homes unchanged "
        "and doesn't apply all exemption rules (paragraphs 15 and 16). "
        "In Scotland, "
        "council_tax_reduction includes the separate reduction for bands E "
        "to H and second adult rebate for excluded working-age students."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.gov.uk/government/publications/the-council-tax-rebate-2022-23-billing-authority-guidance/support-for-energy-bills-the-council-tax-rebate-2022-23-billing-authority-guidance",
        "https://www.gov.scot/publications/local-government-finance-circular-2-2022-guidance-to-local-authorities-april-2022-cost-of-living-award/",
        "https://www.gov.wales/cost-living-support-scheme-guide-local-authorities-html",
        "https://www.legislation.gov.uk/nisi/1977/2157/contents",
    )

    def formula(household, period, parameters):
        p = parameters(period).gov.treasury.energy_bills_rebate.council_tax_rebate
        country = household("country", period)
        # All three nations paid by the band after the disabled band reduction.
        in_qualifying_band = np.isin(
            band_for_rebates(household, period, p.disabled_band_reduction_countries),
            list(p.bands),
        )
        # Scottish and Welsh councils also paid Council Tax Reduction recipients
        # in any band; English billing authorities paid by band alone.
        pays_reduction_recipients = np.isin(
            country.decode_to_str(), list(p.council_tax_reduction_countries)
        )
        receives_reduction = household("council_tax_reduction", period) > 0
        by_reduction = pays_reduction_recipients & receives_reduction
        if p.amount:
            # Circular 2/2022 para 18: protect the existing band award if
            # any family is in a refuge or temporary accommodation. The day
            # that counts, 14 February 2022 (para 31), is in the year before.
            scottish = country == country.possible_values.SCOTLAND
            name = "in_specified_or_temporary_accommodation"
            accommodation = household.members.benunit(
                name, period
            ) | household.members.benunit(name, period.last_year)
            protected = scottish & in_qualifying_band & household.any(accommodation)
            needs_check = in_qualifying_band & ~by_reduction & ~protected
            kept = exclude_nonliable_scottish_residents(
                household, period, needs_check, country
            )
            refused = needs_check & ~kept
            if refused.any():
                kept = kept | (
                    refused & qualified_last_year(household, period, parameters)
                )
            in_qualifying_band = protected | kept
        eligible = in_qualifying_band | by_reduction
        # Northern Ireland has no council tax bands, so its input band means
        # nothing here (the enhanced FRS gives every NI household band A).
        has_council_tax = country != country.possible_values.NORTHERN_IRELAND
        return has_council_tax * eligible * p.amount
