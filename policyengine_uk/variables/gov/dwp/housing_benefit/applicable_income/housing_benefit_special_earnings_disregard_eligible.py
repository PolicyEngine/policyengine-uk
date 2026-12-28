from policyengine_uk.model_api import *
from policyengine_uk.utils.partly_entered_inputs import (
    entered_or_worked_out,
    switched_off,
)
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.household.income.benefits_premiums import hb_premium_for
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_severe_disability_premium import (
    _working_age_hospital_scope,
)

FIRST_PREMIUM_RATE_YEAR = 2015


class housing_benefit_special_earnings_disregard_eligible(Variable):
    """Implement the working-age premium route and the modelled pension-age
    carer (paragraph 4) and paragraph 5 qualifying routes.

    GB SI 2006/214 Sch. 4 and NI SR 2006/406 Sch. 5 para. 5(1)(a)
    list the following receipts implemented here:
    (ii) "severe disablement allowance under section 68 of the Act";
    (iii) "attendance allowance";
    (iv) "disability living allowance under sections 71 to 76 of the Act";
    (vi) "the disability element or the severe disability element of working
    tax credit"; and (viii) "personal independence payment".
    GB (ix) and NI (iva) list "armed forces independence payment".
    Para. 5(1)(b) adds those "certified as severely sight impaired or blind
    by a consultant ophthalmologist", represented here by is_blind.

    Only claimant/partner receipts qualify. Working Tax Credit and its
    disability elements are benefit-unit variables whose formulas scope
    entitlement to the claimant/partner; a positive element alone does not
    establish receipt of the award.

    Not derived: long-term Incapacity Benefit (5(1)(a)(i)), prescribed war
    pension/personal injury mobility supplements (v), main-phase ESA (vii),
    continuous incapacity for 196 days if terminally ill or 364 days otherwise
    (5(1)(c)), assessed LCW/LCWRA or the specified assessment-phase exceptions
    (5(1)(d)), and protected earlier HB awards with eight-week continuity
    (5(2)-(3)). Pension age disability payment and Scottish adult disability
    living allowance also lack dedicated variables; their upstream mapping to
    AA/DLA is not verified.
    These residual routes require pre-assessed eligibility. Existing benefit
    qualification approximations are inherited.
    """

    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    default_value = False
    label = "Qualifies for the full Housing Benefit special earnings disregard"
    documentation = (
        "Whether the full special standard amount may legally be deducted "
        "from the benefit unit's combined earnings, subject to the earnings "
        "cap. Derived for working-age disability/severe-premium routes and "
        "pension-age qualifying benefit receipt, blindness or carer premium. "
        "Other full-amount routes may be pre-assessed as an input, including "
        "the applicable job/partner earnings allocation: mere occupation or "
        "carer status is not sufficient. Partial carer/occupation allocations "
        "below the full amount are not reconstructed by this Boolean. Existing "
        "premium/benefit qualification approximations are inherited. No "
        "dataset mapping for residual pre-assessment is verified; a false "
        "fallback may omit qualifying ESA phase/history/occupation routes."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5",
    )

    def formula(benunit, period, parameters):
        # Working-age para. 3(2) asks whether the applicable amount includes
        # the disability premium or the severe disability premium. At
        # working age Housing Benefit leaves lodgers and landlords out only
        # where the country is known, and otherwise uses the shared premium
        # (see benefits_premiums).
        covered = _working_age_hospital_scope(benunit, period, parameters)
        shared = benunit("severe_disability_premium", period)
        before = entered_or_worked_out(
            benunit,
            "housing_benefit_severe_disability_premium_before_hospital_rules",
            period,
        )
        disability = (benunit("disability_premium", period) > 0) | (
            benunit("housing_benefit_hospital_disability_premium", period) > 0
        )
        working = disability | (where(covered, before, shared) > 0)
        if period.start.year >= FIRST_PREMIUM_RATE_YEAR:
            name = "working_age_benefits_premiums"
            total = benunit(name, period)
            # Use the same replacement as the applicable amount, including
            # any hospital entitlement that survives a fixed schedule total.
            premium = hb_premium_for(benunit, period, parameters, name, total)
            final = benunit("benefits_premiums", period)
            fixed_schedule = is_supplied_input(
                benunit, name, period, total
            ) or switched_off(benunit, name, period)
            fixed_final = is_supplied_input(
                benunit, "benefits_premiums", period, final
            ) or switched_off(benunit, "benefits_premiums", period)
            if fixed_schedule or fixed_final:
                # A fixed total cannot acquire a qualifying component solely
                # because a resident is excluded from the premium test.
                effective = where(covered, premium, shared)
                working = disability | ((final > 0) & (effective > 0))
            else:
                working = working | (covered & (premium > 0))
        # Carers can reduce that premium to nil and leave the shared one. The
        # shared premium still counts here, as it did before: such a couple
        # receive a qualifying benefit, which usually gives the disability
        # premium (para. 13(1)(a)). The model doesn't work that premium out
        # from PIP alone, and para. 13(9) rules it out where the claimant has
        # limited capability for work.
        person = benunit.members
        qualifying_receipt = (
            add(
                person,
                period,
                [
                    "sda",
                    "attendance_allowance",
                    "dla_sc",
                    "dla_m",
                    "pip_dl",
                    "pip_m",
                    "child_disability_payment",
                    "adult_disability_payment",
                    "armed_forces_independence_payment",
                ],
            )
            > 0
        )
        # Para. 5(1)(a)(vi), as in Pension Credit: disability-related WTC
        # requires an actual award as well as a positive disability element.
        wtc_disability_element = (
            add(
                benunit,
                period,
                ["WTC_disabled_element", "WTC_severely_disabled_element"],
            )
            > 0
        ) & (benunit("working_tax_credit", period) > 0)
        pension = (
            benunit.any(
                person("is_claimant_or_partner", period)
                & (qualifying_receipt | person("is_blind", period))
            )
            | wtc_disability_element
            | (benunit("carer_premium", period) > 0)
        )
        # Working-age carer/occupation routes restrict which person's/job's
        # earnings may be disregarded. Do not automatically apply £20 to an
        # ordinary earner solely because their non-earning partner cares.
        return where(
            benunit("housing_benefit_pension_age_regulations_apply", period),
            pension,
            working,
        )
