from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.household.consumption.rent._site_payment import (
    declared_not_rent_liable,
    has_owner_site_payment,
    rent_liability,
)
from policyengine_uk.variables.household.income._householder_rent import (
    claim_share_of_direct_rent,
    householder_housing_claim_allowed,
)


class housing_benefit_eligible(Variable):
    value_type = bool
    entity = BenUnit
    label = "eligible for the Housing Benefit"
    documentation = (
        "Supplied resident-householder relationship and noncommercial-agreement "
        "facts also bar a claim with no eligible rent under HB reg 9(1)(a) and (b). "
        "The claimant or partner must be liable, even at zero charge. "
        "Whether this family can receive Housing Benefit. A family whose "
        "claimant and any partner have reached the qualifying age for State "
        "Pension Credit can make a new claim, unless DWP moved it to "
        "Universal Credit when its legacy benefits closed and it claimed and "
        "is entitled before benefit-cap reductions and deductions "
        "(left_pension_route_at_legacy_closure). SI 2014/1230 reg 60A "
        "disapplies the Universal Credit upper age condition for that claim "
        "if, when the migration notice was issued, the claimant, or each "
        "joint claimant, was entitled to Working Tax Credit and not to "
        "Pension Credit; the model reads reported Working Tax Credit and "
        "Pension Credit. Any "
        "other family keeps Housing Benefit only while it continues an "
        "existing award (reported Housing Benefit) and does not claim "
        "Universal Credit. When DWP moves the family off a closed legacy "
        "benefit (legacy_benefits_closed), the move also ends that award. "
        "A family in specified or temporary accommodation "
        "(in_specified_or_temporary_accommodation) can receive Housing "
        "Benefit for it whatever its age, its Universal Credit claim or "
        "DWP's move: it can make a new claim (SI 2014/1230 reg 6A(2); NI: "
        "SR 2016/226 reg 4A(2)), and an existing award doesn't terminate on a "
        "Universal Credit claim (reg 8(3); NI reg 6(3)) or when the "
        "migration notice's deadline passes without one, whichever legacy "
        "benefit closed (reg 46(2); NI reg 47(2)). Universal Credit then "
        "leaves that rent out (uc_housing_costs_element), so the two awards "
        "don't pay it twice. A supplied benunit_is_rent_liable declaration "
        "sets the family's liability for its year, including false for "
        "inferred tenancy and qualifying owner payments. A false does not "
        "count for a family with a share of a rented home's rent where "
        "another family there is supplied as liable, since the model does not "
        "pass that share on. An independently "
        "supplied affirmative is_liable_for_household_rent fact for a "
        "claimant or partner retains an ordinary social or private tenancy "
        "for the same year. Derived or cached personal values and another "
        "member's liability do not create that exception. Otherwise "
        "ordinary renters use the claimant or partner's liability, "
        "including zero-charge periods; qualifying "
        "owner site or mooring payments also need payment liability "
        "(has_qualifying_site_or_mooring_liability). That supplied payment "
        "fact does not replace the age, claim, accommodation or capital "
        "conditions. The capital test still applies, and "
        "would_claim_housing_benefit decides whether the family claims. The "
        "Secretary of State appointed 1 July 2026 for every "
        "other working-age award to end without a claim (SI 2025/1148 art. "
        "7), and the Department for Communities appointed 1 October 2026 in "
        "Northern Ireland (SR 2025/176 art. 7). The model doesn't apply that "
        "date, so it pays such an award for the whole of 2026-27 and keeps it "
        "until the family claims or DWP moves it."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/8",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/9",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/9",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/9",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/9",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/6A",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/4",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/8",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/46",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/60A",
        "https://www.legislation.gov.uk/uksi/2019/37/article/4",
        "https://www.legislation.gov.uk/ukpga/2012/5/section/4",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/4A",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/6",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/47",
        "https://www.legislation.gov.uk/uksi/2025/1148/article/7",
        "https://www.legislation.gov.uk/nisr/2025/176/article/7",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/12",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/13",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/13",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/8",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/8",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/8",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        # New claims are barred except where the claimant, and any partner,
        # has reached the qualifying age for State Pension Credit
        # (SI 2014/1230 reg 6A(4); NI: SR 2016/226 reg 4A(4)), or the claim
        # is made by the older member of a mixed-age couple that keeps the
        # SI 2019/37 art. 4 saving (reg 6A(5); NI reg 4A(5)). Before 15 May
        # 2019 mixed-age couples could claim too. These are the Pension
        # Credit age conditions. In the model they rule out Universal Credit
        # (is_uc_eligible) except for a family that claims it when DWP moves
        # it off its legacy benefits: a mixed-age couple claiming jointly
        # (UC Regs 2013 reg 3(2)(a)), or a pension-age claimant, or joint
        # claimants, on Working Tax Credit and not Pension Credit, for whom
        # SI 2014/1230 reg 60A disapplies the upper age condition. Such a
        # family leaves this route once it is entitled (below), so no family
        # on this route receives Universal Credit. The conditions read the
        # claimant and partner (is_claimant_or_partner), so a pensioner's 18
        # or 19 year old dependant neither takes the family off this route
        # nor makes it eligible for Universal Credit.
        # A family DWP moved to Universal Credit leaves this route if it
        # claims Universal Credit and is entitled before benefit-cap reductions
        # and deductions (left_pension_route_at_legacy_closure). One that does
        # not claim, or claims with nil entitlement, keeps it; a protected
        # mixed-age couple can reclaim Housing Benefit and keep its saving
        # (SI 2019/37 art. 4(3)(b)(ii), inserted by SI 2024/604 art. 2).
        pension_age = benunit("meets_pension_credit_age_conditions", period) & ~benunit(
            "left_pension_route_at_legacy_closure", period
        )
        # Working-age families, and mixed-age couples without the saving
        # (since 15 May 2019), claim Universal Credit instead. They keep an
        # existing award until they claim it (reg 8(2A)), so this route also
        # rules out receiving Universal Credit. The Secretary of State
        # appointed 1 July 2026 for the remaining working-age awards to end
        # without a claim (SI 2025/1148 art. 7; Northern Ireland: 1 October
        # 2026, SR 2025/176 art. 7), but not in specified or temporary
        # accommodation (art. 7(4)(a), through reg 6A(2); NI reg 4A(2)). The
        # model doesn't apply that date, so it pays such an award for the
        # whole of 2026-27 and keeps it until the family claims or DWP moves
        # it.
        already_claiming = add(benunit, period, ["housing_benefit_reported"]) > 0
        claiming_uc = benunit("claims_universal_credit", period)
        # Once another of the family's legacy benefits has closed, DWP's
        # migration notice ends this award even if the family does not claim
        # Universal Credit (reg 46(1)(a)).
        migrated = benunit("legacy_benefits_closed", period)
        continuing_award = already_claiming & ~claiming_uc & ~migrated
        # Specified or temporary accommodation: the bar on new claims doesn't
        # apply (reg 6A(2); NI: SR 2016/226 reg 4A(2)), and an existing award
        # terminates neither on a Universal Credit claim (reg 8(3); NI reg
        # 6(3)) nor when the deadline passes without one (reg 46(2); NI reg
        # 47(2)). The route reads the supplied status, not an award, so it
        # adds no read of Universal Credit or Housing Benefit amounts.
        # The Secretary of State excludes this rent from Universal Credit's
        # rent payments (UC Regs 2013 Sch 1 paras 3(h), 3(i), 3A and 3B), so
        # only Housing Benefit pays it.
        accommodation = benunit("in_specified_or_temporary_accommodation", period)
        social = benunit.any(person("in_social_housing", period))
        # Social and private renters pass the payment-type test. A local
        # authority determines no maximum rent (LHA) for a private renter of
        # a houseboat, caravan or mobile home (SI 2006/213 and SI 2006/214
        # reg 13C(5)(d)(i); NI: SR 2006/405 and SR 2006/406 reg 14C(5)(d)(i)),
        # and Housing Benefit can still meet the rent, mooring charges and
        # site payments (reg 12(1); NI reg 13(1)). An owner can have a
        # qualifying site or mooring liability too. The supplied payment
        # fact opens that route, subject to the same liability and other
        # award conditions. LHA_eligible only selects eligible rent.
        renting = benunit("benunit_is_renting", period)
        site_or_mooring = has_owner_site_payment(benunit, period)
        payment_liable, entered = rent_liability(benunit, period)
        pension_age_regulations = benunit(
            "housing_benefit_pension_age_regulations_apply", period
        )
        capital = benunit("housing_benefit_assessable_capital", period)
        hb_capital = parameters(period).gov.dwp.housing_benefit.means_test.capital
        limit = where(
            pension_age_regulations,
            hb_capital.pension_age.limit,
            hb_capital.working_age.limit,
        )
        # Reg 8 covers a tenant even in a rent-free period, and a
        # claimant or partner liable for board or lodging.
        personal_liability = person("is_liable_for_household_rent", period)
        claimant_liable = (
            claim_share_of_direct_rent(benunit, period) > 0
        ) | benunit.any(
            person("is_claimant_or_partner", period)
            & (personal_liability | person("pays_rent_to_householder", period))
        )
        # Family declarations take precedence over inferred liability. A family
        # left out while another has one makes none (rent_liability).
        # An independently supplied claimant or partner tenancy can still
        # establish ordinary rental liability for the same period.
        declared = entered & is_supplied_input(
            benunit,
            "benunit_is_rent_liable",
            period,
            benunit("benunit_is_rent_liable", period),
        )
        inferred_liability = ((social | renting) & claimant_liable) | (
            site_or_mooring & payment_liable
        )
        personal_declared = is_supplied_input(
            person, "is_liable_for_household_rent", period, personal_liability
        )
        personal_tenancy = benunit.any(
            person("is_claimant_or_partner", period) & personal_liability
        )
        # See declared_not_rent_liable for a false that doesn't count.
        declared = declared & (
            payment_liable | declared_not_rent_liable(benunit, period)
        )
        liable = where(declared, payment_liable, inferred_liability) | (
            (social | renting) & personal_declared & personal_tenancy
        )
        return (
            (pension_age | continuing_award | accommodation)
            & (social | renting | site_or_mooring)
            & liable
            & (capital <= limit)
            & householder_housing_claim_allowed(
                benunit, period, "housing_benefit_eligible_rent"
            )
        )
