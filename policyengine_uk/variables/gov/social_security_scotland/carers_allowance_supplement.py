from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import HALF_PENNY
from policyengine_uk.variables.household.demographic.country import Country


class carers_allowance_supplement(Variable):
    value_type = float
    entity = Person
    label = "Carer's Allowance Supplement"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Two payments a year to people in Scotland who get Carer's Allowance "
        "on a qualifying date, one in April and one in October. Carer Support "
        "Payment also qualified from April 2024 until 14 March 2026. It "
        "started on 19 November 2023, after the last qualifying date of "
        "2023-24, and an award backdated before that day counts as Carer's "
        "Allowance until then. From 15 March 2026 Carer Support Payment comes "
        "with the weekly Scottish Carer Supplement instead "
        "(scottish_carer_supplement). Only people who still get Carer's "
        "Allowance itself, under a saving for people aged 65 or over in 2002, "
        "keep this payment, so from 2026-27 the model pays it on an amount of "
        "carers_allowance in Scotland with no Carer Support Payment. A few "
        "people whose Carer Support Payment was running on after a death or a "
        "move on 14 March 2026 also keep it. For these saved awards in 2026-27, "
        "enter carers_allowance_supplement and set scottish_carer_supplement "
        "to zero. They do not transfer to the weekly supplement, which the "
        "model would otherwise calculate from Carer Support Payment. "
        "The model has annual amounts and no dates. An award that the model "
        "works out counts as receipt on both qualifying dates. So does an "
        "entered one of more than 26 weeks at the weekly rate, with any "
        "overlapping benefit added back. The dates are 26 weeks apart, so a "
        "shorter entered award before 2026-27 brings no supplement. Where "
        "the award covered only part of the year, enter "
        "carers_allowance_supplement: the payment for the date or dates it "
        "covered, or 0 if it covered neither. It "
        "leaves out people who live abroad. The supplement is taxable from "
        "2018-19, and the income-related benefits don't count it."
    )
    reference = (
        "https://www.legislation.gov.uk/asp/2018/9/section/81",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/20/2023-11-19",
        "https://www.legislation.gov.uk/ssi/2025/340/schedule/1/paragraph/2/made",
        "https://www.legislation.gov.uk/ssi/2025/340/regulation/6/made",
        "https://www.legislation.gov.uk/ukpga/2019/1/section/12",
        "https://www.mygov.scot/carers-allowance-supplement",
    )

    def formula_2018(person, period, parameters):
        year = period.start.year
        scotland = person.household("country", period) == Country.SCOTLAND
        # Section 81(2) of the 2018 Act, before and after SSI 2025/340.
        benefits = ["carers_allowance"]
        if 2024 <= year < 2026:
            benefits += ["carer_support_payment"]
        paid = add(person, period, benefits)
        qualifies = paid > 0
        if year < 2026:
            # The qualifying dates are 26 weeks apart, so an award of 26 weeks
            # or less can't cover both. An award the model works out comes to
            # 52 weekly rates with the overlapping benefits added back.
            overlapping = person("carers_allowance_overlapping_benefits", period)
            rate = parameters(period).gov.dwp.carers_allowance.rate
            qualifies &= paid + overlapping - 26 * rate > HALF_PENNY
        else:
            # The two benefits aren't paid together, so someone with Carer
            # Support Payment isn't one of the people kept on the other.
            qualifies &= ~(person("carer_support_payment", period) > 0)

        def amount(month):
            return parameters(
                f"{year}-{month:02d}-01"
            ).gov.social_security_scotland.carers_allowance_supplement.amount

        return scotland * qualifies * (amount(4) + amount(10))
