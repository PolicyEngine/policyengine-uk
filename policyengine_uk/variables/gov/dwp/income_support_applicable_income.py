from policyengine_uk.model_api import *
from policyengine_uk.utils.carried_interest import assessed_without_carried_interest
from policyengine_uk.utils.income_support_spells import counts_maternity_allowance
from policyengine_uk.utils.legacy_means_test_tax import TAXED_BUT_NOT_COUNTED_BENEFITS
from policyengine_uk.utils.shared_calculations import shared_calculation
from policyengine_uk.variables.gov.dwp._tax_credit_rates import days_in_tax_year
from policyengine_uk.variables.gov.dwp.income_support_applicable_amount import (
    pensioner_premium_applies,
)
from policyengine_uk.variables.gov.dwp.income_support_counts_untaxed_benefits import (
    counts_sda_and_iidb,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._net_earnings import (
    legacy_applicable_income_tax,
    legacy_national_insurance,
)


class income_support_applicable_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Relevant income for Income Support means test"
    documentation = (
        "The claimant's and partner's income for Income Support, including "
        "statutory sick, maternity and paternity pay, spousal maintenance, "
        "miscellaneous income outside Part 2 capital and "
        "tariff income from capital, less the income tax on that income, "
        "National Insurance other than voluntary Class 3, half of pension "
        "contributions, the Schedule 9 "
        "disregard for widowed parent's allowance and, in Great Britain, "
        "war pensions and guaranteed income payments, "
        "and the Schedule 8 earnings disregard, "
        "which is capped at net earnings (income_support_earnings_disregard). "
        "IIDB, SDA and Maternity Allowance count for working-age families in "
        "Northern Ireland too. IIDB and SDA don't count there for a couple "
        "whose partner reaches State Pension Credit qualifying age later in "
        "the year, or where the disability premium depends on an Incapacity "
        "Benefit term that isn't entered. "
        "In Great Britain the model counts IIDB, SDA, Maternity "
        "Allowance, war pensions and guaranteed income payments for "
        "working-age and mixed-age families covered by "
        "income_support_counts_untaxed_benefits, with combined disregards "
        "capped at £20 a week. Elsewhere it keeps "
        "the £10 weekly Widowed Parent's Allowance disregard alone. "
        "From 2015 until tax credits ended, couples covered by the pensioner "
        "premium calculation also count their maximum Working Tax Credit "
        "if eligible and claiming. "
        "Child maintenance is disregarded, and so are Carer's Allowance "
        "Supplement and the Scottish Carer Supplement. "
        "Income derived from capital, such "
        "as rent from property, interest and dividends, is treated as capital "
        "from the date it is due (regulation 48(4)) and disregarded as income "
        "(Schedule 9 paragraph 22); the capital counts through the capital "
        "limit and tariff income. Tax on that income is not deducted, as "
        "Schedule 9 paragraph 1 disregards tax only on income taken into "
        "account. Rent for letting part of the home stays income, less the "
        "paragraph 19 disregard. Rent from other premises whose value is "
        "disregarded (Schedule 10 paragraphs 2, 4 and 25 to 28) also stays "
        "income, but the model cannot identify those premises. In Great "
        "Britain, the model can use reported payroll tax for the pay of a "
        "person with no self-employment income or statutory sick or parental "
        "pay. The report is limited to their earnings after Class 1 National "
        "Insurance and the pension deduction. Their other counted income then "
        "bears the rest of the tax due on both, but no less than its tax "
        "without the pay and no more than the tax it adds on top of the pay. "
        "The regulations do not prescribe this split. Housing Benefit's "
        "documentation (housing_benefit_applicable_income) says how each of "
        "those taxes is worked out. For a person with a report the model "
        "leaves out tax on uncounted income, and charges such as the High "
        "Income Child Benefit Charge."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/nisr/1987/459/regulation/40",
        "https://www.legislation.gov.uk/nisr/1987/459/schedule/9",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/8",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/36",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/38",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/39",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/35",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/40",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/48",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/1",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/4",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/15",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/16",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/19",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/22",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/36",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/37",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/54",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/73",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/81",
    )

    def formula(benunit, period, parameters):
        without = assessed_without_carried_interest(
            benunit, period, "income_support_applicable_income"
        )
        if without is not None:
            return without
        # Members whose income counts: the claimant and partner (IS Regs 1987
        # reg 23(1)). The income of a child or young person in the claimant's
        # family "shall not be treated as the income or capital of the
        # claimant" (reg 23(2)). Anyone else in the benefit unit does not count
        # either.
        person = benunit.members
        members = person("is_claimant_or_partner", period)
        IS = parameters(period).gov.dwp.income_support
        INCOME_COMPONENTS = [
            "employment_income",
            "self_employment_income",
            "private_pension_income",
            "legacy_benefits_miscellaneous_income",
            "legacy_benefits_home_letting_income",
            # Employer statutory pay is other income (regs 35(2)(b), 40(1)).
            "statutory_sick_pay",
            "statutory_maternity_pay_received",
            "statutory_paternity_pay_received",
            # Reg 40 and Sch 9 para 15(3)(a): spousal maintenance is
            # non-earnings income, even when paid voluntarily. Child
            # maintenance (maintenance_income) is disregarded by para 73.
            "spousal_maintenance_income",
        ]
        income = add_for_members(benunit, period, INCOME_COMPONENTS, members)
        # Regs 32 and 40, Sch 9 para 5B. Income Support passports the
        # couple to maximum WTC (SI 2002/2008 reg 4). The paid amount
        # depends on Income Support itself. Eligibility includes the claim.
        if period.start.year >= 2015 and parameters(period).gov.dwp.tax_credits.active:
            mixed = pensioner_premium_applies(benunit, period)
            if mixed.any():
                # WTC checks every young person's own Income Support.
                # The couple cannot be their own dependants and other
                # members use their own reports, so their status does
                # not depend on the couple's award being calculated here.
                inputs = {"income_support_for_annual_tests": benunit.empty_array()}
                with shared_calculation(benunit.simulation, period, inputs) as branch:
                    units = branch.populations["benunit"]
                    eligible = mixed & units("is_WTC_eligible", period)
                    if eligible.any():
                        maximum = units("WTC_maximum_rate", period)
                        # Reg 32(1)(b)(iii): a year's award counts by the day,
                        # times 7 for a week. Other yearly income is divided
                        # by 52 (iiia).
                        share = 7 * WEEKS_IN_YEAR / days_in_tax_year(period)
                        income += where(eligible, maximum * share, 0)
        applies = benunit("income_support_counts_untaxed_benefits", period)
        counts_sda_iidb = counts_sda_and_iidb(benunit, period)
        # Reg 38(11): losses cannot offset other earnings. Otherwise the
        # new premium can turn an unrecognised loss into a larger overpayment.
        losses = benunit.sum(
            max_(0, -person("self_employment_income", period)) * members
        )
        income += where(counts_sda_iidb, losses, 0)
        # Sch 9 paras 8 and 54 apply before the weekly and family limits.
        widow_pension = max_(
            0,
            person("war_widows_pension", period)
            - max_(0, person("war_widows_supplementary_pension", period)),
        )
        afcs = max_(
            0,
            person("afcs", period)
            - max_(0, person("war_pension_mobility_supplement", period)),
        )
        guaranteed = min_(
            afcs, max_(0, person("afcs_guaranteed_income_payment", period))
        )
        for payment, counted in (
            (max_(0, person("iidb", period)), counts_sda_iidb),
            (max_(0, person("sda", period)), counts_sda_iidb),
            (
                max_(0, person("maternity_allowance", period)),
                counts_maternity_allowance(benunit, period),
            ),
            (afcs, applies),
            (widow_pension, applies),
        ):
            income += where(counted, benunit.sum(payment * members), 0)
        bi = parameters(period).gov.contrib.ubi_center.basic_income
        if bi.interactions.include_in_means_tests:
            income += add_for_members(benunit, period, ["basic_income"], members)
        income_tax = legacy_applicable_income_tax(
            benunit,
            period,
            parameters,
            IS.means_test.pension_contribution_deduction_rate,
            statutory_pay_is_earnings=False,
        )
        # Reg 36(3) and Sch 9 para 4 cover Class 1 and reg 39(2) covers
        # Class 4. The model still deducts entered Class 2 after its removal
        # on 6 April 2024. Voluntary Class 3 is excluded.
        national_insurance = legacy_national_insurance(person, period)
        tax = income_tax + benunit.sum(national_insurance * members)
        income += add_for_members(benunit, period, ["social_security_income"], members)
        # IS Regs 1987 Sch 9 paras 81 and 88 disregard the Scottish carers'
        # two supplements, which social_security_income holds for income tax.
        income -= add_for_members(
            benunit, period, list(TAXED_BUT_NOT_COUNTED_BENEFITS), members
        )
        # Sch 9 para 16: one disregard per payment per adult. As for
        # Pension Credit, afcs can include both payments. Separate only
        # independently qualifying amounts identified within the total.
        per_payment = IS.means_test.widowed_parents_allowance_disregard * WEEKS_IN_YEAR
        disregarded = benunit.empty_array()
        for payment in (afcs - guaranteed, guaranteed, widow_pension):
            disregarded += benunit.sum(min_(payment, per_payment) * members)
        # Undo negative WPA already included in taxable income before
        # applying the family cap. Keep the previous calculation elsewhere.
        wpa = person("widowed_parents_allowance", period)
        income += where(applies, benunit.sum(max_(0, -wpa) * members), 0)
        wpa_disregard = benunit.sum(min_(max_(0, wpa), per_payment) * members)
        previous_disregard = benunit.sum(min_(wpa, per_payment) * members)
        disregarded += wpa_disregard
        # Para 36 caps the family total, including student disregards not
        # modelled here. Annual inputs cannot identify para 37 payment dates.
        family_limit = IS.means_test.family_disregard_limit * WEEKS_IN_YEAR
        income -= where(applies, min_(disregarded, family_limit), previous_disregard)
        income += benunit("income_support_tariff_income", period)
        income -= tax
        # IS Regs 1987 reg 36(3)(b) and reg 38(1)(b)(ii), (3)(c) and (9)(b).
        income -= (
            add_for_members(benunit, period, ["pension_contributions"], members)
            * IS.means_test.pension_contribution_deduction_rate
        )
        # Schedule 8 disregards earnings only (regs 36(2) and 38(2)), so the
        # disregard is capped at the claimant's and partner's net earnings.
        # Statutory pay, pensions, benefits and maintenance are income other
        # than earnings (reg 40) and keep no part of it.
        return max_(0, income - benunit("income_support_earnings_disregard", period))
