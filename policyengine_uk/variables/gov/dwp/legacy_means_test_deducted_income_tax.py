from policyengine_uk.model_api import *
from policyengine_uk.utils.legacy_means_test_tax import TAXED_BUT_NOT_COUNTED_BENEFITS


class legacy_means_test_deducted_income_tax(Variable):
    value_type = float
    entity = Person
    label = "Income tax deducted in the legacy means tests"
    documentation = (
        "The estimated income tax deduction for the person in the legacy "
        "means tests. In Great Britain, Income Support and Housing Benefit "
        "use reported payroll tax for a person's pay when it qualifies, and "
        "give their other counted income the rest of the tax due on both, "
        "within limits (housing_benefit_applicable_income). The estimate "
        "equals the person's income tax "
        "before the winter fuel payment charge, less the tax that the income "
        "the tests treat as capital (rent from property, interest and "
        "dividends), the two supplements for carers in Scotland that the tests "
        "don't count, and the other Step 7 charges, would bear if nobody had "
        "employed earnings or self-employment income "
        "(legacy_means_test_uncounted_income_tax_without_earnings). The tests "
        "disregard tax only on income they take into account (IS Regs 1987 "
        "Sch 9 para 1; HB Regs 2006 Sch 5 para 1; HB (SPC) Regs 2006 reg "
        "33(12); SPC Regs 2002 reg 17(10)(a)) and deduct the income tax "
        "deducted from earnings (IS Regs 1987 reg 36(3)(a); HB Regs 2006 reg "
        "36(3)(a)). The model has no PAYE codes and no provision says how to "
        "split one liability, so earnings carry the extra tax they cause, "
        "including what they add on savings, dividends and rent and any Step "
        "7 charge they bring in, as Pension Credit measures the tax on "
        "earnings. For a person without earnings, add tax on pensions "
        "and taxable benefits exposed by Gift Aid allowance withdrawal "
        "(ITA 2007 s. 423). With supplied tax the deduction "
        "keeps that amount less the calculated tax on excluded income. "
        "It is not floored: where one partner's earnings move a Step 7 "
        "charge or the marriage allowance off the other partner, that "
        "partner's value can be negative, and the claimant's and partner's "
        "values together give the extra tax the earnings cause. When Housing "
        "Benefit or Income Support uses a claimant's or partner's payroll "
        "report, it takes out of the other partner's estimate any Child "
        "Benefit charge that moves between the two "
        "(estimate_beside_a_report), then floors it at nil before adding "
        "the report. With estimates alone, each test sums them over the members "
        "it counts and floors that sum at nil, so "
        "where the earner is a member the test does not count (for example "
        "one the model presumes to be the claimant's child), the counted "
        "member's negative value adds nothing to income. The floor binds "
        "only where the sum turns negative. Where the counted member also "
        "pays tax on counted income, the charge that the uncounted member's "
        "earnings move off them still lowers the deduction, and the test's "
        "income rises by up to that charge. Pension Credit takes the tax on "
        "self-employed profit out of the sum before the floor and adds "
        "notional tax in its place (pension_credit_income). In the direct "
        "legacy calculation for Council Tax Reduction, Oxford's working-age "
        "scheme replaces the employment part of this estimate with qualifying "
        "payroll tax used in the Universal Credit assessment when the "
        "earnings taper leaves no award or the family takes Tax-Free "
        "Childcare instead, and before April 2025 also when there is an "
        "award. The deduction is limited to each person's pay after Class 1 "
        "and Oxford's pension deduction."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/36",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/1",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/36",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/1",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/33",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/17",
    )

    def formula(person, period, parameters):
        # The second term below reads this too. Working it out here first keeps
        # the calculation from nesting one level deeper.
        person("legacy_means_test_uncounted_benefit_income_tax", period)
        tax = person("income_tax_before_winter_fuel_payment_charge", period) - person(
            "legacy_means_test_uncounted_income_tax_without_earnings", period
        )
        charge = person("gift_aid_charge", period)
        if not (charge > 0).any():
            return tax
        earns = (person("employment_income", period) > 0) | (
            person("self_employment_income", period) > 0
        )
        # The tests leave out the two supplements for carers, so not their tax.
        counted = (
            person("taxable_pension_income", period)
            + person("taxable_social_security_income", period)
            - add(person, period, list(TAXED_BUT_NOT_COUNTED_BENEFITS))
        )
        sheltered = min_(person("personal_allowance", period), max_(0, counted))
        rate = parameters(period).gov.hmrc.income_tax.rates.uk.rates[0]
        # SPC reg. 17(10)(a) disregards tax on the counted income only.
        return tax + where(earns, 0, min_(charge, rate * sheltered))
