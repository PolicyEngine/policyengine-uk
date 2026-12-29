from policyengine_uk.model_api import *
from policyengine_uk.utils.overlapping_benefits import carer_support_payable_weeks
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    STUDENT_INCOME,
    without_student_income,
)
from policyengine_uk.utils.tariff_income import tariff_steps
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    applicant_has_universal_credit,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_oxford_working_age,
)


def _payment_weeks(
    person, period, csp, amount, rate, *, opening=False, additional=False
):
    """The award weeks that ``amount`` was paid for.

    Weeks that were entered hold. Otherwise the amount settles them, because an
    award week always brings the full weekly rate. Without a count of the people
    cared for, ``rate`` is the one for a single person. The amount can then only
    shorten the weeks of Carer Support Payment. In the ``opening`` year both
    payments began on 15 March, so weeks of Carer Support Payment aren't theirs.
    """
    support = person("carer_support_payment_weeks", period)
    care = person("carer_additional_person_weeks", period)
    own = care if additional else support
    if opening and not additional:
        own = np.full_like(support, -1)
    counted = (
        person("carer_additional_people_count", period) > 0 if additional else True
    )
    # Without any rate, spread the amount over the year.
    paid = where(rate > 0, amount / where(rate > 0, rate, 1), WEEKS_IN_YEAR)
    weeks = carer_support_payable_weeks(person, period, csp, additional=additional)
    weeks = select([weeks > 0, own > 0, support > 0], [weeks, own, support], paid)
    settled = (own < 0) & (rate > 0) & (counted | (paid < weeks))
    weeks = where(settled, paid, weeks)
    return where(amount > 0, min_(WEEKS_IN_YEAR, weeks), 0)


def _carer_award(
    benunit, period, parameters, income, bands, liability, deductions, award
):
    person = benunit.members
    counted = person("is_council_tax_reduction_applicant_or_partner", period)
    supplement = person("scottish_carer_supplement", period) * counted
    additional = person("carer_additional_person_payment", period) * counted
    paid = benunit.any((supplement > 0) | (additional > 0))
    if not paid.any():
        return award

    scotland = parameters(period).gov.social_security_scotland
    csp = scotland.carer_support_payment
    people = max_(1, person("carer_additional_people_count", period))
    # 2025-26 has no rate for the year, only the one of its last weeks.
    opening = not csp.supplement > 0
    supplement_rate = csp.supplement_opening_rate if opening else csp.supplement
    p = scotland.carer_additional_person_payment
    additional_rate = p.opening_rate if opening else p.rate
    payments = (
        (
            supplement,
            _payment_weeks(
                person, period, csp, supplement, supplement_rate, opening=opening
            ),
        ),
        (
            additional,
            _payment_weeks(
                person,
                period,
                csp,
                additional,
                people * additional_rate,
                opening=opening,
                additional=True,
            ),
        ),
    )
    # Only the supplement is already in annual Appendix 3 income.
    ordinary = income - benunit.sum(supplement) / WEEKS_IN_YEAR
    # No dates are recorded. Assume concurrent starts. Two payments each
    # for the applicant and partner give at most four distinct end points.
    start = np.zeros_like(income)
    total = 0
    for _ in range(5):
        end = WEEKS_IN_YEAR
        weekly = ordinary
        for amount, weeks in payments:
            active = weeks > benunit.project(start)
            end = min_(end, benunit.min(where(active, weeks, WEEKS_IN_YEAR)))
            weekly = weekly + benunit.sum(
                where(active, amount / where(active, weeks, 1), 0)
            )
        rate = bands.calc(max_(0, whole_pence(weekly)) / 100)
        total = total + (end - start) * max_(0, liability * rate - deductions)
        start = end
        if (start == WEEKS_IN_YEAR).all():
            break
    return where(paid, total / WEEKS_IN_YEAR, award)


