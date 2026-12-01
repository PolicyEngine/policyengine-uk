from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    applicant_has_universal_credit,
    legacy_council_tax_reduction,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_newham_working_age,
)


class newham_council_tax_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Newham Council Tax Reduction"
    definition_period = YEAR
    documentation = (
        "Working-age Newham Council Tax Reduction, using the dated maximum, "
        "taper, capital ceiling and capital disregards. For applicants "
        "without Universal Credit, apply the ordinary and lone parent "
        "earnings disregards and add tariff income on assessed savings."
    )
    unit = GBP

    def formula(benunit, period, parameters):
        ctr = parameters(period).gov.local_authorities.newham.council_tax_reduction
        household = benunit.household
        working_age = is_newham_working_age(
            household("local_authority", period),
            household("country", period),
            benunit("council_tax_reduction_pensioner", period),
        )
        means_test = ctr.means_test
        capital = benunit("council_tax_reduction_assessable_capital", period)
        tariff_income = (
            np.ceil(
                max_(0, capital - means_test.capital_tariff_threshold)
                / means_test.capital_tariff_band
            )
            * means_test.capital_tariff_weekly_amount
            * WEEKS_IN_YEAR
        )

        # Schedule 7, paragraphs 5, 8 and 11. Cap the disregard at net earnings.
        person = benunit.members
        members = person("is_council_tax_reduction_applicant_or_partner", period)
        gross_earnings = add_for_members(
            benunit,
            period,
            [
                "employment_income",
                "self_employment_income",
                "statutory_sick_pay",
                "statutory_maternity_pay",
                "statutory_paternity_pay",
            ],
            members,
        )
        net_earnings = max_(
            0,
            gross_earnings
            - benunit("council_tax_reduction_tax_deduction", period)
            - add_for_members(benunit, period, ["pension_contributions"], members)
            * benunit(
                "council_tax_reduction_pension_contribution_deduction_rate", period
            ),
        )
        family_applies = ~benunit("council_tax_reduction_head_applies_alone", period)
        lone_parent = family_applies & benunit(
            "is_council_tax_reduction_lone_parent", period
        )
        couple = family_applies & benunit("is_couple", period)
        weekly_disregard = select(
            [lone_parent, couple],
            [
                means_test.lone_parent_earnings_disregard,
                means_test.ordinary_couple_earnings_disregard,
            ],
            default=means_test.ordinary_single_earnings_disregard,
        )
        earnings_disregard = min_(net_earnings, weekly_disregard * WEEKS_IN_YEAR)
        legacy_income_adjustment = where(
            ~applicant_has_universal_credit(benunit, period),
            tariff_income - earnings_disregard,
            0,
        )
        return legacy_council_tax_reduction(
            benunit,
            period,
            ctr,
            working_age,
            "newham_council_tax_reduction_non_dep_deductions",
            additional_applicable_income=legacy_income_adjustment,
            disregards_uc_capital=means_test.disregards_universal_credit_applicants_capital,
        )
