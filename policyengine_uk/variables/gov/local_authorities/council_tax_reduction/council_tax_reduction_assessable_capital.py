from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import (
    SECURED_DEBT,
    exact_amount,
    precise_share_split,
)
from policyengine_uk.utils.part_2_capital import equitable_life_capital_total
from policyengine_uk.variables.gov.dwp._person_capital_pool import (
    SHARE_PARTS,
    household_sources,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_scotland_scheme,
    is_wales_scheme,
)
from policyengine_uk.variables.household.demographic.country import Country


class council_tax_reduction_assessable_capital(Variable):
    value_type = float
    entity = BenUnit
    label = "Capital for Council Tax Reduction tariff income"
    documentation = (
        "Capital used to calculate Council Tax Reduction tariff income. "
        "For the separate capital limit test on the Scottish pensioner "
        "general route, simulated_council_tax_reduction_benunit adds the "
        "applicant's and partner's Part 2 capital to this figure. That "
        "capital yields no tariff income. The Scottish pensioner general route "
        "counts retained Equitable Life payments as ordinary capital for "
        "both tests. On their pensioner general routes, Wales treats them "
        "as Part 2 capital for the £10,000 income threshold and England "
        "disregards them under Schedule 6 Part 1. "
        "The pensioner schemes disregard the whole "
        "capital of an applicant who, or whose partner, is in receipt of "
        "Pension Credit guarantee credit, and use the Secretary of State's "
        "Pension Credit assessment of capital where the award is savings "
        "credit only. Where an applicant who is not a pensioner, or their "
        "partner, has an award of Universal Credit "
        "(council_tax_reduction_universal_credit_award, which includes an "
        "award the benefit cap or deductions reduce to nil), the schemes use "
        "the Secretary of State's assessment of capital for that award "
        "(uc_assessable_capital), except the Scottish scheme from April 2022, "
        "under which the authority calculates capital itself. The Welsh "
        "scheme, and the Scottish scheme before April 2022, disregard the "
        "whole capital of an applicant on Income Support, income-based "
        "Jobseeker's Allowance or income-related Employment and Support "
        "Allowance; the English local schemes that do the same apply it in "
        "their own formulas. Otherwise the household's capital stands in for "
        "the applicant's: savings, shares and other share-like holdings, land "
        "and property other than the home "
        "(gov.local_authorities.council_tax_reduction.capital.sources). Land, "
        "property and directly held shares are valued at market value less 10% "
        "for the expenses of sale, and land and property then less any debt "
        "secured on them (which defaults to nil because the survey does not "
        "record it). Unit and investment trusts and stocks and shares ISAs "
        "count at full value, as in the DWP capital assessments. Where the "
        "data tie a stocks and shares ISA to a member who is neither the "
        "applicant nor their partner, such as a child, it does not count. "
        "For pensioner claims in England, Wales or Scotland made by this "
        "benefit unit's claimant or partner, a recorded zero financial total "
        "(benunit_reported_capital) replaces the savings and share-like proxies. "
        "Positive, unrecorded or nonfinite reports retain those proxies, as does "
        "a household head who applies alone. Land and property retain the valuation above. "
        "The schemes "
        "disregard pension rights, so private_pension_wealth does not count; "
        "datasets built before it was split out of corporate_wealth still "
        "carry it in share_like_capital. The schemes also count cash ISAs and "
        "Lifetime ISAs, which this household route does not yet count. The "
        "recalculation when capital rises above the limit during an "
        "assessed income period is not modelled."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    reference = [
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/11",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/31",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/32",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/13",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/14",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/6/paragraph/29A",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/37",
        "https://www.legislation.gov.uk/wsi/2013/3029/regulation/30",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/5",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/25",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/5/paragraph/33",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/9",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/26",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/10/paragraph/8",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/21",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/24",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/25",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/31",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/40",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/41",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/26",
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/5/paragraph/7",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/70",
    ]

    def formula(benunit, period, parameters):
        # The benefit unit's Pension Credit is its claimant's and partner's, not
        # a household head's who applies alone
        # (council_tax_reduction_head_applies_alone).
        applicant_family = ~benunit("council_tax_reduction_head_applies_alone", period)
        in_receipt_of_guarantee_credit = applicant_family & benunit(
            "in_receipt_of_guarantee_credit", period
        )
        has_savings_credit_only_award = applicant_family & benunit(
            "in_receipt_of_savings_credit_only", period
        )
        country = benunit.household("country", period)
        scotland = is_scotland_scheme(country)
        wales = is_wales_scheme(country)
        p_scotland = parameters(
            period
        ).gov.local_authorities.scotland.council_tax_reduction.means_test
        working_age = ~benunit("council_tax_reduction_pensioner", period)
        # The applicant and partner form the capital unit (SI 2012/2885
        # Sch 1 para 11; WSI 2013/3029 Sch 1 paras 5 and 25; SSI 2012/319
        # regs 21 and 41). A recorded zero needs no asset-specific valuation.
        known_zero_financial_capital = (
            ((country == Country.ENGLAND) | wales | scotland)
            & ~working_age
            & applicant_family
            & (benunit("benunit_reported_capital", period) == 0)
        )
        # SI 2012/2886 Sch para 37(6), WSI 2013/3029 Sch 6 para 9(6) and SSI
        # 2012/303 reg 26: with an award of Universal Credit, the authority
        # uses the Secretary of State's calculation of capital. These are
        # working-age rules. SSI 2021/249 has no such rule.
        uses_universal_credit_assessment = ~scotland | (
            p_scotland.uses_universal_credit_capital_assessment
        )
        universal_credit_route = (
            working_age
            & benunit("council_tax_reduction_universal_credit_award", period)
            & uses_universal_credit_assessment
        )
        # WSI 2013/3029 Sch 10 para 8 and SSI 2012/303 Sch 5 para 7: the whole
        # capital of an applicant on Income Support, income-based JSA or
        # income-related ESA is disregarded. SSI 2021/249 has no such
        # disregard: reg 13(11) treats only the income conditions as met.
        passported = working_age & benunit(
            "council_tax_reduction_relevant_income_based_benefit", period
        )
        disregards_passported_capital = wales | (
            scotland & p_scotland.disregards_passported_applicants_capital
        )
        p = parameters(period).gov.local_authorities.council_tax_reduction.capital
        members = benunit.members(
            "is_council_tax_reduction_applicant_or_partner", period
        )
        household = benunit.household
        share_parts = precise_share_split(
            household.reference_entity, period, parameters
        )
        # Only the applicant's and partner's capital counts (SI 2012/2885 Sch 1
        # para 11 and equivalents), so leave out the stocks and shares ISAs the
        # data tie to anyone else, such as a child.
        isa = "stocks_and_shares_isa_countable_capital"
        isa_balances = exact_amount(benunit.members(isa, period))
        household_isas = household.transform_and_bubble_up(
            household.reference_entity.sum(isa_balances)
        )
        other_members_isas = household_isas - benunit.sum(isa_balances * members)
        holds_isas = household_sources(parameters(period))[isa]
        # Capital is valued at market value less 10% where there would be
        # expenses of sale, then less any encumbrance secured on it (SI
        # 2012/2885 Sch 1 para 32 and equivalents).
        household_capital = 0
        for source in p.sources:
            if source in SHARE_PARTS:
                value = household.transform_and_bubble_up(share_parts[source])
            else:
                value = exact_amount(household(source, period))
            if source == holds_isas:
                value = value - other_members_isas
            value = max_(0, value)
            if source == "savings" or source in SHARE_PARTS:
                value = where(known_zero_financial_capital, 0, value)
            if source in p.sale_expenses.sources:
                value = value * (1 - p.sale_expenses.rate)
            if source in SECURED_DEBT:
                debt = max_(
                    0, exact_amount(benunit.household(SECURED_DEBT[source], period))
                )
                value = max_(0, value - debt)
            household_capital = household_capital + value
        # Scottish councils count retained Equitable Life payments as ordinary
        # capital under reg 41 on the pensioner general route.
        household_capital += where(
            scotland & ~working_age,
            equitable_life_capital_total(benunit, period, members),
            0,
        )
        return select(
            [
                in_receipt_of_guarantee_credit,
                has_savings_credit_only_award,
                universal_credit_route,
                passported & disregards_passported_capital,
            ],
            [
                0,
                benunit("pension_credit_assessable_capital", period),
                benunit("uc_assessable_capital", period),
                0,
            ],
            default=household_capital,
        )