class oxford_council_tax_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Oxford Council Tax Reduction"
    documentation = (
        "Council Tax Reduction for working-age applicants under Oxford City "
        "Council's own scheme. In 2025-26 the scheme also counts Universal Credit "
        "that an applicant could claim but has not claimed; the model does not. "
        "Years before 2025-26 use the 2025-26 bands and deductions. The council "
        "counts student loans and grants under its own rules (Annex 8), over "
        "the weeks of study, which the model does not hold. Universal Credit "
        "counts student income, and the lower award would on its own raise "
        "this reduction. So in a household with student income the model gives "
        "the reduction it would give with none, and the income variables it "
        "reads differ from the income behind this figure."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2025-26",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2025-26/4",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/3",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/4",
    )

    def formula(benunit, period, parameters):
        ctr = parameters(period).gov.local_authorities.oxford.council_tax_reduction
        household = benunit.household
        working_age = is_oxford_working_age(
            household("local_authority", period),
            household("country", period),
            benunit("council_tax_reduction_pensioner", period),
        )
        is_household_head_benunit = benunit(
            "council_tax_reduction_claimant_benunit", period
        )
        would_claim = benunit("would_claim_council_tax_reduction", period)
        # Appendix 3 covers applicants awarded Universal Credit, or who would
        # be but for deductions or other adjustments to the award.
        has_uc_award = applicant_has_universal_credit(benunit, period)

        relevant_income_based_benefit = benunit(
            "council_tax_reduction_relevant_income_based_benefit",
            period,
        )
        # Scheme paragraphs 28-29 apply the limit to capital not ignored by
        # Appendix 6, which ignores capital already taken into account for
        # Universal Credit, Income Support, income-based Jobseeker's Allowance
        # or income-related Employment and Support Allowance.
        capital = where(
            has_uc_award | relevant_income_based_benefit,
            0,
            benunit("council_tax_reduction_assessable_capital", period),
        )
        capital_eligible = capital <= ctr.means_test.capital_limit
        weekly_tariff_income = tariff_steps(
            max_(0, capital - ctr.means_test.tariff_income_threshold),
            ctr.means_test.tariff_income_step,
        )

        # Applicable income leaves out Child Benefit, as Appendix 5 requires.
        # Paragraph 26 of the 2025-26 scheme also counts the Universal Credit
        # that an applicant could claim but has not claimed. The model does
        # not, so it can give such an applicant too high a reduction. The
        # 2026-27 paragraph 26 does not name Universal Credit.
        annual_income = benunit("council_tax_reduction_applicable_income", period)
        weekly_income = annual_income / WEEKS_IN_YEAR
        weekly_income += where(has_uc_award, 0, weekly_tariff_income)
        # Oxford City Council assesses an applicant without Universal Credit
        # under paragraphs 14 to 27, and one with it under Appendix 3, on
        # DWP's net earned income, the award and other income (scheme para.
        # 9). universal_credit.in_effect turns Appendix 3 on from April 2025,
        # when the first scheme the model holds starts. Before then an
        # applicant with an award keeps the income above, without Oxford's
        # tariff income.
        appendix_3 = has_uc_award & ctr.universal_credit.in_effect
        uc_weekly_income = (
            benunit("oxford_council_tax_reduction_universal_credit_income", period)
            / WEEKS_IN_YEAR
        )
        weekly_income = where(appendix_3, uc_weekly_income, weekly_income)
        weekly_income = where(
            relevant_income_based_benefit & ~has_uc_award, 0, weekly_income
        )

        # The bands are set in whole pence (£500.00, then £500.01), so round the
        # weekly income to the penny. The scheme does not say where a fraction
        # of a penny between two bands falls. Without the rounding, 32-bit
        # storage leaves an income of £500.01 a week just under that figure,
        # in the band below.
        support_rate = ctr.income_band.maximum_support_rate.calc(
            whole_pence(weekly_income) / 100
        )
        liability = household(
            "council_tax_reduction_maximum_eligible_liability", period
        ) * benunit("council_tax_reduction_joint_liability_share", period)
        non_dep_deductions = benunit(
            "oxford_council_tax_reduction_non_dep_deductions", period
        )
        award = max_(0, liability * support_rate - non_dep_deductions)
        if (working_age & appendix_3).any():
            award = where(
                working_age & appendix_3,
                _carer_award(
                    benunit,
                    period,
                    parameters,
                    uc_weekly_income,
                    ctr.income_band.maximum_support_rate,
                    liability,
                    non_dep_deductions,
                    award,
                ),
                award,
            )
        reduction = (
            working_age
            * is_household_head_benunit
            * would_claim
            * capital_eligible
            * award
        )
        # Annex 8 is not modelled: keep the reduction the household would have
        # with no student income. A couple who become pensioners because
        # student income ends their award leave this scheme.
        person = benunit.members
        students = working_age & benunit.any(
            person.household.any(person(STUDENT_INCOME, period) > 0)
        )
        if not students.any():
            return reduction
        return where(
            students,
            without_student_income(benunit, period, "oxford_council_tax_reduction"),
            reduction,
        )
