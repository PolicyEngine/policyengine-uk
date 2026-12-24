from policyengine_uk.model_api import *
from policyengine_uk.utils.part_2_capital import ctr_part_2_income
from policyengine_uk.utils.part_2_tax import calculated_tax, tax_on_disregarded_income
from policyengine_uk.utils.uc_income_tax import uc_payroll_report
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._net_earnings import (
    _tax_on_other_counted_income,
)
from policyengine_uk.variables.gov.dwp.legacy_benefits_home_letting_income import (
    tax_on_disregarded_non_dependant_rent,
)
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    DECISION,
    NO_EARNINGS,
    NO_WAGES,
    PRE_CHARGE_TAX,
    assessed_tax,
    calculated_income_tax,
    earnings_sources,
    employment_tax_change,
    trust_payment_tax,
    trust_payment_tax_change,
)
from policyengine_uk.variables.gov.dwp.universal_credit.income.uc_student_income_reduction import (
    counted_student_income,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    applicant_has_universal_credit,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_oxford_working_age,
    is_westminster_working_age,
    uses_pre_appendix_3_oxford_ctr,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_income_tax_on_other_counted_income import (
    pensioner_assessments,
    pensioner_income_tax_inputs,
    tax_and_reliefs,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_joint_liability_share import (
    oxford_working_age_scheme,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    applicant_family,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._earnings import (
    NOT_COUNTED_TAXABLE_UNEARNED,
    STATUTORY_PAY,
    london_disregard_schemes,
    london_payroll_report,
)
from policyengine_uk.variables.household.demographic.country import Country


def _oxford_payroll_report(benunit, period, parameters, oxford, members):
    """Payroll deductions for Oxford's working-age income under paragraphs 14
    to 27: every assessed applicant before Appendix 3, and one without an award
    of Universal Credit since."""
    person = benunit.members
    reported, use_report = uc_payroll_report(person, period, parameters)
    use_report &= members & benunit.project(oxford)
    if not use_report.any():
        return reported, use_report

    # Oxford takes the income tax on pay off earnings (para 18), and an award
    # of UC rests on the reported tax. Keep the same deduction when the taper
    # exhausts the award or the family takes Tax-Free Childcare instead.
    maximum = benunit("uc_maximum_amount", period)
    # Leave student income out, so that a loan or grant beside a payroll report
    # does not move Oxford's income. The comparison is to half a penny.
    other_unearned_income = benunit("uc_unearned_income", period) - benunit.sum(
        counted_student_income(benunit, period, parameters)
    )
    tapered_to_nil = (maximum - other_unearned_income >= 0.005) & (
        benunit("uc_income_reduction", period) >= maximum
    )
    assessed_without_award = (
        applicant_family(benunit, period)
        & benunit("claims_universal_credit", period)
        & (
            tapered_to_nil
            | benunit("forgoes_universal_credit_for_tax_free_childcare", period)
        )
    )
    # Under Appendix 3 an applicant with an award has DWP's net earnings
    # instead, which already use the report.
    award_before_appendix_3 = applicant_has_universal_credit(
        benunit, period
    ) & uses_pre_appendix_3_oxford_ctr(benunit, period, parameters)
    use_report &= person("is_uc_assessed_claimant", period) & benunit.project(
        award_before_appendix_3 | assessed_without_award
    )

    # Limit each report before combining the applicant's and partner's income.
    pay = person("employment_income", period) + add(person, period, STATUTORY_PAY)
    pension = person("pension_contributions", period) * person.benunit(
        "council_tax_reduction_pension_contribution_deduction_rate", period
    )
    remaining = max_(0, pay - person("ni_class_1_employee", period) - pension)
    return min_(reported, remaining), use_report


def _london_payroll_tax(benunit, period, parameters, london, members):
    """Tax for the people with a payroll report in the schemes whose paragraph
    52(3)(a) takes off the tax deducted from pay, and who those people are.

    Each amount is the report plus the tax on the person's other counted
    income (Schedule 8 disregards tax paid on it). Tax on a trade is not
    included: paragraph 62 charges the profit a notional amount.
    """
    person = benunit.members
    reported, use_report = london_payroll_report(person, period, parameters)
    use_report &= members & benunit.project(london)
    if not use_report.any():
        return person.empty_array(), use_report

    def counted_income_changes():
        # The schemes leave out rent from the head's own non-dependants, and
        # the model does not count the Scottish Carer Supplement in them.
        rent = tax_on_disregarded_non_dependant_rent(
            benunit,
            period,
            members,
            tax=person("taxable_rent_a_room_income", period),
        )
        head = person("is_resolved_household_head", period)
        return {
            "taxable_property_income": -benunit.project(rent) * head,
            "taxable_social_security_income": -add(
                person, period, NOT_COUNTED_TAXABLE_UNEARNED
            ),
        }

    other_tax = _tax_on_other_counted_income(
        person, period, parameters, use_report, counted_income_changes
    )
    return where(use_report, reported + other_tax, 0), use_report


class council_tax_reduction_tax_deduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Council Tax Reduction deduction for income tax and National Insurance"
    documentation = (
        "Income tax and National Insurance that Council Tax Reduction income "
        "deducts, for the applicant and partner "
        "(is_council_tax_reduction_applicant_or_partner). T is their income "
        "tax before the winter fuel payment charge, and T(X) the same with "
        "every person's X set to nil (pension_credit_income_tax_without_"
        "employment_income, pension_credit_income_tax_without_earnings and "
        "council_tax_reduction_income_tax_on_other_counted_income). E is "
        "employed earnings: employment income and statutory sick, maternity "
        "and paternity pay. S is self-employment income. U is the taxed "
        "income the pensioner schemes do not count, such as interest, "
        "dividends and rent from property. When using a supplied assessment "
        "for someone without wages, cap their share of T less T(E) at the "
        "calculated change in their tax caused by other people's wages. "
        "Scotland's working-age scheme (SSI 2021/249) deducts tax from "
        "earnings only. Where the applicant has no award of Universal Credit "
        "(council_tax_reduction_universal_credit_award, which includes an "
        "award the benefit cap or deductions reduce to nil), the formula "
        "deducts T less T(E), never negative, primary Class 1 "
        "contributions, and the notional tax and contributions on profit "
        "(council_tax_reduction_scotland_self_employment_deductions; reg "
        "51(9)). With an award it deducts T less T(E, S), never "
        "negative, and the Class 1, 2 and 4 contributions charged (regs "
        "49(6)(b) and 51(2) step 3). The pensioner schemes of England (SI "
        "2012/2885), Wales (WSI 2013/3029) and Scotland (SSI 2012/319) "
        "disregard the tax deducted from earnings and the tax payable on "
        "income taken into account, so the formula deducts T less T(E), "
        "never negative, plus T(E, U) when the claim includes wages "
        "but no trade, or T(E, S, U) otherwise. Setting U, or a disregarded "
        "pension, to nil keeps the income-tested reliefs of T(E) or T(E, S), "
        "so it cannot create a relief. The tax on earnings and on other "
        "income together cannot exceed T, which a supplied amount can set "
        "below the calculated tax. T(E, U) or T(E, S, U) is the tax on other income "
        "with the uncounted income above it and without the Step 7 charges in "
        "income_tax_charges (through the High Income Child Benefit Charge, "
        "HMRC recovers Child Benefit, which these schemes do not count, and "
        "the pension annual allowance charge falls on contributions, so the "
        "formula treats neither as tax payable on income taken into "
        "account); the notional tax and "
        "contributions on profit (pension_credit_self_employment_deductions "
        "in England and Wales, the Scottish variable in Scotland); and "
        "primary Class 1 contributions. The formula retains tax on counted "
        "Part 2 receipts. England Sch 1 para 17(13), Wales Sch 1 para 11(13) "
        "and Scotland reg 31(12) require a deduction for attributable tax "
        "without prescribing an order. By convention, counted receipts "
        "use allowances first within each source. "
        "It excludes calculated tax on a disregarded private "
        "pension share up to each person's deductible tax on other counted "
        "income. It uses the same applicant and partner and capital "
        "total as the income assessment, including retained Equitable Life "
        "payments in Wales. "
        "Earnings are the top slice of income "
        "and self-employed profit sits beneath them, so the tax on earnings "
        "includes any tax they add on savings and dividends and through the "
        "marriage allowance. Benefits in kind stay in both terms of each "
        "difference, since no scheme counts a payment in kind as earnings. "
        "For English and Welsh working-age claims and families outside "
        "Great Britain, the formula starts with the applicant's and partner's "
        "legacy_means_test_deducted_income_tax and National Insurance. "
        "In every scheme, any tax that pay or profit adds to payments from "
        "discretionary trusts, by using up their allowance or band, is tax on "
        "the payments and not on the earnings (trust_payment_tax_change). "
        "In Westminster, in Newham from 2023–24 and in Merton and Kingston "
        "upon Thames from 2025–26, paragraphs 52, 61 and 62 apply to "
        "applicants without Universal Credit. Westminster says that its "
        "scheme mirrors the default scheme (SI 2012/2886), whose paragraphs "
        "have the same numbers. Pay "
        "carries T less T(E) and primary Class 1, never voluntary Class 3. "
        "The model removes T(E) less T(E, S) from the legacy estimate so "
        "other income bears the tax due without pay or profit. It floors "
        "the family's remaining tax at nil after the rent adjustment. "
        "Where a person has a qualifying payroll report "
        "(employment_income_tax_paid), their pay carries the reported tax "
        "instead (london_payroll_report). Their other counted income bears "
        "the rest of the tax due on both, but no less than its tax without "
        "the pay and no more than the tax it adds on top of the pay. For "
        "the tax and contributions on profit it uses "
        "pension_credit_self_employment_deductions in Newham, Merton and "
        "Kingston upon Thames, whose paragraph 62 allows the reliefs of ITA "
        "2007 Part 3 Chapters 2, 3 and 3A. The default scheme's paragraph 62 "
        "allows only the personal allowance (ITA 2007 ss. 35 to 37), so "
        "Westminster uses "
        "council_tax_reduction_scotland_self_employment_deductions, which "
        "allows the same. Other families on the legacy calculation "
        "deduct the adjusted tax floored at nil and all their National "
        "Insurance, except that Oxford deducts no voluntary Class 3 where "
        "the applicant has no Universal Credit (its paragraph 18 lists only "
        "Class 1). For profit, Oxford's Annex 5 deducts appropriate income "
        "tax and National Insurance without saying how to work them out, so "
        "the formula deducts those charged. "
        "With an award of Universal Credit, those schemes do "
        "not count rent from boarders, lodgers and "
        "sub-tenants in the home, so the formula first takes off the tax "
        "that rent would bear without earnings "
        "(rent_a_room_income_tax_without_earnings). Without an award, the "
        "working-age schemes leave out the share of that tax attributable "
        "to disregarded non-dependant payments. That share is bounded "
        "between zero and one even for signed payments. For a working-age "
        "Oxford family assessed for Universal Credit, the formula uses "
        "qualifying payroll reports where the earnings taper reduces "
        "Universal Credit to nil or the family takes Tax-Free Childcare "
        "instead, and before Appendix 3 also where there is an award. Each report replaces the tax on that person's "
        "pay and employment benefits in kind, up to the pay left after "
        "Class 1 and Oxford's pension deduction. " + DECISION
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
        "https://www.kingston.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%202026%20-%202027.pdf",
        "https://www.westminster.gov.uk/sites/default/files/media/documents/cabinet-public-pack-15-december-2025.pdf",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/52",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/61",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/62",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/3",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/49",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/50",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/51",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/31",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/33",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/37",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/17",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/19",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/30",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/11",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/13",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/24",
    ]

    def formula(benunit, period, parameters):
        person = benunit.members
        members = person("is_council_tax_reduction_applicant_or_partner", period)

        def total(values):
            return benunit.sum(values * members)

        country = benunit.household("country", period)
        scotland = country == Country.SCOTLAND
        in_great_britain = (
            (country == Country.ENGLAND) | scotland | (country == Country.WALES)
        )
        pensioner = benunit("council_tax_reduction_pensioner", period)
        pensioner_scheme = in_great_britain & pensioner
        scottish_working_age = scotland & ~pensioner
        has_universal_credit = applicant_has_universal_credit(benunit, period)
        with_universal_credit = scottish_working_age & has_universal_credit
        without_universal_credit = scottish_working_age & ~with_universal_credit

        income_tax = person(PRE_CHARGE_TAX, period)
        tax = total(income_tax)
        class_1 = total(person("ni_class_1_employee", period))
        zeros = np.zeros_like(tax)

        # Floor the family's tax after adjustments. One member's estimate
        # can turn negative when another's earnings move a Step 7 charge
        # off them.
        other_schemes = ~(
            with_universal_credit | without_universal_credit | pensioner_scheme
        )
        if other_schemes.any():
            # UC excludes all home-letting receipts, including any payments
            # already disregarded because they came from a non-dependant.
            uncounted_rent_tax = (
                where(
                    has_universal_credit,
                    total(person("rent_a_room_income_tax_without_earnings", period)),
                    tax_on_disregarded_non_dependant_rent(benunit, period, members),
                )
                * ~pensioner
            )
            estimated = person("legacy_means_test_deducted_income_tax", period)
            payroll = 0
            oxford = oxford_working_age_scheme(benunit, period)
            if oxford.any():
                reported, use_report = _oxford_payroll_report(
                    benunit, period, parameters, oxford, members
                )
                if use_report.any():
                    # Keep an unreported spouse's earnings in the Marriage
                    # Allowance calculation. Payroll covers benefits in kind too.
                    pay = [
                        "employment_income",
                        *STATUTORY_PAY,
                        "employment_benefits",
                        "benefits_in_kind",
                    ]
                    without_pay = {
                        name: where(use_report, 0, person(name, period)) for name in pay
                    }

                    def tax_beside_trust_payments(people, period):
                        return people(PRE_CHARGE_TAX, period) - trust_payment_tax(
                            people, period
                        )

                    wage_tax = calculated_income_tax(
                        person, period, {}, tax_beside_trust_payments
                    ) - calculated_income_tax(
                        person, period, without_pay, tax_beside_trust_payments
                    )
                    estimated = where(use_report, estimated - wage_tax, estimated)
                    payroll = total(where(use_report, reported, 0))
            deductible_tax = total(estimated) - uncounted_rent_tax
            contributions = total(person("national_insurance", period))
            area = benunit.household("local_authority", period)
            # Oxford para 18 takes only Class 1 off pay, and nothing in the
            # scheme takes voluntary Class 3 off other income.
            contributions = where(
                is_oxford_working_age(area, country, pensioner) & ~has_universal_credit,
                contributions - total(person("ni_class_3", period)),
                contributions,
            )
            areas, _ = london_disregard_schemes(benunit, period, parameters)
            westminster = is_westminster_working_age(area, country, pensioner)
            london = (np.logical_or.reduce(areas) | westminster) & ~has_universal_credit
            # Para 52(3)(a) takes only primary Class 1 off pay.
            contributions = where(london, class_1, contributions)
            without_report = members
            if london.any():
                payroll_tax, london_report = _london_payroll_tax(
                    benunit, period, parameters, london, members
                )
                if london_report.any():
                    # The estimate stays for anyone without a report.
                    without_report = members & ~london_report
                    deductible_tax = where(
                        london,
                        benunit.sum(estimated * without_report)
                        - tax_on_disregarded_non_dependant_rent(
                            benunit, period, without_report
                        ),
                        deductible_tax,
                    )
                    payroll = payroll + benunit.sum(payroll_tax)
            london_trade = london & benunit.any(
                members & (person("self_employment_income", period) > 0)
            )
            if london_trade.any():
                # Merton, Newham, Kingston and Westminster paras 52(3), 61 and
                # 62.
                # Measure the tax on profit with pay set to nil. Removing it
                # keeps the tax added by pay and the tax on other counted income.
                # A payroll report already leaves the tax on profit out.
                on_trust_payments = trust_payment_tax_change(
                    person, period, parameters, NO_EARNINGS
                ) - trust_payment_tax_change(person, period, parameters, NO_WAGES)
                profit_tax = benunit.sum(
                    (
                        person(
                            "pension_credit_income_tax_without_employment_income",
                            period,
                        )
                        - person("pension_credit_income_tax_without_earnings", period)
                        - on_trust_payments
                    )
                    * without_report
                )
                deductible_tax = where(
                    london_trade, deductible_tax - profit_tax, deductible_tax
                )
                # The default scheme, which Westminster mirrors, allows only the
                # personal allowance in para 62(1)(b), as Scotland does. The
                # other three also allow the blind person's allowance and the
                # marriage reliefs.
                trade_deductions = where(
                    westminster,
                    total(
                        person(
                            "council_tax_reduction_scotland_self_employment_deductions",
                            period,
                        )
                    ),
                    total(person("pension_credit_self_employment_deductions", period)),
                )
                contributions = where(
                    london_trade, contributions + trade_deductions, contributions
                )
            legacy_deduction = max_(0, deductible_tax) + payroll + contributions
        else:
            legacy_deduction = zeros

        # Each branch of income tax is read only where a scheme uses it.
        if (without_universal_credit | pensioner_scheme).any():
            tax_on_employed_earnings = max_(
                0, total(employment_tax_change(person, period, parameters))
            )
        else:
            tax_on_employed_earnings = zeros

        if with_universal_credit.any():
            tax_after_removing_earnings = total(
                assessed_tax(person, period, parameters, NO_EARNINGS)
                + trust_payment_tax_change(person, period, parameters, NO_EARNINGS)
            )
        else:
            tax_after_removing_earnings = tax
        uc_deduction = (
            max_(0, tax - tax_after_removing_earnings)
            + class_1
            + total(add(person, period, ["ni_class_2", "ni_class_4"]))
        )

        scottish_notional = (
            total(
                person(
                    "council_tax_reduction_scotland_self_employment_deductions",
                    period,
                )
            )
            if (scotland & (without_universal_credit | pensioner_scheme)).any()
            else zeros
        )
        no_uc_deduction = tax_on_employed_earnings + class_1 + scottish_notional

        if pensioner_scheme.any():
            deductible = person(
                "council_tax_reduction_income_tax_on_other_counted_income", period
            )
            # A supplied assessment can be less than the calculated tax on the
            # income left out, so one partner's share can be negative. Apply
            # the floor to the joint deduction.
            tax_on_other_counted_income = max_(0, total(deductible))
            counted, pension_disregard = ctr_part_2_income(benunit, period)
            if (pension_disregard > 0).any():
                for assessment, claims in pensioner_assessments(
                    benunit, period, parameters, members
                ):
                    disregarded = pension_disregard * benunit.project(claims)
                    if not (disregarded > 0).any():
                        continue
                    # Leaving out the pension cannot create a relief either.
                    earnings = dict.fromkeys(
                        earnings_sources(parameters, period, assessment),
                        np.zeros(person.count),
                    )
                    _, _, reliefs = calculated_tax(
                        person, period, earnings, tax_and_reliefs
                    )
                    inputs = pensioner_income_tax_inputs(
                        person, period, parameters, counted, assessment, reliefs
                    )
                    disregarded_pension_tax = tax_on_disregarded_income(
                        person,
                        period,
                        inputs,
                        {"private_pension_income": disregarded},
                        deductible,
                    )
                    tax_on_other_counted_income -= min_(
                        tax_on_other_counted_income,
                        max_(0, total(disregarded_pension_tax)) * claims,
                    )
            # The formula prices the English and Welsh notional tax with
            # Pension Credit's variable, because the Secretary of State and
            # the Welsh Ministers allow the same personal reliefs (SI
            # 2012/2885 Sch 1 para 30; WSI 2013/3029 Sch 1 para 24): those
            # under ITA 2007 Part 3 Chapters 2, 3 and 3A.
            england_and_wales_notional = total(
                person("pension_credit_self_employment_deductions", period)
            )
        else:
            tax_on_other_counted_income = zeros
            england_and_wales_notional = zeros
        notional = where(scotland, scottish_notional, england_and_wales_notional)
        # A supplied assessment can disagree with the calculated one. The
        # schemes disregard tax payable, so never deduct more than that.
        income_tax_payable = min_(
            tax_on_employed_earnings + tax_on_other_counted_income, max_(0, tax)
        )
        pensioner_deduction = income_tax_payable + notional + class_1

        return select(
            [with_universal_credit, without_universal_credit, pensioner_scheme],
            [uc_deduction, no_uc_deduction, pensioner_deduction],
            default=legacy_deduction,
        )
