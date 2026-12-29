from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import (
    effective_income_tax_allowances,
    scottish_rates_on_uk_limits,
    uses_scottish_income_tax,
    uses_scottish_rates_on_uk_limits,
    uses_welsh_income_tax,
    welsh_income_tax_scale,
)


def _top_slice_charge(bottom, top, thresholds, rates, extension):
    """Tax on the slice from ``bottom`` to ``top`` of income, at ``rates``
    between ``thresholds``, every limit above the first raised by
    ``extension``."""
    charge = 0
    for i, rate in enumerate(rates):
        lower = thresholds[i] + (extension if i > 0 else 0)
        upper = thresholds[i + 1] + extension if i + 1 < len(thresholds) else np.inf
        charge = charge + rate * max_(0, min_(top, upper) - max_(bottom, lower))
    return charge


class personal_pension_contributions_tax(Variable):
    value_type = float
    entity = Person
    label = "Pension annual allowance charge"
    documentation = (
        "The annual allowance charge (FA 2004 s. 227) on the chargeable amount, "
        "the pension input amount above the annual allowance. It is charged at "
        "the basic, higher and additional rates on the slices of the chargeable "
        "amount that fall in each band when it is added to the top of the "
        "individual's reduced net income, their income after allowances "
        "(s. 227(4A)-(4B)), with gross Gift Aid extending rate limits. "
        "Relieved relief-at-source contributions extend limits only where "
        "ordinary income, before that relief, meets s. 192(4)/(4A)'s "
        "above-basic-rate condition (s. 227(4C)/(5)). Separate savings rates "
        "from 2017 and UK property rates from 2027 do not satisfy s. 192(4). A Scottish "
        "taxpayer pays the Scottish rates, with the Scottish basic rate on any "
        "slice within the Scottish basic rate limit (s. 227(4AA)). "
        "Before 2017-18 a Scottish taxpayer's slices follow the UK limits, at "
        "the Scottish rates in 2016-17. "
        "A Welsh taxpayer pays the Welsh basic, higher and additional rates "
        "on the corresponding slices within the UK bands (s. 227(4AB)). "
        "Personal contribution relief has a separate earnings limit "
        "(pension_contributions_relief); the annual allowance does not "
        "also deny that relief."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Finance Act 2004 s. 192",
            href="https://www.legislation.gov.uk/ukpga/2004/12/section/192",
        ),
        dict(
            title="Finance Act 2004 s. 227, including Welsh rates under s. 227(4AB)",
            href="https://www.legislation.gov.uk/ukpga/2004/12/section/227",
        ),
        dict(
            title="Finance Act 2004 s. 227(4A) as at 6 April 2016",
            href="https://www.legislation.gov.uk/ukpga/2004/12/section/227/2016-04-06",
        ),
        dict(
            title="Income Tax Act 2007 s. 58",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/58",
        ),
        dict(
            title="Finance Act 2004 s. 233",
            href="https://www.legislation.gov.uk/ukpga/2004/12/section/233",
        ),
    ]
    unit = GBP

    def formula(person, period, parameters):
        income_tax = parameters(period).gov.hmrc.income_tax
        rates = income_tax.rates
        chargeable_amount = person("pension_annual_allowance_chargeable_amount", period)
        # FA 2004 s. 227(4B)-(4C): relief at source remains in reduced net
        # income. It raises rate limits only if s. 192's condition is met.
        # The model includes
        # that relief in allowances, so restore it at Step 3. Net pay
        # contributions stay deducted. Gift Aid is already excluded from
        # allowances; only its gross amount extends the limits (ITA 2007
        # s. 414(2)), without another deduction from the taxable base.
        relief_at_source = min_(
            person("personal_pension_contributions", period),
            person("pension_contributions_relief", period),
        )
        gross_gift = person("gift_aid_grossed_up", period)
        allowances_at_step_3 = max_(
            0,
            effective_income_tax_allowances(person, period) - relief_at_source,
        )
        # Reduced net income is income after ITA 2007 s. 23 Step 3, not
        # adjusted net income after the s. 58 gross Gift Aid deduction.
        reduced_net_income = max_(
            0, person("net_income", period) - allowances_at_step_3
        )
        top_of_charge = reduced_net_income + chargeable_amount

        # s. 192(4): test ordinary liability apart from RAS relief, with
        # Gift Aid's limits still extended. s. 227(5) excludes the pension
        # excess itself. Separate dividend rates, savings rates from 2017
        # (FA 2016 s. 6) and UK property rates from 2027 (FA 2026 s. 6) do not
        # satisfy its named higher/additional-rate condition. Retain the
        # model's fixed allowance allocation, apart from RAS relief.
        savings = person("taxable_savings_interest_income", period)
        dividends = person("taxable_dividend_income", period)
        non_savings = max_(0, reduced_net_income - savings - dividends)
        uk_basic_limit = rates.uk.thresholds[1] + gross_gift
        # Property is stacked above other non-savings income. Its part of
        # this pre-RAS base must use allowances with RAS restored too.
        property_at_separate_rates = min_(
            person("taxable_property_income", period), non_savings
        ) * (period.start.year >= 2027)
        uk_ras_condition = non_savings - property_at_separate_rates > uk_basic_limit
        if period.start.year < 2017:
            # Before separate savings rates, a non-nil higher/additional
            # savings slice was charged at the rates named in s. 192(4).
            savings_top = max_(0, reduced_net_income - dividends)
            savings_after_allowances = savings_top - non_savings
            savings_amounts = income_tax.allowances.personal_savings_allowance
            savings_allowance_without_ras = select(
                [
                    reduced_net_income > rates.uk.thresholds[2] + gross_gift,
                    reduced_net_income > uk_basic_limit,
                ],
                [savings_amounts.additional, savings_amounts.higher],
                default=savings_amounts.basic,
            )
            nil_rate_savings = min_(
                savings_after_allowances,
                savings_allowance_without_ras
                + max_(0, rates.savings_starter_rate.allowance - non_savings),
            )
            uk_ras_condition = uk_ras_condition | (
                savings_top > max_(uk_basic_limit, non_savings + nil_rate_savings)
            )

        uk_extension = gross_gift + relief_at_source * uk_ras_condition
        non_scottish_charge = _top_slice_charge(
            reduced_net_income,
            top_of_charge,
            rates.uk.thresholds,
            rates.uk.rates,
            uk_extension,
        )
        # Section 227(4AB) uses the same limits and extensions as s. 227(4A).
        welsh = welsh_income_tax_scale(rates)
        if welsh is not rates.uk:
            welsh_charge = _top_slice_charge(
                reduced_net_income,
                top_of_charge,
                welsh.thresholds,
                welsh.rates,
                uk_extension,
            )
            non_scottish_charge = where(
                uses_welsh_income_tax(person, period), welsh_charge, non_scottish_charge
            )
        # Section 227(4A) as at 6 April 2016 did the same for the Scottish rates.
        scottish_on_uk_limits = uses_scottish_rates_on_uk_limits(person, period)
        if scottish_on_uk_limits.any():
            scale = scottish_rates_on_uk_limits(person, period, rates)
            non_scottish_charge = where(
                scottish_on_uk_limits,
                _top_slice_charge(
                    reduced_net_income,
                    top_of_charge,
                    scale.thresholds,
                    scale.rates,
                    uk_extension,
                ),
                non_scottish_charge,
            )

        # s. 227(4AA)(b)(i): no slice is charged at the starter rate. The
        # Scottish basic rate applies to every slice up to the Scottish basic
        # rate limit, so charge the starter band at the basic rate. The
        # starter bracket (the first) is null before 2018-19, when the lowest
        # Scottish rate was the basic rate; it is present only with both a
        # rate and a threshold.
        scottish_rates = rates.scotland.rates
        scottish_band_rates = list(scottish_rates.rates)
        starter_bracket = person.simulation.tax_benefit_system.parameters.gov.hmrc.income_tax.rates.scotland.rates.brackets[
            0
        ]
        has_starter_band = (
            starter_bracket.rate(period.start) is not None
            and starter_bracket.threshold(period.start) is not None
            and len(scottish_band_rates) > 1
        )
        if has_starter_band:
            scottish_band_rates[0] = scottish_band_rates[1]
        # s. 192(4A): only non-savings income is charged at Scottish rates.
        # The first rate above basic is intermediate from 2018, higher before.
        scottish_ras_condition = False
        for threshold, rate in zip(scottish_rates.thresholds, scottish_band_rates):
            if rate > scottish_band_rates[0]:
                scottish_ras_condition = scottish_ras_condition | (
                    non_savings > threshold + gross_gift
                )
        scottish_charge = _top_slice_charge(
            reduced_net_income,
            top_of_charge,
            list(scottish_rates.thresholds),
            scottish_band_rates,
            gross_gift + relief_at_source * scottish_ras_condition,
        )

        return where(
            uses_scottish_income_tax(person, period),
            scottish_charge,
            non_scottish_charge,
        )
